"""Motor de ejecución determinista por vela cerrada (mismas reglas que ``oracle.futures.backtest``).

Ciclo por vela de 1 h cerrada:
 1. Validación de datos: vela cerrada, no repetida, sin hueco (si falta alguna vela se pide por
    REST) y entregada a tiempo (``max_bar_delay_s``); si no, no se opera en esa vela.
 2. Conciliación con el exchange (fuente de verdad): detecta stops ejecutados, restaura stops que
    falten y DETIENE el motor si encuentra una posición que no reconoce.
 3. Reloj: se compara con la hora del servidor en cada vela; con deriva excesiva no se opera.
 4. Objetivo de la estrategia con velas ≤ t (la misma función que el backtest).
 5. Si el objetivo difiere de la posición: cierre a mercado (reduce-only) y, si procede, entrada a
    mercado con tamaño de ``oracle.live.sizing`` y stop de cierre (STOP_MARKET closePosition, MARK).
    Tras un stop no se reentra hasta que cambie el objetivo (igual que el backtest).
 6. Interruptores: pérdida diaria, pérdidas consecutivas, errores de API seguidos, deriva de reloj.
Idempotencia: cada orden lleva una clientOrderId derivada de la vela y la acción; ante un error
transitorio se CONSULTA la orden antes de reintentar, de modo que nunca se duplica una posición.
PnL: el resultado de cada operación se toma del historial de ingresos del exchange (PnL realizado,
comisiones y funding) en la ventana [ejecución de entrada, ejecución de salida], en hora del
exchange.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np

from oracle.futures.backtest import atr_rel
from oracle.futures.strategies import Bars, Spec
from oracle.live.exchange import ExchangeAPI, Fill, Kline, RejectedError, TransientError
from oracle.live.filters import SymbolFilters
from oracle.live.sizing import SizingRules, size_position
from oracle.live.state import EngineState, Journal, StateStore

HOUR_MS = 3_600_000
STRUCTURAL_REJECTS = (-1111, -4164, -2019, -1013, -4003, -4005)


@dataclass(frozen=True)
class Breakers:
    max_daily_loss_frac: float = 0.03
    max_consecutive_losses: int = 4
    max_api_error_streak: int = 5
    max_clock_drift_ms: int = 1000
    max_bar_delay_s: int = 120


@dataclass
class EngineConfig:
    symbol: str = "ETHUSDT"
    interval_ms: int = HOUR_MS
    spec: Spec = field(default_factory=lambda: Spec("TSMOM", {"L": 72.0, "H": 24.0, "z0": 0.0}))
    stop_k_atr: float = 3.0
    atr_window: int = 24
    history_bars: int = 500
    sizing: SizingRules = field(default_factory=SizingRules)
    breakers: Breakers = field(default_factory=Breakers)
    capital_usdt: float | None = None  # si se fija, se dimensiona con min(saldo, capital_usdt)
    client_prefix: str = "ORC"
    max_retries: int = 3
    income_settle_s: float = 1.0  # espera antes de leer el historial de ingresos tras un cierre
    income_pad_ms: int = 250


class Engine:
    def __init__(  # noqa: PLR0917
        self,
        cfg: EngineConfig,
        ex: ExchangeAPI,
        store: StateStore,
        journal: Journal,
        now_ms: Callable[[], int] = lambda: int(time.time() * 1000),
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.cfg, self.ex, self.store, self.j = cfg, ex, store, journal
        self.now_ms, self.sleep = now_ms, sleep
        self.state: EngineState = store.load()
        self.history: list[Kline] = []
        self.filters: SymbolFilters | None = None
        self.fees: tuple[float, float] = (0.0002, 0.0005)
        self.offset_ms = 0  # hora del exchange − hora local

    # ------------------------------------------------------------------ arranque
    def start(self) -> None:
        drift = self._sync_clock()
        self.j.log("clock_sync", drift_ms=drift, venue=self.ex.venue)
        if abs(drift) > self.cfg.breakers.max_clock_drift_ms:
            self._halt(
                f"deriva de reloj {drift} ms > {self.cfg.breakers.max_clock_drift_ms} ms: "
                "sincronice el reloj del sistema"
            )
        self.filters = SymbolFilters.from_exchange_info(
            self._call(self.ex.exchange_info), self.cfg.symbol
        )
        prep = self._call(lambda: self.ex.prepare_symbol(self.cfg.symbol, self.cfg.sizing.leverage))
        self.j.log("symbol_prepared", **prep)
        if prep.get("dual_side_position"):
            self._halt("la cuenta está en modo cobertura (hedge): cámbiela a modo único (one-way)")
        elif prep.get("leverage") != self.cfg.sizing.leverage:
            self._halt(f"no se pudo fijar el apalancamiento en {self.cfg.sizing.leverage}×: {prep}")
        self.fees = self._call(lambda: self.ex.commission(self.cfg.symbol))
        hist = self._call(lambda: self.ex.klines(self.cfg.symbol, "1h", self.cfg.history_bars + 1))
        closed = [k for k in hist if k.close_time_ms < self.server_now()]
        self.history = closed[-self.cfg.history_bars :]
        if self.history and self.state.last_bar_open_ms < self.history[-1].open_time_ms:
            self.state.last_bar_open_ms = self.history[-1].open_time_ms
        self.j.log(
            "start",
            symbol=self.cfg.symbol,
            strategy=self.cfg.spec.key,
            filters=str(self.filters),
            fees=self.fees,
            bars=len(self.history),
            capital_usdt=self.cfg.capital_usdt,
        )
        self.reconcile()
        self._save()

    def server_now(self) -> int:
        return self.now_ms() + self.offset_ms

    def _sync_clock(self) -> int:
        t0 = self.now_ms()
        server = self._call(self.ex.server_time_ms)
        t1 = self.now_ms()
        self.offset_ms = int(server - (t0 + t1) / 2)
        self.state.clock_drift_ms = self.offset_ms
        return self.offset_ms

    # ------------------------------------------------------------------ conciliación
    def reconcile(self) -> None:
        pos = self._call(lambda: self.ex.position(self.cfg.symbol))
        st = self.state
        if st.position_side != 0 and pos.side == 0:
            self._record_close("stop o cierre externo", self.server_now())
        elif st.position_side == 0 and pos.side != 0:
            self._halt(
                f"posición desconocida en el exchange ({pos.qty}); no se adopta automáticamente"
            )
        elif st.position_side not in (0, pos.side):
            self._halt("la posición del exchange tiene el lado contrario al estado")
        elif st.position_side != 0:
            if Decimal(st.position_qty) != abs(pos.qty):
                self.j.log("qty_mismatch", state=st.position_qty, exchange=str(pos.qty))
                st.position_qty = str(abs(pos.qty))
            orders = self._call(lambda: self.ex.open_orders(self.cfg.symbol))
            if (
                not any(o.get("clientOrderId") == st.stop_client_id for o in orders)
                and st.stop_price
            ):
                self._place_stop(
                    Decimal(st.stop_price),
                    st.stop_client_id or self._cid("R", self.state.last_bar_open_ms),
                )
                self.j.log("stop_restored", stop=st.stop_price)

    # ------------------------------------------------------------------ velas
    def on_bar(self, k: Kline) -> None:
        st = self.state
        if not k.closed or k.open_time_ms <= st.last_bar_open_ms:
            self.j.log("bar_ignored", open_time_ms=k.open_time_ms, reason="no cerrada o repetida")
            return
        expected = (
            st.last_bar_open_ms + self.cfg.interval_ms if st.last_bar_open_ms else k.open_time_ms
        )
        if k.open_time_ms > expected:
            self._backfill(expected, k.open_time_ms)
        if self.history and self.history[-1].open_time_ms + self.cfg.interval_ms != k.open_time_ms:
            self.j.log("data_gap", expected=expected, got=k.open_time_ms)
            st.last_bar_open_ms = k.open_time_ms
            self.history.append(k)
            self._save()
            return
        self.history.append(k)
        self.history = self.history[-self.cfg.history_bars :]
        st.last_bar_open_ms = k.open_time_ms
        st.last_heartbeat_ms = self.now_ms()
        delay_s = (self.server_now() - k.close_time_ms) / 1000
        self._new_day(k.close_time_ms)
        if st.halted:
            self._protect_while_halted()
            self.j.log("halted_skip", reason=st.halt_reason)
            self._save()
            return
        try:
            self.reconcile()
            if st.halted:
                self._save()
                return
            target = self._target()
            changed = target != st.prev_target
            st.last_signal = {
                "bar_open_ms": k.open_time_ms,
                "target": target,
                "changed": changed,
                "close": k.close,
                "delay_s": delay_s,
            }
            self.j.log("signal", **st.last_signal)
            drift = self._sync_clock()
            if abs(drift) > self.cfg.breakers.max_clock_drift_ms:
                self.j.log("clock_drift_no_trade", drift_ms=drift)
            elif delay_s > self.cfg.breakers.max_bar_delay_s:
                self.j.log("late_bar_no_trade", delay_s=delay_s)
            else:
                self._act(target, changed, k)
            st.prev_target = target
            st.api_error_streak = 0
        except RejectedError as e:
            self.j.log("order_rejected", code=e.code, msg=str(e))
            if e.code in STRUCTURAL_REJECTS:
                self._halt(f"rechazo estructural {e.code}: {e}")
        except TransientError as e:
            st.api_error_streak += 1
            self.j.log("api_error", code=e.code, msg=str(e), streak=st.api_error_streak)
            if st.api_error_streak >= self.cfg.breakers.max_api_error_streak:
                self._halt("demasiados errores de API seguidos")
        self._save()

    def _protect_while_halted(self) -> None:
        """Detenido no opera, pero registra cierres y restaura el stop de una posición conocida."""
        try:
            if self.state.position_side != 0:
                self.reconcile()
        except (RejectedError, TransientError) as e:
            self.j.log("protect_error", code=e.code, msg=str(e))

    def _act(self, target: int, changed: bool, k: Kline) -> None:
        pos = self._call(lambda: self.ex.position(self.cfg.symbol))
        if pos.side == target:
            return
        closed_by_signal = False
        if pos.side != 0:
            self._close(pos.qty, k)
            closed_by_signal = True
        if target != 0 and (changed or closed_by_signal) and not self.state.halted:
            self._open(target, k)

    def _bars(self, h: list[Kline]) -> Bars:
        return Bars(
            np.array([x.open_time_ms // 1000 for x in h], dtype=np.int64),
            np.array([x.open for x in h]),
            np.array([x.high for x in h]),
            np.array([x.low for x in h]),
            np.array([x.close for x in h]),
        )

    def _target(self) -> int:
        return int(self.cfg.spec.side(self._bars(self.history))[-1])

    def stop_distance(self) -> float:
        h = self.history[-(self.cfg.atr_window + 5) :]
        return float(self.cfg.stop_k_atr * atr_rel(self._bars(h), self.cfg.atr_window)[-1])

    def capital(self) -> float:
        bal = float(self._call(self.ex.balance_usdt))
        self.state.last_balance_usdt = bal
        return min(bal, self.cfg.capital_usdt) if self.cfg.capital_usdt else bal

    # ------------------------------------------------------------------ órdenes
    def _open(self, side: int, k: Kline, rules: SizingRules | None = None) -> None:
        assert self.filters is not None
        st = self.state
        d = self.stop_distance()
        if not np.isfinite(d) or d <= 0:
            self.j.log("abstain", reason="ATR no disponible")
            return
        cap = self.capital()
        sz = size_position(cap, k.close, d, self.filters, rules or self.cfg.sizing)
        self.j.log(
            "sizing",
            **{kk: (str(v) if isinstance(v, Decimal) else v) for kk, v in asdict(sz).items()},
            stop_dist=d,
            capital=cap,
            balance=st.last_balance_usdt,
        )
        if not sz.ok:
            self.j.log("abstain", reason=sz.reason)
            return
        cid = self._cid("L" if side > 0 else "S", k.open_time_ms)
        fill = self._send(
            lambda: self.ex.market_order(
                self.cfg.symbol, "BUY" if side > 0 else "SELL", sz.qty, cid, False
            ),
            cid,
        )
        if fill.executed_qty <= 0:
            self.j.log("entry_not_filled", status=fill.status, client_id=cid)
            return
        stop = self.filters.round_price(fill.avg_price * (1 - side * d))
        st.position_side, st.position_qty, st.entry_price = (
            side,
            str(fill.executed_qty),
            fill.avg_price,
        )
        st.entry_ms, st.entry_client_id = fill.time_ms or self.server_now(), cid
        st.stop_price, st.stop_client_id = str(stop), self._cid("X", k.open_time_ms)
        slip_bps = (fill.avg_price / k.close - 1) * 1e4 * side
        self.j.log(
            "entry_filled",
            side=side,
            qty=str(fill.executed_qty),
            price=fill.avg_price,
            ref_close=k.close,
            slippage_bps=slip_bps,
            status=fill.status,
            client_id=cid,
            stop=str(stop),
        )
        self._save()
        self._place_stop(stop, st.stop_client_id)
        if fill.status != "FILLED" and st.position_side != 0:
            self._halt(f"entrada parcial ({fill.status}); posición protegida con stop: revisar")

    def _place_stop(self, stop: Decimal, cid: str) -> None:
        side = "SELL" if self.state.position_side > 0 else "BUY"
        try:
            self._send(lambda: self.ex.stop_market_close(self.cfg.symbol, side, stop, cid), cid)
            self.j.log("stop_placed", stop=str(stop), client_id=cid)
        except RejectedError as e:
            if e.code == -4130:  # ya hay un stop closePosition en ese sentido
                orders = self._call(lambda: self.ex.open_orders(self.cfg.symbol))
                if any(o.get("clientOrderId") == cid for o in orders):
                    self.j.log("stop_placed", stop=str(stop), client_id=cid, note="ya existía")
                else:
                    self._halt(
                        "hay un stop ajeno (closePosition) en el exchange: revisar manualmente"
                    )
                return
            # Si el stop ya se habría disparado, se cierra a mercado de inmediato (riesgo acotado).
            self.j.log("stop_rejected_close_now", code=e.code, msg=str(e))
            pos = self._call(lambda: self.ex.position(self.cfg.symbol))
            if pos.side != 0:
                self._close(pos.qty, None, reason="stop rechazado: cierre inmediato")

    def _close(self, qty: Decimal, k: Kline | None, reason: str = "señal") -> None:
        cid = self._cid("C", k.open_time_ms if k else self.server_now())
        side = "SELL" if qty > 0 else "BUY"
        try:
            fill = self._send(
                lambda: self.ex.market_order(self.cfg.symbol, side, abs(qty), cid, True), cid
            )
        except RejectedError as e:
            if e.code != -2022:
                raise
            # La posición ya no existe: el stop se ejecutó entre la lectura y el cierre.
            self.j.log("close_race_position_gone", code=e.code)
            self._call(lambda: self.ex.cancel_all(self.cfg.symbol))
            self._record_close("stop o cierre externo", self.server_now())
            return
        self._call(lambda: self.ex.cancel_all(self.cfg.symbol))
        self.j.log(
            "exit_filled",
            qty=str(fill.executed_qty),
            price=fill.avg_price,
            status=fill.status,
            client_id=cid,
        )
        self._record_close(reason, fill.time_ms or self.server_now())

    def _record_close(self, reason: str, end_ms: int) -> None:
        st = self.state
        if self.cfg.income_settle_s > 0:
            self.sleep(self.cfg.income_settle_s)
        pad = self.cfg.income_pad_ms
        r = self._call(
            lambda: self.ex.income_between(self.cfg.symbol, st.entry_ms - pad, end_ms + pad)
        )
        net = r["realized_pnl"] - r["commission"] + r["funding"]
        st.day_realized_usdt += net
        st.total_realized_usdt += net
        st.total_fees_usdt += r["commission"]
        st.total_funding_usdt += r["funding"]
        st.consecutive_losses = st.consecutive_losses + 1 if net < 0 else 0
        st.peak_equity_usdt = max(st.peak_equity_usdt, st.total_realized_usdt)
        st.max_drawdown_usdt = max(
            st.max_drawdown_usdt, st.peak_equity_usdt - st.total_realized_usdt
        )
        st.trades.append(
            {
                "side": st.position_side,
                "qty": st.position_qty,
                "entry_price": st.entry_price,
                "entry_ms": st.entry_ms,
                "close_ms": end_ms,
                "stop_price": st.stop_price,
                "reason": reason,
                "net_usdt": net,
                **r,
            }
        )
        self.j.log("position_closed", reason=reason, net_usdt=net, **r)
        st.position_side, st.position_qty, st.entry_price, st.stop_price, st.stop_client_id = (
            0,
            "0",
            0.0,
            "",
            "",
        )
        self._save()
        self._check_breakers()

    # ------------------------------------------------------------------ utilidades
    def _send(self, fn: Callable[[], Fill], cid: str) -> Fill:
        """Envía una orden con reintentos SEGUROS: tras un error transitorio, consulta la orden por
        su clientOrderId antes de volver a enviarla."""
        last: Exception | None = None
        for attempt in range(self.cfg.max_retries):
            try:
                return fn()
            except TransientError as e:
                last = e
                self.j.log(
                    "order_transient_error", client_id=cid, attempt=attempt, code=e.code, msg=str(e)
                )
                self.sleep(min(2.0**attempt, 8.0))
                found: Fill | None = self._call(lambda: self.ex.query_order(self.cfg.symbol, cid))
                if found is not None:
                    self.j.log("order_found_after_error", client_id=cid, status=found.status)
                    return found
        assert last is not None
        raise last

    def _call(self, fn: Callable[[], Any]) -> Any:
        for attempt in range(self.cfg.max_retries):
            try:
                return fn()
            except TransientError:
                if attempt == self.cfg.max_retries - 1:
                    raise
                self.sleep(min(2.0**attempt, 8.0))
        return None

    def _backfill(self, start_ms: int, end_ms: int) -> None:
        got = self._call(lambda: self.ex.klines(self.cfg.symbol, "1h", 100))
        missing = [
            x
            for x in got
            if start_ms <= x.open_time_ms < end_ms and x.close_time_ms < self.server_now()
        ]
        for x in missing:
            if (
                not self.history
                or x.open_time_ms == self.history[-1].open_time_ms + self.cfg.interval_ms
            ):
                self.history.append(x)
        self.j.log("backfill", requested_from=start_ms, requested_to=end_ms, filled=len(missing))

    def _cid(self, tag: str, bar_ms: int) -> str:
        return f"{self.cfg.client_prefix}{tag}{bar_ms // 1000}"[:36]

    def _new_day(self, ms: int) -> None:
        day = datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%d")
        if day != self.state.day:
            self.state.day, self.state.day_realized_usdt = day, 0.0

    def _check_breakers(self) -> None:
        st, b = self.state, self.cfg.breakers
        cap = self.capital()
        if st.day_realized_usdt < -b.max_daily_loss_frac * max(cap - st.day_realized_usdt, 1e-9):
            self._halt(f"pérdida diaria {st.day_realized_usdt:.4f} USDT supera el límite")
        if st.consecutive_losses >= b.max_consecutive_losses:
            self._halt(f"{st.consecutive_losses} pérdidas consecutivas")

    def _halt(self, reason: str) -> None:
        if self.state.halted and self.state.halt_reason == reason:
            return
        self.state.halted, self.state.halt_reason = True, reason
        self.j.log("HALT", reason=reason)
        self._save()

    def resume(self, note: str) -> None:
        """Reanudación MANUAL tras revisar la causa de la detención (la decide el usuario)."""
        self.j.log("RESUME", previous_reason=self.state.halt_reason, note=note)
        self.state.halted, self.state.halt_reason = False, ""
        self.state.consecutive_losses, self.state.api_error_streak = 0, 0
        self._save()

    def _save(self) -> None:
        self.store.save(self.state)

    def status(self) -> dict[str, Any]:
        return {
            "state": asdict(self.state),
            "strategy": self.cfg.spec.key,
            "symbol": self.cfg.symbol,
            "venue": self.ex.venue,
            "filters": str(self.filters),
            "fees": self.fees,
        }


def default_paths(root: Path, mode: str) -> tuple[Path, Path]:
    base = root / "data" / "live" / mode
    return base / "state.json", base / "journal.jsonl"

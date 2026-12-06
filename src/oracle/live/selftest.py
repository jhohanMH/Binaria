"""Autoprueba de extremo a extremo contra un venue: Binance Demo Trading o Testnet (o el simulador).

Recorre el ciclo completo con el MISMO código del motor: señal → validación → dimensionamiento →
orden → confirmación → apertura → stop → gestión (reinicio del proceso y restauración del stop) →
cierre → registro → conciliación del PnL con el historial de ingresos del exchange. Incluye pruebas
de fallo que deben ser RECHAZADAS sin efectos (precisión, nocional mínimo, reduce-only sin posición,
stop que se dispararía al instante), una respuesta de orden perdida (no debe duplicar la posición) y
una vela duplicada. Nunca se ejecuta con dinero real. Si algo falla, cierra lo que la propia
autoprueba abrió y lo deja registrado.
"""

from __future__ import annotations

import json
import time
import traceback
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from oracle.live.engine import Breakers, Engine, EngineConfig
from oracle.live.exchange import ExchangeAPI, Fill, Kline, Position, RejectedError, TransientError
from oracle.live.sizing import SizingRules, size_position
from oracle.live.state import Journal, StateStore


class LostOnce:
    """Envoltorio que, armado, deja pasar UNA orden a mercado y 'pierde' su respuesta."""

    def __init__(self, inner: ExchangeAPI) -> None:
        self.inner, self.venue, self.armed, self.lost = inner, inner.venue, False, 0

    def server_time_ms(self) -> int:
        return self.inner.server_time_ms()

    def exchange_info(self) -> dict[str, Any]:
        return self.inner.exchange_info()

    def klines(self, symbol: str, interval: str, limit: int) -> list[Kline]:
        return self.inner.klines(symbol, interval, limit)

    def position(self, symbol: str) -> Position:
        return self.inner.position(symbol)

    def open_orders(self, symbol: str) -> list[dict[str, Any]]:
        return self.inner.open_orders(symbol)

    def market_order(
        self, symbol: str, side: str, qty: Decimal, client_id: str, reduce_only: bool
    ) -> Fill:
        f = self.inner.market_order(symbol, side, qty, client_id, reduce_only)
        if self.armed:
            self.armed = False
            self.lost += 1
            raise TransientError("respuesta perdida (inyectada por la autoprueba)", -1007)
        return f

    def stop_market_close(
        self, symbol: str, side: str, stop_price: Decimal, client_id: str
    ) -> Fill:
        return self.inner.stop_market_close(symbol, side, stop_price, client_id)

    def cancel_all(self, symbol: str) -> None:
        self.inner.cancel_all(symbol)

    def query_order(self, symbol: str, client_id: str) -> Fill | None:
        return self.inner.query_order(symbol, client_id)

    def balance_usdt(self) -> float:
        return self.inner.balance_usdt()

    def commission(self, symbol: str) -> tuple[float, float]:
        return self.inner.commission(symbol)

    def prepare_symbol(self, symbol: str, leverage: int) -> dict[str, Any]:
        return self.inner.prepare_symbol(symbol, leverage)

    def income_between(self, symbol: str, start_ms: int, end_ms: int) -> dict[str, float]:
        return self.inner.income_between(symbol, start_ms, end_ms)


def run_selftest(  # noqa: PLR0912, PLR0915
    ex: ExchangeAPI,
    symbol: str,
    workdir: Path,
    *,
    label: str,
    capital_usdt: float = 50.0,
    now_ms: Callable[[], int] = lambda: int(time.time() * 1000),
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    if ex.venue == "live":
        raise RuntimeError("la autoprueba nunca se ejecuta con dinero real")
    workdir.mkdir(parents=True, exist_ok=True)
    steps: list[dict[str, Any]] = []
    report: dict[str, Any] = {
        "executed_against": label,
        "venue": ex.venue,
        "symbol": symbol,
        "started_utc": datetime.now(UTC).isoformat(),
        "steps": steps,
    }

    def rec(name: str, ok: bool, **detail: Any) -> None:
        steps.append(
            {
                "step": name,
                "ok": bool(ok),
                **{k: (str(v) if isinstance(v, Decimal) else v) for k, v in detail.items()},
            }
        )

    wrapped = LostOnce(ex)
    cfg = EngineConfig(
        symbol=symbol,
        capital_usdt=capital_usdt,
        breakers=Breakers(max_bar_delay_s=10**9),
        client_prefix="OST",
    )
    store, journal = StateStore(workdir / "state.json"), Journal(workdir / "journal.jsonl")
    opened_by_test = False
    try:
        eng = Engine(cfg, wrapped, store, journal, now_ms=now_ms, sleep=sleep)
        eng.start()
        rec(
            "conectividad_y_reloj",
            not eng.state.halted,
            drift_ms=eng.offset_ms,
            halt_reason=eng.state.halt_reason,
        )
        f = eng.filters
        assert f is not None
        rec(
            "filtros_del_simbolo",
            f.status == "TRADING",
            tick_size=f.tick_size,
            step_size=f.market_step_size,
            min_qty=f.market_min_qty,
            min_notional=f.min_notional,
            status=f.status,
        )
        rec("comisiones", True, maker=eng.fees[0], taker=eng.fees[1])
        prep = next((e for e in journal.tail(50) if e["event"] == "symbol_prepared"), {})
        rec(
            "simbolo_1x_aislado_one_way",
            prep.get("leverage") == 1 and not prep.get("dual_side_position"),
            leverage=prep.get("leverage"),
            margin_type=prep.get("margin_type"),
            hedge=prep.get("dual_side_position"),
        )
        cap = eng.capital()
        rec(
            "saldo",
            eng.state.last_balance_usdt > 0,
            balance_usdt=eng.state.last_balance_usdt,
            sizing_capital_usdt=cap,
        )
        if eng.state.halted:
            return report
        pos0, ord0 = ex.position(symbol), ex.open_orders(symbol)
        rec(
            "precondiciones_sin_posicion_ni_ordenes",
            pos0.side == 0 and not ord0,
            position=pos0.qty,
            open_orders=len(ord0),
        )
        if pos0.side != 0 or ord0:
            return report  # nunca se toca una posición o una orden ajena

        k = eng.history[-1]
        price = Decimal(str(k.close))
        q_ok = f.ceil_qty_for_notional(f.min_notional * Decimal("1.2"), price)

        def expect_reject(name: str, fn: Callable[[], Any]) -> None:
            try:
                fn()
                ok, code, msg = False, None, "ACEPTADA (debía rechazarse)"
            except RejectedError as e:
                ok, code, msg = True, e.code, str(e)
            flat = ex.position(symbol).side == 0
            rec(name, ok and flat, code=code, msg=msg[:200], position_flat=flat)

        expect_reject(
            "rechazo_precision",
            lambda: ex.market_order(
                symbol,
                "BUY",
                q_ok + f.market_step_size / 10,
                "OSTP" + str(k.open_time_ms // 1000),
                False,
            ),
        )
        if f.market_min_qty * price < f.min_notional:
            expect_reject(
                "rechazo_nocional_minimo",
                lambda: ex.market_order(
                    symbol, "BUY", f.market_min_qty, "OSTN" + str(k.open_time_ms // 1000), False
                ),
            )
        expect_reject(
            "rechazo_reduce_only_sin_posicion",
            lambda: ex.market_order(
                symbol, "SELL", q_ok, "OSTR" + str(k.open_time_ms // 1000), True
            ),
        )

        # Ciclo con el motor: la señal real se registra; se fuerza LARGO para recorrer el ciclo.
        rec(
            "senal_de_la_estrategia",
            True,
            strategy=cfg.spec.key,
            target=eng._target(),
            bar_open_ms=k.open_time_ms,
            close=k.close,
        )
        d = eng.stop_distance()
        sz = size_position(cap, k.close, d, f, cfg.sizing)
        rules: SizingRules | None = None
        if sz.ok:
            rec(
                "dimensionamiento_reglas_reales",
                True,
                qty=sz.qty,
                notional=sz.notional,
                risk_usdt=sz.risk_usdt,
                stop_dist=d,
            )
        else:
            rules = SizingRules(max_risk_frac=1.0, max_notional_frac=1.0, max_margin_frac=1.0)
            rec(
                "dimensionamiento_reglas_reales",
                True,
                abstains=True,
                reason=sz.reason,
                stop_dist=d,
                note="la regla real se abstiene; la autoprueba usa la orden mínima válida",
            )
        wrapped.armed = (
            True  # la respuesta de la entrada se pierde: el motor debe consultar, no reenviar
        )
        eng._open(+1, k, rules)
        opened_by_test = ex.position(symbol).side != 0
        pos1 = ex.position(symbol)
        rec(
            "apertura_confirmada",
            eng.state.position_side == 1
            and pos1.side == 1
            and abs(pos1.qty) == Decimal(eng.state.position_qty),
            qty_exchange=pos1.qty,
            qty_state=eng.state.position_qty,
            entry_price=eng.state.entry_price,
        )
        rec(
            "respuesta_perdida_sin_duplicar",
            wrapped.lost == 1 and abs(pos1.qty) == Decimal(eng.state.position_qty),
            lost_responses=wrapped.lost,
        )
        ords = ex.open_orders(symbol)
        rec(
            "stop_colocado",
            any(o.get("clientOrderId") == eng.state.stop_client_id for o in ords),
            stop=eng.state.stop_price,
            client_id=eng.state.stop_client_id,
        )

        bad_stop = f.round_price(float(price) * 1.05)  # stop de venta por ENCIMA del mercado
        try:
            ex.stop_market_close(symbol, "SELL", bad_stop, "OSTB" + str(k.open_time_ms // 1000))
            ok_b, code_b = False, None
        except RejectedError as e:
            ok_b, code_b = True, e.code
        pos_b = ex.position(symbol)
        rec(
            "rechazo_stop_inmediato",
            ok_b and pos_b.qty == pos1.qty,
            code=code_b,
            position_unchanged=pos_b.qty == pos1.qty,
        )

        # Reinicio del proceso con el stop perdido: el motor nuevo lo restaura y no abre nada.
        ex.cancel_all(symbol)
        eng2 = Engine(cfg, ex, store, journal, now_ms=now_ms, sleep=sleep)
        eng2.start()
        pos2, ords2 = ex.position(symbol), ex.open_orders(symbol)
        rec(
            "reinicio_restaura_stop",
            any(o.get("clientOrderId") == eng2.state.stop_client_id for o in ords2)
            and pos2.qty == pos1.qty
            and not eng2.state.halted,
            position=pos2.qty,
            open_orders=len(ords2),
        )
        eng2.on_bar(k)
        rec(
            "vela_duplicada_ignorada",
            journal.tail(1)[0]["event"] == "bar_ignored" and ex.position(symbol).qty == pos1.qty,
        )

        eng2._close(pos2.qty, None, reason="cierre de la autoprueba")
        pos3, ords3 = ex.position(symbol), ex.open_orders(symbol)
        rec(
            "cierre_y_cancelacion_del_stop",
            pos3.side == 0 and not ords3,
            position=pos3.qty,
            open_orders=len(ords3),
        )
        opened_by_test = pos3.side != 0

        tr = eng2.state.trades[-1] if eng2.state.trades else {}
        exits = [e for e in journal.tail(200) if e["event"] == "exit_filled"]
        if tr and exits:
            qty = float(tr["qty"])
            entry, exit_px = float(tr["entry_price"]), float(exits[-1]["price"])
            realized_est = (exit_px - entry) * qty
            fees_est = eng2.fees[1] * (entry + exit_px) * qty
            tol = max(0.01, 2e-4 * entry * qty)
            ok_r = abs(tr["realized_pnl"] - realized_est) <= tol
            ok_c = tr.get("commission_non_usdt", 0) > 0 or abs(tr["commission"] - fees_est) <= max(
                0.01, 0.3 * fees_est
            )
            rec(
                "conciliacion_pnl_con_historial_de_ingresos",
                ok_r and ok_c,
                realized_exchange=tr["realized_pnl"],
                realized_from_fills=realized_est,
                commission_exchange=tr["commission"],
                commission_estimated=fees_est,
                funding=tr["funding"],
                net_usdt=tr["net_usdt"],
            )
            slips = [
                e.get("slippage_bps") for e in journal.tail(200) if e["event"] == "entry_filled"
            ]
            rec(
                "deslizamiento_medido",
                True,
                entry_slippage_bps_vs_last_close=slips[-1] if slips else None,
            )
        else:
            rec(
                "conciliacion_pnl_con_historial_de_ingresos", False, note="sin operación registrada"
            )
    except Exception as e:
        rec(
            "error_inesperado",
            False,
            error=f"{type(e).__name__}: {e}",
            trace=traceback.format_exc()[-1500:],
        )
    finally:
        if opened_by_test:
            try:
                ex.cancel_all(symbol)
                p = ex.position(symbol)
                if p.side != 0:
                    ex.market_order(
                        symbol,
                        "SELL" if p.qty > 0 else "BUY",
                        abs(p.qty),
                        "OSTZ" + str(int(time.time())),
                        True,
                    )
                rec("limpieza", ex.position(symbol).side == 0)
            except Exception as e:
                rec(
                    "limpieza",
                    False,
                    error=f"{type(e).__name__}: {e}",
                    action="CIERRE MANUAL NECESARIO en el venue de prueba",
                )
        report["finished_utc"] = datetime.now(UTC).isoformat()
        report["passed"] = bool(steps) and all(s["ok"] for s in steps)
        (workdir / "selftest_report.json").write_text(
            json.dumps(report, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8"
        )
    return report

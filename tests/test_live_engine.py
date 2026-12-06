"""Pruebas del motor de ejecución con el exchange SIMULADO (no es Binance)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from oracle.futures.backtest import Costs, StopRule, run
from oracle.futures.strategies import Bars, Spec
from oracle.live.engine import HOUR_MS, Breakers, Engine, EngineConfig
from oracle.live.exchange import Kline, RejectedError, TransientError
from oracle.live.fake import FakeExchange, default_exchange_info
from oracle.live.filters import FilterError, SymbolFilters
from oracle.live.gate import LiveBlockedError, assert_live_allowed
from oracle.live.sizing import SizingRules, minimum_capital, size_position
from oracle.live.state import Journal, StateStore

SPEC = Spec("TSMOM", {"L": 24.0, "H": 4.0, "z0": 0.0})
T0 = 1_700_006_400_000  # múltiplo de 24 h (UTC 00:00)


def make_klines(n: int = 900, seed: int = 7, price: float = 2000.0) -> list[Kline]:
    rng = np.random.default_rng(seed)
    r = rng.normal(0.0, 0.006, n) + 0.002 * np.sin(np.arange(n) / 60)
    c = price * np.exp(np.cumsum(r))
    o = np.concatenate([[price], c[:-1]])
    hi = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.002, n)))
    lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.002, n)))
    return [
        Kline(
            T0 + i * HOUR_MS,
            float(o[i]),
            float(hi[i]),
            float(lo[i]),
            float(c[i]),
            1.0,
            T0 + (i + 1) * HOUR_MS - 1,
        )
        for i in range(n)
    ]


def setup(
    tmp: Path, ks: list[Kline], warm: int = 300, balance: float = 1e6, **cfg_kw: object
) -> tuple[Engine, FakeExchange]:
    ex = FakeExchange(balance=balance)
    ex.history = ks[:warm]  # type: ignore[attr-defined]
    ex.last_price = ks[warm - 1].close
    ex.clock_ms = ks[warm - 1].close_time_ms + 1
    kw = {"sizing": SizingRules(max_notional_frac=0.5, max_risk_frac=0.5), **cfg_kw}
    cfg = EngineConfig(spec=SPEC, **kw)  # type: ignore[arg-type]
    eng = Engine(
        cfg,
        ex,
        StateStore(tmp / "state.json"),
        Journal(tmp / "journal.jsonl"),
        now_ms=lambda: ex.clock_ms,
        sleep=lambda s: None,
    )
    eng.start()
    return eng, ex


def feed(eng: Engine, ex: FakeExchange, ks: list[Kline]) -> None:
    for k in ks:
        ex.on_bar(k)
        ex.history.append(k)  # type: ignore[attr-defined]
        eng.on_bar(k)


def test_engine_reproduces_backtest_trades(tmp_path: Path) -> None:
    ks = make_klines()
    warm = 2  # ambos parten planos y sin historia suficiente: quedan sincronizados
    # Sin interruptores: el backtest no los modela (aquí solo se compara la lógica de operaciones).
    eng, ex = setup(
        tmp_path,
        ks,
        warm,
        breakers=Breakers(max_consecutive_losses=10**6, max_daily_loss_frac=10.0),
    )
    feed(eng, ex, ks[warm:])
    b = Bars(
        np.array([k.open_time_ms // 1000 for k in ks]),
        np.array([k.open for k in ks]),
        np.array([k.high for k in ks]),
        np.array([k.low for k in ks]),
        np.array([k.close for k in ks]),
    )
    res = run(b, SPEC.side(b), np.zeros(0, np.int64), np.zeros(0), costs=Costs(), stop=StopRule())
    bt = [
        (t.entry_t * 1000, t.side, t.reason)
        for t in res.trades
        if t.entry_i > warm and t.reason != "end"
    ]
    live = [(tr["entry_ms"], tr["side"], tr["reason"]) for tr in eng.state.trades]
    # El motor registra la hora de ejecución del exchange (segundos después de la apertura de la
    # vela
    # siguiente a la decisión); el backtest ejecuta en esa misma apertura.
    live_norm = [
        (ms // HOUR_MS * HOUR_MS, s, "stop" if "stop" in r else "signal") for ms, s, r in live
    ]
    assert not eng.state.halted
    assert len(bt) >= 10
    assert [(s, r) for _, s, r in bt] == [(s, r) for _, s, r in live_norm]
    assert [ms for ms, _, _ in bt] == [ms for ms, _, _ in live_norm]


def test_full_cycle_journal_and_pnl_reconciliation(tmp_path: Path) -> None:
    ks = make_klines(600)
    eng, ex = setup(tmp_path, ks, 300, balance=50.0, sizing=SizingRules())
    start_bal = 50.0
    feed(eng, ex, ks[300:])
    events = [e["event"] for e in eng.j.tail(100000)]
    for ev in ("start", "signal", "sizing", "entry_filled", "stop_placed", "position_closed"):
        assert ev in events, ev
    open_pnl = 0.0 if eng.state.position_side == 0 else None
    if (
        open_pnl is not None
    ):  # sin posición abierta: el saldo concilia exactamente con lo registrado
        assert ex.balance - start_bal == pytest.approx(eng.state.total_realized_usdt, abs=1e-9)
    assert all(Decimal(t.get("side", 0)) in (Decimal(1), Decimal(-1)) for t in eng.state.trades)


class LostResponseExchange(FakeExchange):
    """La orden llega al exchange pero la respuesta se pierde una vez (error transitorio)."""

    lost = False

    def market_order(self, symbol: str, side: str, qty: Decimal, client_id: str, reduce_only: bool):  # type: ignore[no-untyped-def]
        f = super().market_order(symbol, side, qty, client_id, reduce_only)
        if not self.lost:
            self.lost = True
            raise TransientError("timeout leyendo la respuesta", -1007)
        return f


def test_lost_response_does_not_duplicate_position(tmp_path: Path) -> None:
    ks = make_klines(600)
    ex = LostResponseExchange(balance=1e6)
    ex.history = ks[:300]  # type: ignore[attr-defined]
    ex.last_price, ex.clock_ms = ks[299].close, ks[299].close_time_ms + 1
    eng = Engine(
        EngineConfig(spec=SPEC, sizing=SizingRules(max_notional_frac=0.5, max_risk_frac=0.5)),
        ex,
        StateStore(tmp_path / "s.json"),
        Journal(tmp_path / "j.jsonl"),
        now_ms=lambda: ex.clock_ms,
        sleep=lambda s: None,
    )
    eng.start()
    for k in ks[300:]:
        ex.on_bar(k)
        eng.on_bar(k)
        if eng.state.position_side != 0:
            break
    assert ex.lost
    assert ex.market_fills == 1  # una sola orden: el motor consultó antes de reenviar
    assert abs(ex.position("ETHUSDT").qty) == Decimal(eng.state.position_qty)
    assert any(e["event"] == "order_transient_error" for e in eng.j.tail(10000))


def test_structural_rejection_halts(tmp_path: Path) -> None:
    ks = make_klines(600)
    eng, ex = setup(tmp_path, ks, 300)
    for k in ks[300:]:
        ex.on_bar(k)
        if (
            eng._target() != eng.state.prev_target
        ):  # en la próxima señal, el exchange rechaza la orden
            ex.fail_on["market_order"] = [RejectedError("Precision is over the maximum", -1111)]
            eng.on_bar(k)
            break
        eng.on_bar(k)
    assert eng.state.halted and "-1111" in eng.state.halt_reason


def test_late_and_duplicate_bars_do_not_trade(tmp_path: Path) -> None:
    ks = make_klines(600)
    eng, ex = setup(tmp_path, ks, 300)
    k = ks[300]
    ex.on_bar(k)
    ex.clock_ms = k.close_time_ms + 10 * 60_000  # llega 10 min tarde
    n_before = len(ex._orders)
    eng.on_bar(k)
    assert (
        any(e["event"] == "late_bar_no_trade" for e in eng.j.tail(1000))
        or eng.state.last_signal.get("delay_s", 0) > 120
    )
    assert len(ex._orders) == n_before
    eng.on_bar(k)  # repetida
    assert eng.j.tail(1)[0]["event"] == "bar_ignored"


def test_gap_is_backfilled(tmp_path: Path) -> None:
    ks = make_klines(400)
    eng, ex = setup(tmp_path, ks, 300)
    ex.history = ks[:302]  # type: ignore[attr-defined]  # REST conoce las velas 300 y 301
    ex.clock_ms = ks[302].close_time_ms + 1
    ex.on_bar(ks[302])
    eng.on_bar(ks[302])  # el WebSocket entregó la 302 sin la 300 ni la 301
    assert [k.open_time_ms for k in eng.history[-3:]] == [
        ks[300].open_time_ms,
        ks[301].open_time_ms,
        ks[302].open_time_ms,
    ]
    assert any(e["event"] == "backfill" for e in eng.j.tail(100))


def test_restart_restores_missing_stop_without_new_entry(tmp_path: Path) -> None:
    ks = make_klines(700)
    eng, ex = setup(tmp_path, ks, 300)
    i = 300
    while eng.state.position_side == 0:
        ex.on_bar(ks[i])
        ex.history.append(ks[i])  # type: ignore[attr-defined]
        eng.on_bar(ks[i])
        i += 1
    qty = ex.position("ETHUSDT").qty
    ex._stop = None  # el stop se perdió (p. ej., cancelado manualmente o caída)
    eng2 = Engine(
        eng.cfg,
        ex,
        StateStore(tmp_path / "state.json"),
        Journal(tmp_path / "journal.jsonl"),
        now_ms=lambda: ex.clock_ms,
        sleep=lambda s: None,
    )
    eng2.start()
    assert ex._stop is not None and ex.position("ETHUSDT").qty == qty
    assert any(e["event"] == "stop_restored" for e in eng2.j.tail(50))


def test_unknown_position_and_clock_drift_halt(tmp_path: Path) -> None:
    ks = make_klines(400)
    ex = FakeExchange(balance=1e6)
    ex.history = ks[:300]  # type: ignore[attr-defined]
    ex.last_price, ex.clock_ms = ks[299].close, ks[299].close_time_ms + 1
    ex._pos_qty, ex._entry = Decimal("0.010"), 2000.0  # posición abierta fuera del motor
    eng = Engine(
        EngineConfig(spec=SPEC),
        ex,
        StateStore(tmp_path / "a.json"),
        Journal(tmp_path / "a.jsonl"),
        now_ms=lambda: ex.clock_ms,
        sleep=lambda s: None,
    )
    eng.start()
    assert eng.state.halted and "desconocida" in eng.state.halt_reason
    ex2 = FakeExchange(balance=1e6, clock_offset_ms=5000)
    ex2.history = ks[:300]  # type: ignore[attr-defined]
    ex2.clock_ms = ks[299].close_time_ms + 1
    eng2 = Engine(
        EngineConfig(spec=SPEC),
        ex2,
        StateStore(tmp_path / "b.json"),
        Journal(tmp_path / "b.jsonl"),
        now_ms=lambda: ex2.clock_ms,
        sleep=lambda s: None,
    )
    eng2.start()
    assert eng2.state.halted and "reloj" in eng2.state.halt_reason


def test_consecutive_losses_breaker(tmp_path: Path) -> None:
    ks = make_klines(1500, seed=3)
    eng, ex = setup(
        tmp_path, ks, 300, breakers=Breakers(max_consecutive_losses=2, max_daily_loss_frac=1.0)
    )
    feed(eng, ex, ks[300:])
    losses = [t["net_usdt"] < 0 for t in eng.state.trades]
    assert eng.state.halted and "consecutivas" in eng.state.halt_reason
    assert losses[-2:] == [True, True]


def test_sizing_for_50_usdt_and_filters() -> None:
    f = SymbolFilters.from_exchange_info(default_exchange_info("ETHUSDT"), "ETHUSDT")
    ok = size_position(50.0, 2000.0, 0.025, f, SizingRules())
    assert ok.ok and ok.notional >= 20 and ok.notional <= 25 and ok.risk_frac <= 0.015
    assert ok.qty == Decimal("0.010")
    wide = size_position(50.0, 2000.0, 0.06, f, SizingRules())
    assert not wide.ok and "capital necesario" in wide.reason
    assert minimum_capital(2000.0, 0.06, f, SizingRules()) > 100
    btc = SymbolFilters.from_exchange_info(default_exchange_info("BTCUSDT"), "BTCUSDT")
    assert not size_position(
        50.0, 90000.0, 0.02, btc, SizingRules()
    ).ok  # 50 USDT mínimos > 50 % del capital
    assert f.floor_qty(0.0129) == Decimal("0.012") and f.round_price(2000.006) == Decimal("2000.01")
    with pytest.raises(FilterError):
        f.validate_order(Decimal("0.005"), Decimal("2000"))  # 10 USDT < 20 de nocional mínimo
    with pytest.raises(FilterError):
        f.validate_order(Decimal("0.0105"), Decimal("2000"))  # no es múltiplo del paso


def test_live_mode_is_blocked_without_certificate(tmp_path: Path) -> None:
    with pytest.raises(LiveBlockedError):
        assert_live_allowed(tmp_path, SPEC.key)

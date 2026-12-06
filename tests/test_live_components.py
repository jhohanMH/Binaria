"""Pruebas del resto del sistema de ejecución: casos límite del motor, feed, panel, autoprueba,
configuración y adaptador de Binance (sin red, salvo la prueba marcada ``network``)."""

from __future__ import annotations

import itertools
import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from binance_common import errors as bce

from oracle.futures.strategies import Spec
from oracle.live.app import engine_config, load_config, main
from oracle.live.binance import BinanceUSDM, _wrap, describe_public
from oracle.live.dashboard import build_status
from oracle.live.engine import HOUR_MS, Breakers, Engine, EngineConfig
from oracle.live.exchange import Fill, Kline, RejectedError, TransientError
from oracle.live.fake import FakeExchange
from oracle.live.feed import BarFeed, kline_from_ws
from oracle.live.selftest import run_selftest
from oracle.live.selftest_sim import synthetic_market
from oracle.live.sizing import SizingRules
from oracle.live.state import Journal, StateStore
from tests.test_live_engine import SPEC, feed, make_klines, setup


# ------------------------------------------------------------------------------- motor: bordes
def _until_position(eng: Engine, ex: FakeExchange, ks: list[Kline], start: int = 300) -> int:
    i = start
    while eng.state.position_side == 0:
        ex.on_bar(ks[i])
        ex.history.append(ks[i])  # type: ignore[attr-defined]
        eng.on_bar(ks[i])
        i += 1
    return i


def test_funding_is_reconciled_with_balance(tmp_path: Path) -> None:
    ks = make_klines(700)
    eng, ex = setup(tmp_path, ks, 300, balance=50.0, sizing=SizingRules())
    for i, k in enumerate(ks[300:]):
        ex.on_bar(k, funding_rate=0.0003 if (i % 8) == 7 else None)
        ex.history.append(k)  # type: ignore[attr-defined]
        eng.on_bar(k)
    if eng.state.position_side != 0:
        p = ex.position("ETHUSDT")
        eng._close(p.qty, None, reason="fin de prueba")
    assert eng.state.total_funding_usdt != 0.0
    assert ex.balance - 50.0 == pytest.approx(eng.state.total_realized_usdt, abs=1e-9)


def test_stop_fill_race_on_signal_close_is_recorded_not_halted(tmp_path: Path) -> None:
    ks = make_klines(700)
    eng, ex = setup(tmp_path, ks, 300)
    i = _until_position(eng, ex, ks)
    ex._pos_qty, ex._stop = Decimal(0), None  # el stop se ejecutó justo antes del cierre por señal
    eng._close(Decimal(eng.state.position_qty) * eng.state.position_side, ks[i - 1])
    assert eng.state.position_side == 0 and not eng.state.halted
    assert any(e["event"] == "close_race_position_gone" for e in eng.j.tail(50))


def test_partial_entry_is_protected_then_halts(tmp_path: Path) -> None:
    class Partial(FakeExchange):
        def market_order(
            self, symbol: str, side: str, qty: Decimal, client_id: str, reduce_only: bool
        ) -> Fill:
            f = super().market_order(symbol, side, qty, client_id, reduce_only)
            return Fill(
                f.order_id,
                f.client_id,
                "EXPIRED",
                f.avg_price,
                f.executed_qty,
                f.commission_usdt,
                f.time_ms,
            )

    ks = make_klines(700)
    ex = Partial(balance=1e6)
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
    _until_position(eng, ex, ks)
    assert ex._stop is not None  # la parte ejecutada queda protegida
    assert eng.state.halted and "parcial" in eng.state.halt_reason


def test_foreign_stop_halts_instead_of_closing(tmp_path: Path) -> None:
    ks = make_klines(700)
    eng, ex = setup(tmp_path, ks, 300)
    _until_position(eng, ex, ks)
    assert ex._stop is not None
    ex._stop["clientOrderId"] = "MANUAL-USUARIO"  # un stop ajeno ocupa el sentido closePosition
    eng.state.stop_client_id = "ORCX-otro"
    eng.reconcile()
    assert eng.state.halted and "ajeno" in eng.state.halt_reason
    assert ex.position("ETHUSDT").side != 0  # no cierra a ciegas


def test_reduce_only_close_below_min_notional_is_allowed(tmp_path: Path) -> None:
    # Regresión: una posición abierta al mínimo (20 USDT) cuyo nocional cae por debajo del mínimo
    # debe poder cerrarse (reduce-only está exento del nocional mínimo en Binance).
    ex = FakeExchange(balance=50.0)
    ex.last_price = 2000.0
    ex.market_order("ETHUSDT", "BUY", Decimal("0.010"), "a", False)  # 20 USDT
    ex.last_price = 1900.0  # 19 USDT < mínimo
    f = ex.market_order("ETHUSDT", "SELL", Decimal("0.010"), "b", True)
    assert f.status == "FILLED" and ex.position("ETHUSDT").side == 0
    with pytest.raises(RejectedError):
        ex.market_order("ETHUSDT", "BUY", Decimal("0.010"), "c", False)  # una entrada sí se rechaza


def test_long_run_at_50_usdt_never_halts_on_closing(tmp_path: Path) -> None:
    ks = make_klines(900)
    eng, ex = setup(
        tmp_path,
        ks,
        300,
        balance=50.0,
        sizing=SizingRules(),
        breakers=Breakers(max_consecutive_losses=10**6, max_daily_loss_frac=10.0),
    )
    feed(eng, ex, ks[300:])
    assert not eng.state.halted, eng.state.halt_reason
    assert len(eng.state.trades) >= 5


def test_clock_drift_during_run_blocks_trading_without_halt(tmp_path: Path) -> None:
    ks = make_klines(700)
    eng, ex = setup(tmp_path, ks, 300)
    ex.clock_offset_ms = 5_000
    n = len(ex._orders)
    for k in ks[300:340]:
        ex.on_bar(k)
        ex.history.append(k)  # type: ignore[attr-defined]
        eng.on_bar(k)
    assert len(ex._orders) == n and not eng.state.halted
    assert any(e["event"] == "clock_drift_no_trade" for e in eng.j.tail(500))


def test_transient_errors_then_halt_and_protect(tmp_path: Path) -> None:
    ks = make_klines(700)
    eng, ex = setup(tmp_path, ks, 300)
    for k in ks[300:306]:
        ex.on_bar(k)
        ex.fail_on["position"] = [TransientError("timeout", -1007)] * 3  # agota los reintentos
        eng.on_bar(k)
    assert eng.state.halted and "errores de API" in eng.state.halt_reason


def test_start_forces_1x_and_rejects_hedge_mode(tmp_path: Path) -> None:
    ks = make_klines(400)
    eng, ex = setup(tmp_path, ks, 300)
    assert ex.leverage == 1 and not eng.state.halted
    assert any(e["event"] == "symbol_prepared" and e["leverage"] == 1 for e in eng.j.tail(50))
    ex2 = FakeExchange(balance=1e6, hedge_mode=True)
    ex2.history = ks[:300]  # type: ignore[attr-defined]
    ex2.last_price, ex2.clock_ms = ks[299].close, ks[299].close_time_ms + 1
    eng2 = Engine(
        EngineConfig(spec=SPEC),
        ex2,
        StateStore(tmp_path / "h.json"),
        Journal(tmp_path / "h.jsonl"),
        now_ms=lambda: ex2.clock_ms,
        sleep=lambda s: None,
    )
    eng2.start()
    assert eng2.state.halted and "cobertura" in eng2.state.halt_reason


def test_resume_clears_halt(tmp_path: Path) -> None:
    ks = make_klines(400)
    eng, _ = setup(tmp_path, ks, 300)
    eng._halt("prueba")
    eng.resume("revisado")
    assert not eng.state.halted and eng.j.tail(1)[0]["event"] == "RESUME"


# ------------------------------------------------------------------------------- feed
class RestStub:
    def __init__(self, ks: list[Kline]) -> None:
        self.ks, self.calls = ks, 0

    def klines(self, symbol: str, interval: str, limit: int) -> list[Kline]:
        self.calls += 1
        return self.ks[-limit:]


def test_feed_delivers_each_closed_bar_once_in_order() -> None:
    ks = make_klines(10)
    now = [ks[5].close_time_ms + 1000]
    fd = BarFeed("ETHUSDT", RestStub(ks[:6]), now_ms=lambda: now[0])
    fd.set_last(ks[3].open_time_ms)
    live = Kline(ks[5].open_time_ms, 1, 1, 1, 1, 1, ks[5].close_time_ms, closed=False)
    for k in (ks[5], ks[4], ks[4], live):  # desordenadas, repetidas y una vela abierta
        fd.on_ws_kline(k)
    got = fd.next_bars(0.01)
    assert [(k.open_time_ms, s) for k, s in got] == [
        (ks[4].open_time_ms, "ws"),
        (ks[5].open_time_ms, "ws"),
    ]
    assert fd.next_bars(0.01) == [] and fd.status.last_price == 1


def test_feed_rest_fallback_when_websocket_is_silent() -> None:
    ks = make_klines(10)
    rest = RestStub(ks[:7])
    now = [ks[6].close_time_ms + 5_000]
    fd = BarFeed("ETHUSDT", rest, now_ms=lambda: now[0], rest_after_s=15, rest_min_gap_s=10)
    fd.set_last(ks[5].open_time_ms)
    assert fd.next_bars(0.01) == [] and rest.calls == 0  # aún dentro del margen de 15 s
    now[0] = ks[6].close_time_ms + 20_000
    got = fd.next_bars(0.01)
    assert [(k.open_time_ms, s) for k, s in got] == [(ks[6].open_time_ms, "rest")]
    fd.on_ws_kline(ks[6])  # el WebSocket llega tarde con la misma vela: no se duplica
    assert fd.next_bars(0.01) == [] and fd.status.rest_bars == 1


def test_kline_from_ws_payload() -> None:
    k = kline_from_ws(
        {"t": 1, "T": 3_599_999, "o": "1.5", "h": "2", "l": "1", "c": "1.75", "v": "10", "x": True}
    )
    assert k.closed and k.close == 1.75 and k.close_time_ms == 3_599_999


# ------------------------------------------------------------------------------- panel
def test_dashboard_status_from_engine_files(tmp_path: Path) -> None:
    ks = make_klines(700)
    eng, ex = setup(tmp_path, ks, 300, balance=50.0, sizing=SizingRules())
    feed(eng, ex, ks[300:])
    (tmp_path / "feed.json").write_text(
        json.dumps(
            {"connected": True, "last_msg_ms": 1000, "last_price": ks[-1].close, "reconnects": 2}
        )
    )
    d = build_status(
        tmp_path, "demo", {"key": SPEC.key, "symbol": "ETHUSDT", "capital_usdt": 50}, now_ms=3000
    )
    assert d["venue_label"] == "BINANCE DEMO TRADING" and d["health"]["level"] in (
        "good",
        "critical",
    )
    assert d["pnl"]["trades"] == len(eng.state.trades) > 0
    assert d["equity"][-1]["equity"] == pytest.approx(eng.state.total_realized_usdt, abs=1e-5)
    assert d["signal"]["target"] in ("LARGO", "CORTO", "FUERA")
    if eng.state.position_side:
        assert d["position"]["risk_usdt"] > 0
    if not eng.state.position_side:
        assert d["position"]["entry_utc"] == ""
    bodies = [{k: v for k, v in e.items() if k not in ("ts", "count")} for e in d["events"]]
    assert all(a != b for a, b in itertools.pairwise(bodies))  # repetidos agrupados
    paper = build_status(tmp_path / "vacio", "paper", {"key": "x", "symbol": "ETHUSDT"})
    assert paper["venue_label"].startswith("SIMULADO") and paper["health"]["level"] == "serious"


# ------------------------------------------------------------------------------- autoprueba
def test_selftest_harness_passes_on_simulator(tmp_path: Path) -> None:
    ex = FakeExchange(balance=50.0)
    synthetic_market(ex)
    rep = run_selftest(
        ex,
        "ETHUSDT",
        tmp_path,
        label="SIMULADOR LOCAL (no es Binance)",
        now_ms=lambda: ex.clock_ms,
        sleep=lambda s: None,
    )
    names = {s["step"] for s in rep["steps"]}
    assert rep["passed"], [s for s in rep["steps"] if not s["ok"]]
    for n in (
        "respuesta_perdida_sin_duplicar",
        "reinicio_restaura_stop",
        "rechazo_precision",
        "conciliacion_pnl_con_historial_de_ingresos",
    ):
        assert n in names
    assert ex.position("ETHUSDT").side == 0 and ex.market_fills == 2  # una entrada y un cierre
    assert json.loads((tmp_path / "selftest_report.json").read_text())[
        "executed_against"
    ].startswith("SIMULADOR")


def test_selftest_refuses_real_money(tmp_path: Path) -> None:
    ex = FakeExchange(venue="live")
    with pytest.raises(RuntimeError):
        run_selftest(ex, "ETHUSDT", tmp_path, label="x")


def test_selftest_never_touches_foreign_position(tmp_path: Path) -> None:
    ex = FakeExchange(balance=50.0)
    synthetic_market(ex)
    ex._pos_qty, ex._entry = Decimal("0.020"), 2000.0
    rep = run_selftest(
        ex, "ETHUSDT", tmp_path, label="sim", now_ms=lambda: ex.clock_ms, sleep=lambda s: None
    )
    assert (
        not rep["passed"]
        and ex.position("ETHUSDT").qty == Decimal("0.020")
        and ex.market_fills == 0
    )


# --------------------------------------------------------------------- configuración y CLI
def test_example_config_has_no_secrets_and_builds_engine(tmp_path: Path) -> None:
    cfg = load_config(None)
    ec = engine_config(cfg)
    assert ec.spec == Spec("TSMOM", {"L": 72.0, "H": 24.0, "z0": 0.0}) and ec.capital_usdt == 50.0
    assert ec.sizing.leverage == 1 and ec.sizing.risk_frac == 0.01
    bad = tmp_path / "bad.yaml"
    bad.write_text("symbol: ETHUSDT\napi_secret: abc\n")
    with pytest.raises(SystemExit):
        load_config(bad)


def test_cli_live_run_is_blocked(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["run", "--mode", "live"]) == 2
    assert "BLOQUEADO" in capsys.readouterr().err


# --------------------------------------------------------------- adaptador Binance (sin red)
def test_binance_error_mapping_and_fill_parsing() -> None:
    e = _wrap(bce.BadRequestError('{"code":-1111,"msg":"Precision is over the maximum"}'))
    assert isinstance(e, RejectedError) and e.code == -1111
    t = _wrap(bce.ServerError("Service unavailable", 503))
    assert isinstance(t, TransientError)
    r = _wrap(bce.ClientError('{"code":-1021,"msg":"Timestamp outside recvWindow"}'))
    assert isinstance(r, TransientError) and r.code == -1021
    f = BinanceUSDM._fill(
        {
            "orderId": 7,
            "status": "FILLED",
            "avgPrice": "2000.15",
            "executedQty": "0.012",
            "updateTime": 1700000000123,
        },
        "ORCL1",
    )
    assert (
        f.executed_qty == Decimal("0.012") and f.avg_price == 2000.15 and f.time_ms == 1700000000123
    )


def test_binance_requires_env_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ORACLE_BINANCE_API_KEY", raising=False)
    monkeypatch.delenv("ORACLE_BINANCE_API_SECRET", raising=False)
    with pytest.raises(RejectedError):
        BinanceUSDM("demo")


@pytest.mark.network
def test_public_testnet_check() -> None:
    r: dict[str, Any] = describe_public("testnet", "ETHUSDT")
    assert r["status"] == "TRADING" and "MIN_NOTIONAL" in r["filters"]
    ks = BinanceUSDM("testnet", public_only=True).klines("ETHUSDT", "1h", 3)
    assert len(ks) == 3 and ks[1].open_time_ms - ks[0].open_time_ms == HOUR_MS

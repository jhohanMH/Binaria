"""Motor de estrategias de evento (Misión 006) frente al simulador del laboratorio."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from oracle.futures.lab import Costs, simulate
from oracle.live.engine import Breakers, EngineConfig
from oracle.live.event_engine import EventEngine, EventSpec, family_by_name, panel_from_klines
from oracle.live.exchange import Kline
from oracle.live.fake import FakeExchange
from oracle.live.sizing import SizingRules
from oracle.live.state import Journal, StateStore
from tests.test_live_engine import make_klines

SPEC = EventSpec("H028_VARIANCE_RATIO", {"k": 4.0, "d": 0.2}, h=8, stop_k=15.0)


def _engine(
    tmp: Path, ks: list[Kline], warm: int, stop_k: float = 15.0
) -> tuple[EventEngine, FakeExchange]:
    ex = FakeExchange(balance=1e6)
    ex.history = ks[:warm]  # type: ignore[attr-defined]
    ex.last_price, ex.clock_ms = ks[warm - 1].close, ks[warm - 1].close_time_ms + 1
    cfg = EngineConfig(
        stop_k_atr=stop_k,  # stop muy lejano: se compara solo la lógica de entrada/salida
        history_bars=5000,
        sizing=SizingRules(max_notional_frac=0.5, max_risk_frac=10.0),
        breakers=Breakers(max_consecutive_losses=10**6, max_daily_loss_frac=10.0),
    )
    eng = EventEngine(
        cfg,
        SPEC,
        ex,
        StateStore(tmp / "s.json"),
        Journal(tmp / "j.jsonl"),
        now_ms=lambda: ex.clock_ms,
        sleep=lambda s: None,
    )
    eng.start()
    return eng, ex


def test_event_engine_reproduces_lab_trades(tmp_path: Path) -> None:
    ks = make_klines(1500)
    warm = 400
    eng, ex = _engine(tmp_path, ks, warm)
    for k in ks[warm:]:
        ex.on_bar(k)
        ex.history.append(k)  # type: ignore[attr-defined]
        eng.on_bar(k)
    p = panel_from_klines("ETHUSDT", ks)
    fam = family_by_name(SPEC.family)
    side = fam.fn(p, dict(SPEC.params))
    side[:warm] = 0  # el motor solo decide desde la vela warm (con historia completa)
    side[warm - 1] = 0
    tr = simulate(p, side, SPEC.h, Costs())
    lab = [(int(p.t[i]) * 1000, int(s)) for i, s in zip(tr.entry_i, tr.side, strict=True)]
    live = [(tr_["entry_ms"] // 3_600_000 * 3_600_000, tr_["side"]) for tr_ in eng.state.trades]
    assert not eng.state.halted
    assert len(lab) >= 10
    n = min(len(lab), len(live))
    assert live[:n] == lab[:n] and abs(len(lab) - len(live)) <= 1  # la última puede seguir abierta


def test_event_engine_exits_on_horizon_and_reports_reason(tmp_path: Path) -> None:
    ks = make_klines(900)
    eng, ex = _engine(tmp_path, ks, 400)
    for k in ks[400:700]:
        ex.on_bar(k)
        ex.history.append(k)  # type: ignore[attr-defined]
        eng.on_bar(k)
    reasons = {t["reason"] for t in eng.state.trades}
    assert any("horizonte" in r for r in reasons)
    assert np.all([t["side"] in (1, -1) for t in eng.state.trades])


def test_event_engine_refuses_missing_inputs_short_history_or_other_stop(tmp_path: Path) -> None:
    ks = make_klines(500)
    ex = FakeExchange(balance=1e6)
    st, jr = StateStore(tmp_path / "s.json"), Journal(tmp_path / "j.jsonl")
    with pytest.raises(ValueError, match="funding"):
        EventEngine(
            EngineConfig(history_bars=10_000, stop_k_atr=8.0),
            EventSpec("H018_FUNDING_CROWD", {"z": 2.0}, 24, 8.0),
            ex,
            st,
            jr,
        )
    with pytest.raises(ValueError, match="historia"):
        EventEngine(
            EngineConfig(history_bars=500, stop_k_atr=8.0),
            EventSpec("H030_DAILY_TSMOM", {"L": 56.0, "z0": 0.0}, 168, 8.0),
            ex,
            st,
            jr,
        )
    with pytest.raises(ValueError, match="stop"):
        EventEngine(
            EngineConfig(history_bars=5000, stop_k_atr=3.0),
            EventSpec("H028_VARIANCE_RATIO", {"k": 4.0, "d": 0.2}, 8, 8.0),
            ex,
            st,
            jr,
        )
    del ks

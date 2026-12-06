"""Pruebas del backtest de futuros: aritmética de PnL, comisiones, stops, funding y causalidad."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pytest

from oracle.futures.backtest import Costs, StopRule, block_bootstrap_ci, metrics, run
from oracle.futures.strategies import Bars, all_specs, donchian, range_rev, tsmom

H = 3600


def bars(
    close: Sequence[float],
    hi: Sequence[float] | None = None,
    lo: Sequence[float] | None = None,
    op: Sequence[float] | None = None,
) -> Bars:
    c = np.array(close, float)
    o = np.array(op, float) if op else np.concatenate([[c[0]], c[:-1]])
    h = np.array(hi, float) if hi else np.maximum(o, c)
    low = np.array(lo, float) if lo else np.minimum(o, c)
    return Bars(np.arange(c.size, dtype=np.int64) * H, o, h, low, c)


NOCOST = Costs(taker_fee=0.0, slippage_bps=0.0, stop_slippage_bps=0.0)
NOF = (np.zeros(0, np.int64), np.zeros(0))


def test_long_trade_pnl_and_fees() -> None:
    b = bars([100, 100, 110, 121, 121])
    tgt = np.array([1, 1, 1, 0, 0])  # decidido al cierre de 0 → entra en la apertura de 1
    r = run(b, tgt, *NOF, costs=Costs(taker_fee=0.001, slippage_bps=0.0), stop=None)
    (t,) = r.trades
    assert (t.entry_i, t.exit_i, t.reason) == (1, 4, "signal")
    assert t.entry_px == 100 and t.exit_px == 121  # apertura de la vela 4 = cierre de la 3
    assert t.gross == pytest.approx(0.21)
    assert t.net == pytest.approx(0.21 - 0.002)
    assert r.pnl.sum() == pytest.approx(t.net)  # la valoración diaria suma lo mismo


def test_reversal_and_short_pnl() -> None:
    b = bars([100, 100, 90, 90, 99])
    tgt = np.array([-1, -1, 1, 1, 1])
    r = run(b, tgt, *NOF, costs=NOCOST, stop=None)
    s, lg = r.trades
    assert s.side == -1 and s.entry_px == 100 and s.exit_px == 90 and s.gross == pytest.approx(0.1)
    assert lg.side == 1 and lg.entry_px == 90 and lg.reason == "end"
    assert r.pnl.sum() == pytest.approx(s.net + lg.net)


def test_stop_hit_gap_and_no_reentry_until_signal_changes() -> None:
    # ATR24 no existe con 5 velas: se usa una ventana de 1 vela para la prueba.
    close = [100, 100, 100, 100, 100, 100]
    hi = [101, 101, 101, 101, 101, 101]
    lo = [99, 99, 90, 99, 99, 99]
    b = bars(close, hi, lo, op=close)
    tgt = np.ones(6)
    r = run(b, tgt, *NOF, costs=NOCOST, stop=StopRule(k_atr=1.0, atr_window=1))
    (t,) = r.trades  # stop en la vela 2 y sin reentrada: el objetivo no cambia
    assert t.reason == "stop" and t.exit_i == 2
    assert t.stop_px == pytest.approx(100 * (1 - 0.02))  # d = 1 · (101−99)/100 = 2 %
    assert t.exit_px == pytest.approx(t.stop_px)
    # Hueco: si la vela abre por debajo del stop, se sale a la apertura.
    b2 = bars(close, hi, [99, 99, 80, 99, 99, 99], op=[100, 100, 85, 100, 100, 100])
    (t2,) = run(b2, tgt, *NOF, costs=NOCOST, stop=StopRule(k_atr=1.0, atr_window=1)).trades
    assert t2.exit_px == pytest.approx(85.0)


def test_funding_sign() -> None:
    b = bars([100.0] * 6)
    ft = np.array([2 * H, 4 * H])
    fr = np.array([0.001, -0.002])
    long_ = run(b, np.ones(6), ft, fr, costs=NOCOST, stop=None)
    short = run(b, -np.ones(6), ft, fr, costs=NOCOST, stop=None)
    assert long_.trades[0].funding == pytest.approx(-0.001 + 0.002)
    assert short.trades[0].funding == pytest.approx(0.001 - 0.002)


def test_strategies_are_causal_and_valid() -> None:
    rng = np.random.default_rng(1)
    c = 2000 * np.exp(np.cumsum(rng.normal(0, 0.006, 1500)))
    full = bars(list(c), list(c * 1.004), list(c * 0.996))
    cut = 1100
    pref = Bars(full.t[:cut], full.open[:cut], full.high[:cut], full.low[:cut], full.close[:cut])
    for s in all_specs():
        a, p = s.side(full), s.side(pref)
        assert np.array_equal(a[:cut], p), s.key
        assert set(np.unique(a)) <= {-1.0, 0.0, 1.0}
    assert (
        tsmom(full, 24, 4, 0.0).any() and donchian(full, 48).any() and range_rev(full, 0.1, 4).any()
    )


def test_metrics_and_bootstrap() -> None:
    b = bars([100, 100, 110, 121, 121])
    r = run(b, np.array([1, 1, 1, 0, 0]), *NOF, costs=NOCOST, stop=None)
    m = metrics(r, b.t)
    assert m["trades"] == 1 and m["win_rate"] == 1.0 and m["total_net"] == pytest.approx(0.21)
    lo, hi = block_bootstrap_ci(np.random.default_rng(0).normal(0.001, 0.01, 400))
    assert lo < 0.001 < hi

"""Motor multiactivo (src/oracle/futures/multi.py): PnL lineal exacto, comisiones, funding, stops,
retiradas, banda de no negociación, límite 1×, causalidad, equivalencia de las dos rutas de cálculo,
y estadística (DSR, PBO, Holm, walk-forward)."""

from __future__ import annotations

import numpy as np
import pytest

from oracle.futures.lab import HOUR, Panel
from oracle.futures.multi import (
    DAY,
    MultiPanel,
    PortfolioCosts,
    daily,
    deflated_sharpe,
    from_panels,
    holm,
    pbo_cscv,
    quarterly_folds,
    simulate_portfolio,
    walk_forward,
)

ZERO = PortfolioCosts(fee=0.0, slippage=0.0, stop_slippage=0.0)
T0 = 1_700_000_000 // DAY * DAY


def panel(prices: np.ndarray, spread: float = 0.001) -> MultiPanel:
    """Panel sintético: ``prices`` (T, N) son las aperturas; cierre = apertura siguiente."""
    n_t, n_a = prices.shape
    o = prices.astype(float)
    c = np.vstack([o[1:], o[-1:]])
    hi = np.maximum(o, c) * (1 + spread)
    lo = np.minimum(o, c) * (1 - spread)
    t = T0 + HOUR * np.arange(n_t, dtype=np.int64)
    ones = np.ones((n_t, n_a))
    return MultiPanel(
        [f"S{i}" for i in range(n_a)],
        t,
        o,
        hi,
        lo,
        c,
        ones,
        ones,
        ones / 2,
        np.zeros((n_t, n_a)),
        np.zeros((n_t, n_a)),
    )


def walk(n_t: int, n_a: int, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return 100 * np.exp(np.cumsum(0.01 * rng.standard_normal((n_t, n_a)), axis=0))


def test_linear_pnl_fees_and_turnover_exact() -> None:
    px = walk(50, 2)
    mp = panel(px)
    dec = np.array([5])
    w = np.array([[0.6, -0.4]])
    run = simulate_portfolio(mp, dec, w, ZERO)
    e, x = 6, 49
    expected = 0.6 * (px[x, 0] / px[e, 0] - 1) - 0.4 * (px[x, 1] / px[e, 1] - 1)
    assert run.net.sum() == pytest.approx(expected, rel=1e-12)
    costs = PortfolioCosts(fee=0.0005, slippage=0.0001)
    run2 = simulate_portfolio(mp, dec, w, costs)
    assert run2.turnover[0] == pytest.approx(1.0)
    assert run2.fees.sum() == pytest.approx(-1.0 * 0.0006)


def test_funding_paid_by_longs_at_settlements_after_entry() -> None:
    px = np.full((30, 1), 100.0)
    mp = panel(px)
    mp.fund_at[6, 0] = 0.01  # liquidación en la apertura de la vela de entrada: no se paga
    mp.fund_at[8, 0] = 0.001
    mp.fund_at[16, 0] = -0.002
    run = simulate_portfolio(mp, np.array([5]), np.array([[1.0]]), ZERO)
    assert run.funding.sum() == pytest.approx(-0.001 + 0.002)
    short = simulate_portfolio(mp, np.array([5]), np.array([[-0.5]]), ZERO)
    assert short.funding.sum() == pytest.approx(0.5 * (0.001 - 0.002))


def test_stop_exits_at_stop_price() -> None:
    px = np.full((40, 1), 100.0)
    px[20:, 0] = 80.0  # gap entre velas: la 19 cierra en 100 y la 20 abre en 80
    mp = panel(px, spread=0.0)
    mp.c[19, 0] = mp.l[19, 0] = 100.0
    atr = np.full((40, 1), 0.01)
    run = simulate_portfolio(mp, np.array([5]), np.array([[1.0]]), ZERO, stop_k=5.0, atr=atr)
    assert run.stops == 1
    # gap: la apertura de la vela 20 (80) está por debajo del stop (95) → sale a 80
    assert run.net.sum() == pytest.approx(80 / 100 - 1)
    px2 = np.full((40, 1), 100.0)
    mp2 = panel(px2, spread=0.0)
    mp2.l[15, 0] = 94.0  # mínimo intravela atraviesa el stop sin gap de apertura
    run2 = simulate_portfolio(mp2, np.array([5]), np.array([[1.0]]), ZERO, stop_k=5.0, atr=atr)
    assert run2.net.sum() == pytest.approx(95 / 100 - 1)


def test_delisted_asset_closed_at_last_close() -> None:
    px = walk(40, 2, seed=3)
    mp = panel(px)
    for arr in (mp.o, mp.h, mp.l, mp.c):
        arr[25:, 1] = np.nan
    run = simulate_portfolio(mp, np.array([5]), np.array([[0.0, 1.0]]), PortfolioCosts())
    assert run.delist_closes == 1
    expected_price = mp.c[24, 1] / px[6, 1] - 1
    assert run.price.sum() == pytest.approx(expected_price, rel=1e-12)


def test_band_avoids_micro_rebalancing() -> None:
    px = np.full((60, 1), 100.0)
    px[20:, 0] = 105.0
    mp = panel(px)
    dec = np.array([5, 30])
    run = simulate_portfolio(mp, dec, np.array([[0.5], [0.5]]), PortfolioCosts(), band=0.25)
    assert run.turnover[1] == 0.0
    run2 = simulate_portfolio(mp, dec, np.array([[0.5], [0.5]]), PortfolioCosts(), band=0.0)
    assert run2.turnover[1] > 0


def test_gross_above_one_is_refused() -> None:
    mp = panel(walk(20, 2))
    with pytest.raises(ValueError, match="1×"):
        simulate_portfolio(mp, np.array([3]), np.array([[0.8, -0.4]]))


def test_future_prices_do_not_change_past_pnl() -> None:
    px = walk(80, 3, seed=5)
    dec = np.array([5, 29, 53])
    w = np.array([[0.3, -0.3, 0.2], [-0.2, 0.4, 0.1], [0.5, 0.0, -0.5]])
    a = simulate_portfolio(panel(px), dec, w, PortfolioCosts())
    px2 = px.copy()
    px2[60:] *= 1.5
    b = simulate_portfolio(panel(px2), dec, w, PortfolioCosts())
    np.testing.assert_allclose(a.net[:58], b.net[:58])


def test_vector_and_loop_paths_agree() -> None:
    px = walk(120, 4, seed=7)
    mp = panel(px)
    mp.fund_at[::8] = 0.0001
    dec = np.array([5, 29, 53, 77])
    rng = np.random.default_rng(1)
    w = rng.uniform(-1, 1, (4, 4))
    w /= np.abs(w).sum(axis=1, keepdims=True)
    fast = simulate_portfolio(mp, dec, w, PortfolioCosts())
    atr = np.full(px.shape, 0.01)
    slow = simulate_portfolio(mp, dec, w, PortfolioCosts(), stop_k=1e6, atr=atr)
    np.testing.assert_allclose(fast.net, slow.net, atol=1e-12)


def test_from_panels_aligns_different_ranges() -> None:
    def mk(t0: int, n: int, base: float) -> Panel:
        t = t0 + HOUR * np.arange(n, dtype=np.int64)
        x = np.full(n, base)
        return Panel("X", t, x, x, x, x, x, x, x, np.zeros(n), {2: 0.001})

    mp = from_panels({"A": mk(T0, 10, 1.0), "B": mk(T0 + 5 * HOUR, 10, 2.0)})
    assert mp.T == 15
    assert np.isnan(mp.c[0, 1]) and mp.c[5, 1] == 2.0 and np.isnan(mp.c[12, 0])
    assert mp.fund_at[2, 0] == 0.001 and mp.fund_at[7, 1] == 0.001


def test_daily_aggregation_and_walk_forward() -> None:
    px = walk(24 * 40, 1, seed=11)
    mp = panel(px)
    run = simulate_portfolio(mp, np.array([5]), np.array([[1.0]]), ZERO)
    x, days = daily(run, int(mp.t[0]), int(mp.t[-1]) + HOUR)
    assert x.sum() == pytest.approx(run.net.sum())
    assert days.size == 40
    rng = np.random.default_rng(2)
    d0 = T0 // DAY
    days = d0 + np.arange(400)
    good = rng.normal(0.002, 0.01, 400)
    bad = rng.normal(-0.002, 0.01, 400)
    folds = quarterly_folds("2023-12-01", "2024-12-01")
    wf = walk_forward({"good": (good, days), "bad": (bad, days)}, folds, T0, embargo_days=2)
    assert all(pk["variant"] == "good" for pk in wf["picks"])


def test_dsr_pbo_and_holm() -> None:
    rng = np.random.default_rng(3)
    x = rng.normal(0.001, 0.01, 1000)
    one = deflated_sharpe(x, n_trials=1, var_sr_trials=0.0)
    many = deflated_sharpe(x, n_trials=200, var_sr_trials=0.03**2)
    assert many["sr0"] > one["sr0"] == 0.0
    assert many["dsr"] < one["dsr"]
    noise = rng.normal(0, 0.01, (800, 20))
    assert 0.25 < pbo_cscv(noise)["pbo"] < 0.75
    signal = noise.copy()
    signal[:, 0] += 0.004
    assert pbo_cscv(signal)["pbo"] < 0.05
    adj = holm({"a": 0.01, "b": 0.04, "c": 0.03})
    assert adj == {"a": 0.03, "c": 0.06, "b": 0.06}


def test_gap_closes_position_at_last_close_and_skips_gap_days() -> None:
    px = np.full((24 * 6, 1), 100.0)
    px[24 * 3 :, 0] = 150.0  # salto que ocurre DURANTE el hueco: no debe ganarse
    mp = panel(px, spread=0.0)
    for arr in (mp.o, mp.h, mp.l, mp.c):
        arr[24 * 2 : 24 * 4, 0] = np.nan  # dos días sin datos
    run = simulate_portfolio(mp, np.array([5]), np.array([[1.0]]), ZERO)
    assert run.net.sum() == pytest.approx(0.0)  # cerrada antes del hueco, sin reentrada
    assert run.delist_closes == 1
    _x, days = daily(run, int(mp.t[0]), int(mp.t[-1]) + HOUR)
    assert days.size == 4  # los dos días sin ningún dato no cuentan


def test_tick_slippage_is_at_least_half_tick() -> None:
    px = np.full((30, 1), 0.02)  # precio bajo frente a un tick de 0,0001 → medio tick = 25 pb
    mp = panel(px, spread=0.0)
    costs = PortfolioCosts(fee=0.0, slippage=0.0001)
    run = simulate_portfolio(mp, np.array([5]), np.array([[1.0]]), costs, tick=np.array([1e-4]))
    assert run.fees.sum() == pytest.approx(-0.0025)


def test_tick_slippage_on_forced_closes_uses_each_assets_own_tick() -> None:
    px = np.full((40, 3), 100.0)
    px[:, 2] = 0.02  # activo de precio bajo con tick grueso
    mp = panel(px, spread=0.0)
    for arr in (mp.o, mp.h, mp.l, mp.c):
        arr[25:, 1:] = np.nan  # dos de tres activos dejan de cotizar
    tick = np.array([0.01, 0.01, 1e-4])
    costs = PortfolioCosts(fee=0.0, slippage=0.0001)
    w = np.array([[0.2, 0.3, 0.5]])
    run = simulate_portfolio(mp, np.array([5]), w, costs, tick=tick)
    assert run.delist_closes == 2
    # entrada: 0,2·1 pb + 0,3·1 pb + 0,5·25 pb; cierre forzado: 0,3·1 pb + 0,5·25 pb
    expected = -(0.2 * 1e-4 + 0.3 * 1e-4 + 0.5 * 25e-4) - (0.3 * 1e-4 + 0.5 * 25e-4)
    assert run.fees.sum() == pytest.approx(expected)

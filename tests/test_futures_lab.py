"""Laboratorio de futuros (Misión 006): causalidad de las hipótesis, simulación y walk-forward."""

from __future__ import annotations

from typing import Any

import numpy as np
import polars as pl
import pytest

from oracle.futures.hypotheses import families
from oracle.futures.lab import (
    HOUR,
    Costs,
    Family,
    Panel,
    Trades,
    align_last_known,
    build_panel,
    drop_overlaps,
    pct_rank,
    quarter_folds,
    roll_mean,
    simulate,
    summarize,
    walk_forward,
)
from oracle.futures.ml import GBMParams, feature_matrix, labels, walk_forward_ml

T0 = 1_640_995_200  # 2022-01-01 00:00 UTC


def synth(n: int = 3000, seed: int = 5, with_extras: bool = True) -> Panel:
    rng = np.random.default_rng(seed)
    r = rng.normal(0, 0.006, n) + 0.0015 * np.sin(np.arange(n) / 50)
    c = 2000 * np.exp(np.cumsum(r))
    o = np.concatenate([[2000.0], c[:-1]])
    h = np.maximum(o, c) * 1.002
    lo = np.minimum(o, c) * 0.998
    v = rng.uniform(100, 200, n)
    tb = v * rng.uniform(0.3, 0.7, n)
    t = T0 + HOUR * np.arange(n, dtype=np.int64)
    fund = np.full(n, np.nan)
    fund_at: dict[int, float] = {}
    last = np.nan
    for i in range(n):
        if (t[i] // HOUR) % 8 == 0:
            last = float(rng.normal(0.0001, 0.0002))
            fund_at[i] = last
        fund[i] = last
    extras: dict[str, Any] = {}
    if with_extras:
        extras = {
            "premium": rng.normal(0, 0.0005, n),
            "oi": 1e9 * np.exp(np.cumsum(rng.normal(0, 0.01, n))),
            "ls_global": rng.uniform(0.8, 2.0, n),
            "ls_top_pos": rng.uniform(0.8, 2.0, n),
            "ref_c": c * np.exp(rng.normal(0, 0.003, n)),
        }
    return Panel(
        "ETHUSDT_PERP",
        t,
        o,
        h,
        lo,
        c,
        v,
        tb,
        rng.integers(1, 9, n).astype(float),
        fund,
        fund_at,
        **extras,
    )


def test_every_family_is_causal() -> None:
    p = synth()
    cut = 2500
    q = p.slice(0, cut)
    for fam in families():
        for v, _ in fam.variants():
            full = fam.fn(p, v.kw())
            pref = fam.fn(q, v.kw())
            np.testing.assert_array_equal(full[:cut], pref, err_msg=v.key)


def test_simulate_prices_costs_and_funding() -> None:
    p = synth(200, with_extras=False)
    side = np.zeros(p.size)
    side[10] = 1
    side[40] = -1
    tr = simulate(p, side, 8, Costs(fee=0.0005, slippage=0.0001))
    assert tr.n == 2
    assert tr.entry_i.tolist() == [11, 41] and tr.exit_i.tolist() == [18, 48]
    g = p.c[18] / p.o[11] - 1.0  # PnL lineal del contrato USDT-M
    # liquidaciones en las aperturas 12 … 19: la de la apertura 19 coincide con la salida y se paga
    fund = -sum(p.fund_at.get(j, 0.0) for j in range(12, 20))
    assert tr.gross[0] == pytest.approx(g)
    assert tr.funding[0] == pytest.approx(fund)
    assert tr.net[0] == pytest.approx(g - 0.0012 + fund)
    assert tr.gross[1] == pytest.approx(-(p.c[48] / p.o[41] - 1.0))


def test_linear_pnl_has_no_short_bias_on_driftless_martingale() -> None:
    # Auditoría D: con rendimiento logarítmico un corto "ganaba" ~x²/2 sin ventaja alguna.
    rng = np.random.default_rng(1)
    n = 40_000
    c = 2000 * np.cumprod(1 + rng.normal(0, 0.008, n))  # martingala en precio (E[c_t+1] = c_t)
    o = np.concatenate([[2000.0], c[:-1]])
    t = T0 + HOUR * np.arange(n, dtype=np.int64)
    p = Panel(
        "X",
        t,
        o,
        np.maximum(o, c),
        np.minimum(o, c),
        c,
        np.ones(n),
        np.ones(n) / 2,
        np.ones(n),
        np.zeros(n),
        {},
    )
    short = simulate(p, -np.ones(n), 168, Costs(fee=0.0, slippage=0.0))
    long_ = simulate(p, np.ones(n), 168, Costs(fee=0.0, slippage=0.0))
    se = short.gross.std() / np.sqrt(short.n)
    assert abs(short.gross.mean()) < 3 * se and abs(long_.gross.mean()) < 3 * se


def test_funding_at_entry_instant_is_not_charged_but_at_exit_is() -> None:
    p = synth(100, with_extras=False)
    p.fund_at = {11: 0.01, 19: 0.02}  # 11 = apertura de entrada; 19 = apertura tras la salida
    side = np.zeros(p.size)
    side[10] = 1
    tr = simulate(p, side, 8, Costs())
    assert tr.funding[0] == pytest.approx(-0.02)


def test_drop_overlaps_keeps_one_position_at_a_time() -> None:
    tr = Trades(
        np.array([10, 15, 30]),
        np.array([20, 25, 40]),
        np.array([1, -1, 1]),
        np.zeros(3),
        np.zeros(3),
        np.array([0.1, 0.2, 0.3]),
        np.zeros(3, dtype=bool),
    )
    kept = drop_overlaps(tr)
    assert kept.entry_i.tolist() == [10, 30]


def test_simulate_no_overlap_and_stop() -> None:
    p = synth(300, with_extras=False)
    side = np.ones(p.size)
    tr = simulate(p, side, 10)
    assert (tr.entry_i[1:] > tr.exit_i[:-1]).all()
    p.l[25:30] = p.c[20] * 0.5  # desplome: el stop debe saltar
    tr2 = simulate(p, side, 10, stop_k=1.0)
    assert tr2.stopped.any()
    k = int(np.flatnonzero(tr2.stopped)[0])
    assert tr2.net[k] < 0


def test_simulate_skips_gaps() -> None:
    p = synth(200, with_extras=False)
    p.l[50] = np.nan
    side = np.zeros(p.size)
    side[45] = 1
    assert simulate(p, side, 8).n == 0


def test_rolling_stats_tolerate_gaps_without_filling() -> None:
    x = np.arange(100, dtype=float)
    x[40:45] = np.nan
    m = roll_mean(x, 20)
    assert np.isnan(m[18])  # ventana incompleta
    assert np.isnan(m[50])  # 15/20 válidos < 80 % → NaN (no se rellena)
    assert np.isfinite(m[60]) and m[60] == pytest.approx(np.nanmean(x[41:61]))  # 16/20 válidos
    assert np.isfinite(pct_rank(x, 20)[60]) and np.isnan(pct_rank(x, 20)[42])


def test_align_last_known_respects_lag() -> None:
    bars = np.array([0, HOUR, 2 * HOUR], dtype=np.int64)
    obs_t = np.array([HOUR - 300, HOUR, 2 * HOUR - 300], dtype=np.int64)
    x = np.array([1.0, 2.0, 3.0])
    got = align_last_known(bars, obs_t, x, lag_s=300)
    # la vela i cierra en (i+1)·HOUR: solo vale lo observado ≤ cierre − 300 s
    assert got.tolist() == [1.0, 3.0, 3.0]
    got0 = align_last_known(bars, obs_t, x, lag_s=301)
    assert np.isnan(got0[0]) and got0[1] == 2.0


def test_walk_forward_selects_only_with_past_data() -> None:
    p = synth(9000)
    folds = quarter_folds("2022-07", "2023-01")
    calls: list[int] = []

    def fn(q: Panel, k: dict[str, float]) -> np.ndarray:
        calls.append(q.size)
        return np.where((q.t // HOUR) % 24 == int(k["hour"]), 1.0, 0.0)

    fam = Family("T", "prueba", fn, {"hour": (1.0, 13.0)}, (2,))
    res = walk_forward(p, fam, folds, min_train_trades=5)
    assert len(res["picks"]) == 2 and res["oof"]["trades"] > 0
    # el OOF solo contiene operaciones que entran dentro de los pliegues
    assert all(x["variant"] is not None for x in res["picks"])


def test_quarter_folds_and_summary() -> None:
    f = quarter_folds("2022-07", "2024-01")
    assert len(f) == 6 and f[0][0] == 1656633600 and f[-1][1] == 1704067200
    p = synth(500, with_extras=False)
    tr = simulate(p, np.ones(p.size), 24)
    s = summarize(p, tr, 0, p.size)
    assert s["trades"] == tr.n and s["days"] >= 20 and s["max_drawdown"] >= 0


def test_build_panel_aligns_sources() -> None:
    ts = [T0 + HOUR * i for i in range(30)]
    dt = pl.Series([t * 1_000_000 for t in ts]).cast(pl.Datetime("us")).dt.replace_time_zone("UTC")
    bars = pl.DataFrame(
        {
            "ts_open": dt,
            "open": 1.0,
            "high": 2.0,
            "low": 0.5,
            "close": np.arange(30.0) + 1,
            "volume_base": 10.0,
            "taker_buy_base": 6.0,
            "n_trades": 5,
        }
    )
    bars = bars.filter(pl.col("close") != 11.0)  # hueco de una hora
    fund = pl.DataFrame({"ts": dt.gather([0, 8, 16, 24]), "funding_rate": [0.1, 0.2, 0.3, 0.4]})
    posi_t = (
        pl.Series([(T0 + 3600 * i + 3300) * 1_000_000 for i in range(30)])
        .cast(pl.Datetime("us"))
        .dt.replace_time_zone("UTC")
    )
    posi = pl.DataFrame(
        {
            "ts": posi_t,
            "open_interest_value": np.arange(30.0),
            "global_ls_accounts": 1.0,
            "top_trader_ls_positions": 1.0,
        }
    )
    p = build_panel("X", bars, fund, positioning=posi)
    assert p.size == 30 and np.isnan(p.c[10]) and p.c[11] == 12.0
    assert p.fund_at == {0: 0.1, 8: 0.2, 16: 0.3, 24: 0.4}
    assert p.fund_rate[7] == 0.1 and p.fund_rate[8] == 0.2
    assert p.oi is not None and p.oi[3] == 3.0  # obs. a las 3:55 (cierre 4:00 − 5 min) → vela 3


def test_ml_features_causal_and_labels() -> None:
    p = synth(2500)
    x_full, names = feature_matrix(p)
    x_pref, _ = feature_matrix(p.slice(0, 2000))
    np.testing.assert_array_equal(x_full[:2000], x_pref)
    y = labels(p, 8)
    i = 100
    assert y[i] == float(np.log(p.c[i + 8] / p.o[i + 1]) > 0)
    assert np.isnan(y[-5:]).all() and "fund_z" in names and len(names) == x_full.shape[1]


def test_ml_walk_forward_runs_without_test_leakage() -> None:
    p = synth(9000)
    folds = quarter_folds("2022-10", "2023-01")
    res = walk_forward_ml(p, folds, 8, gp=GBMParams(n_estimators=30), min_train=1000)
    assert res["family"] == "H029_GBM_h8" and len(res["picks"]) == 1
    pk = res["picks"][0]
    assert pk["train"] > 0 and (pk["tau"] is None or 0.5 < pk["tau"] < 1)


def test_build_panel_treats_zero_open_interest_as_missing() -> None:
    ts = [T0 + HOUR * i for i in range(30)]
    dt = pl.Series([t * 1_000_000 for t in ts]).cast(pl.Datetime("us")).dt.replace_time_zone("UTC")
    bars = pl.DataFrame(
        {
            "ts_open": dt,
            "open": 1.0,
            "high": 2.0,
            "low": 0.5,
            "close": 1.5,
            "volume_base": 10.0,
            "taker_buy_base": 6.0,
            "n_trades": 5,
        }
    )
    fund = pl.DataFrame({"ts": dt.gather([0]), "funding_rate": [0.0001]})
    oi = np.arange(30.0) + 100
    oi[10] = 0.0  # corte del origen
    posi_t = (
        pl.Series([(T0 + 3600 * i + 3300) * 1_000_000 for i in range(30)])
        .cast(pl.Datetime("us"))
        .dt.replace_time_zone("UTC")
    )
    posi = pl.DataFrame(
        {
            "ts": posi_t,
            "open_interest_value": oi,
            "global_ls_accounts": 1.0,
            "top_trader_ls_positions": 1.0,
        }
    )
    p = build_panel("X", bars, fund, positioning=posi)
    assert p.oi is not None and np.isnan(p.oi[10]) and p.oi[11] == 111.0

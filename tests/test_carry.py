"""Carry cubierto spot–perpetuo (M008): contabilidad exacta de la cobertura, comisiones por pata,
máquina de estados causal y bruto ≤ 1."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
import polars as pl
import pytest

from oracle.futures.carry import (
    CARRY_FAMILIES,
    hedge_spells,
    hedged_carry,
    hedged_panel,
    spot_panel,
)
from oracle.futures.lab import HOUR, Panel, build_panel
from oracle.futures.multi import PortfolioCosts, decision_grid, simulate_portfolio

T0 = 1_700_000_000 // 86400 * 86400


def mk(name: str, px: np.ndarray, rate: float | None) -> Panel:
    n = px.size
    t = T0 + HOUR * np.arange(n, dtype=np.int64)
    c = px.astype(float)
    o = np.concatenate([[c[0]], c[:-1]])
    v = np.full(n, 1000.0)
    fund_at = {i: rate for i in range(0, n, 8)} if rate is not None else {}
    fr = np.full(n, rate if rate is not None else np.nan)
    return Panel(name, t, o, np.maximum(o, c), np.minimum(o, c), c, v, v / 2, v, fr, fund_at)


def test_perfect_hedge_earns_funding_minus_fees() -> None:
    n = 24 * 60
    px = 100 * np.exp(np.cumsum(0.01 * np.random.default_rng(0).standard_normal(n)))
    mp = hedged_panel({"A": mk("A", px, 0.0003)}, {"A": mk("A", px, None)})
    i_s, i_p, _ = mp.meta["pairs"][0]
    dec = np.array([24 * 31])  # tras ≥ 30 días
    w = np.zeros((1, mp.N))
    w[0, i_s], w[0, i_p] = 0.25, -0.25
    zero = PortfolioCosts(fee=0.0, slippage=0.0, stop_slippage=0.0)
    run = simulate_portfolio(mp, dec, w, zero, band=0.0)
    assert abs(run.price.sum()) < 1e-9  # el precio se compensa
    flat = np.full(n, 100.0)  # con precio constante el funding es exacto
    mpf = hedged_panel({"A": mk("A", flat, 0.0003)}, {"A": mk("A", flat, None)})
    runf = simulate_portfolio(mpf, dec, w, zero, band=0.0)
    n_settle = sum(1 for j in range(dec[0] + 2, n) if (j % 8) == 0)
    assert runf.funding.sum() == pytest.approx(0.25 * 0.0003 * n_settle)
    run2 = simulate_portfolio(
        mp, dec, w, PortfolioCosts(slippage=0.0), band=0.0, fee=mp.meta["fee"]
    )
    assert run2.fees.sum() == pytest.approx(-(0.25 * 0.001 + 0.25 * 0.0005))


def test_state_machine_is_causal_and_unlevered() -> None:
    n = 24 * 120
    rng = np.random.default_rng(1)
    perp, spot = {}, {}
    for k in range(6):
        px = 50 * np.exp(np.cumsum(0.01 * rng.standard_normal(n)))
        rate = 0.0001 * (k + 1)
        perp[f"S{k}"], spot[f"S{k}"] = mk(f"S{k}", px, rate), mk(f"S{k}", px, None)
    mp = hedged_panel(perp, spot)
    dec = decision_grid(mp, 8)
    for fam in CARRY_FAMILIES:
        _key, kw, _r = fam.variants()[0]
        w = fam.fn(mp, dec, kw)
        assert np.all(np.abs(w).sum(axis=1) <= 1 + 1e-9)
    kw = {"H": 72.0, "enter": 0.10, "K": 3.0}
    w = hedged_carry(mp, dec, kw)
    assert (w > 0).sum(axis=1).max() <= 3  # como mucho K coberturas
    cut = n - 24 * 10
    perp2 = dict(perp)
    for key, p in perp.items():
        fa = {i: (r * 10 if i >= cut else r) for i, r in p.fund_at.items()}
        perp2[key] = Panel(p.asset, p.t, p.o, p.h, p.l, p.c, p.v, p.tb, p.n, p.fund_rate, fa)
    w2 = hedged_carry(hedged_panel(perp2, spot), dec, kw)
    before = dec < cut - 1
    np.testing.assert_allclose(w[before], w2[before])


def test_basis_filter_blocks_mismatched_legs() -> None:
    """Un símbolo spot reutilizado por otro token (precio 10× distinto) nunca se cubre."""
    n = 24 * 60
    px = np.full(n, 100.0)
    mp = hedged_panel(
        {"A": mk("A", px, 0.001), "B": mk("B", px, 0.001)},
        {"A": mk("A", px * 1.01, None), "B": mk("B", px * 10, None)},
    )
    dec = decision_grid(mp, 8)
    w = hedged_carry(mp, dec, {"H": 24.0, "enter": 0.10, "K": 3.0})
    names = {p[2]: p for p in mp.meta["pairs"]}
    assert (w[:, names["A"][1]] < 0).any()
    assert not (w[:, names["B"][1]] != 0).any()


def test_hedge_spells_measures_runup_of_short_leg() -> None:
    n = 24 * 60
    px = np.full(n, 100.0)
    px[24 * 45 :] = 190.0  # el perpetuo sube +90 % con la cobertura abierta
    mp = hedged_panel({"A": mk("A", px, 0.001)}, {"A": mk("A", px, None)})
    dec = decision_grid(mp, 8)
    w = hedged_carry(mp, dec, {"H": 24.0, "enter": 0.10, "K": 1.0})
    sp = hedge_spells(mp, dec, w)
    assert sp["spells"] == 1
    assert sp["max_runup"] == pytest.approx(0.9)
    assert sp["over_80pct"] == 1


def test_spot_panel_from_real_bars_schema_aligns_with_perp() -> None:
    """Regresión M008: ``spot_panel`` con un DataFrame real_bars (sin funding) no falla, deja
    las horas ausentes en NaN y se empareja con el perpetuo construido por ``build_panel``."""
    t0 = datetime(2023, 1, 1, tzinfo=UTC)
    hours = [t0 + timedelta(hours=k) for k in range(48) if k != 5]  # falta la hora 5

    def bars(px: float) -> pl.DataFrame:
        n = len(hours)
        return pl.DataFrame(
            {
                "ts_open": pl.Series(hours, dtype=pl.Datetime("us", "UTC")),
                "open": [px] * n,
                "high": [px] * n,
                "low": [px] * n,
                "close": [px] * n,
                "volume_base": [1.0] * n,
                "taker_buy_base": [0.5] * n,
                "n_trades": [10] * n,
            }
        )

    fund = pl.DataFrame(
        {
            "ts": pl.Series(
                [t0 + timedelta(hours=8 * k) for k in range(6)], dtype=pl.Datetime("us", "UTC")
            ),
            "funding_rate": [0.0001] * 6,
        }
    )
    sp = spot_panel("AUSDT", bars(10.0))
    assert sp.size == 48 and np.isnan(sp.c[5]) and sp.c[6] == 10.0
    assert np.isnan(sp.fund_rate).all() and sp.fund_at == {}
    mp = hedged_panel({"AUSDT": build_panel("AUSDT_PERP", bars(10.1), fund)}, {"AUSDT": sp})
    i_s, i_p, _ = mp.meta["pairs"][0]
    assert mp.c[10, i_p] == pytest.approx(10.1) and mp.c[10, i_s] == pytest.approx(10.0)
    assert np.isnan(mp.fund_rate[:, i_s]).all()

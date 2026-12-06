"""Familias de la adenda M007: causalidad (datos futuros no cambian pesos pasados), bruto ≤ 1 y
lógica de la ruptura Donchian."""

from __future__ import annotations

import numpy as np
import pytest

from oracle.futures.lab import HOUR
from oracle.futures.multi import MultiPanel, decision_grid
from oracle.futures.multi_families import FAMILIES
from oracle.futures.multi_families_extra import EXTRA, breakout_state

T0 = 1_700_000_000 // 86400 * 86400


def synth(n_days: int = 260, n_a: int = 8, seed: int = 0) -> MultiPanel:
    rng = np.random.default_rng(seed)
    n_t = n_days * 24
    r = 0.004 * rng.standard_normal((n_t, n_a)) + 0.0002 * np.sin(np.arange(n_t) / 500)[:, None]
    c = 100 * np.exp(np.cumsum(r, axis=0))
    o = np.vstack([c[:1], c[:-1]])
    t = T0 + HOUR * np.arange(n_t, dtype=np.int64)
    fund_at = np.zeros((n_t, n_a))
    mask = ((t % (8 * HOUR)) == 0)[:, None] & np.ones((1, n_a), dtype=bool)
    fund_at[mask] = 0.0001 + 0.0001 * rng.standard_normal(mask.sum())
    fund_rate = np.full((n_t, n_a), 0.0001)
    v = np.full((n_t, n_a), 1000.0)
    return MultiPanel(
        [f"S{i}" for i in range(n_a)],
        t,
        o,
        np.maximum(o, c) * 1.001,
        np.minimum(o, c) * 0.999,
        c,
        v,
        v * c,
        v / 2,
        fund_rate,
        fund_at,
        None,
        {},
        mask,
    )


@pytest.mark.parametrize(
    "fam", EXTRA + [f for f in FAMILIES if f.name == "M7_FUND_TS"], ids=lambda f: f.name
)
def test_extra_families_are_causal_and_unlevered(fam: object) -> None:
    mp = synth()
    for _key, kw, r in fam.variants():  # type: ignore[attr-defined]
        dec = decision_grid(mp, r)
        w = fam.fn(mp, dec, kw)  # type: ignore[attr-defined]
        assert np.all(np.abs(w).sum(axis=1) <= 1 + 1e-9)
        cut = mp.T - 24 * 40
        mp2 = synth()
        mp2.c[cut:] *= 1.3
        mp2.o[cut:] *= 1.3
        mp2.fund_at[cut:] *= 5
        w2 = fam.fn(mp2, dec, kw)  # type: ignore[attr-defined]
        before = dec < cut - 1
        np.testing.assert_allclose(w[before], w2[before], atol=1e-12)
        break  # una variante por familia basta para la causalidad


def test_breakout_enters_above_previous_high_and_exits_below_stop() -> None:
    p = np.array([10, 10, 10, 10, 11, 12, 13, 12.9, 11.0, 10.5, 10.4], dtype=float)
    s = breakout_state(p, 3)
    assert np.isnan(s[:3]).all()
    assert s[4] == 1.0  # 11 > máx(10,10,10)
    assert s[7] == 1.0  # sigue dentro (stop ≈ 12,5)
    assert s[8] == 0.0  # 11 < stop de ayer → sale

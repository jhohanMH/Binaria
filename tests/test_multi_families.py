"""Familias M007: empates en el corte, funding ausente como NaN y normalización por 8 h."""

from __future__ import annotations

import numpy as np

from oracle.futures.multi import MultiPanel
from oracle.futures.multi_families import funding_8h, funding_sum, xs_weights


def test_ties_at_cut_share_the_slots_instead_of_alphabetical_order() -> None:
    score = np.array([[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.5]])
    w = xs_weights(score, q=0.2, direction=1)  # m = 2 por lado
    assert w[0, 9] > 0
    tied = w[0, :9]
    # el segundo cupo largo y los dos cortos se reparten por igual entre los empatados
    assert np.allclose(tied, tied[0])
    assert abs(w.sum()) < 1e-12 or np.abs(w).sum() <= 1 + 1e-12


def _panel(n_t: int, fund_at: np.ndarray, fund_rate: np.ndarray) -> MultiPanel:
    t = np.arange(n_t, dtype=np.int64) * 3600
    ones = np.ones((n_t, 1))
    mask = fund_at != 0
    return MultiPanel(
        ["A"], t, ones, ones, ones, ones, ones, ones, ones / 2, fund_rate, fund_at, None, {}, mask
    )


def test_missing_funding_is_nan_not_zero() -> None:
    n = 200
    fa = np.zeros((n, 1))
    fa[::8] = 0.0001
    fr = np.full((n, 1), 0.0001)
    fr[100:150] = np.nan  # liquidaciones ausentes: dato desconocido
    mp = _panel(n, fa, fr)
    fs = funding_sum(mp, 24)
    assert np.isfinite(fs[90, 0])
    assert np.isnan(fs[140, 0])


def test_funding_8h_normalizes_interval_changes() -> None:
    n = 100
    fa = np.zeros((n, 1))
    fa[0:48:8] = 0.0001  # 8 h a 0,01 %
    fa[48::4] = 0.00005  # 4 h a 0,005 % = el mismo coste por 8 h
    mp = _panel(n, fa, np.full((n, 1), 0.0001))
    f8 = funding_8h(mp)
    assert np.allclose(f8[20:47, 0], 0.0001)
    assert np.allclose(f8[60:95, 0], 0.0001)

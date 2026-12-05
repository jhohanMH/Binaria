from __future__ import annotations

import math

import numpy as np
import pytest

from oracle.decision.expected_value import required_trades
from oracle.labels.contract import outcomes_from_prices
from oracle.stats.power import (
    ar1_design_effect,
    breakeven,
    exact_n,
    exact_power,
    overlap_design_effect,
    required_total_trades,
)


def test_exact_n_confirms_and_refines_normal_approximation() -> None:
    p0 = breakeven(0.80)
    one = exact_n(p0, 0.02, 0.05, 0.80)
    assert one.normal_approx == required_trades(p0, 0.02)  # 3.803 (Fase 0)
    assert abs(one.first_reaching - one.normal_approx) / one.normal_approx < 0.03
    assert one.stable_from >= one.first_reaching
    m100 = exact_n(p0, 0.02, 0.05 / 100, 0.80)
    assert m100.normal_approx == required_trades(p0, 0.02, n_tests=100)  # 10.518
    assert exact_power(m100.stable_from, p0, p0 + 0.02, 0.05 / 100)[0] >= 0.80


def test_exact_power_size_never_exceeds_alpha() -> None:
    p0 = breakeven(0.8)
    pw_null = exact_power(np.arange(100, 3000, 97), p0, p0, 0.05)
    assert (pw_null <= 0.05 + 1e-12).all()


def test_overlap_design_effect() -> None:
    assert overlap_design_effect(60, 60) == 1.0  # sin solapamiento
    d900 = overlap_design_effect(900, 60)
    # 14 retardos solapados con correlaciones (2/π)·asin(1 − k/15)
    expected = 1 + 2 * sum((2 / math.pi) * math.asin(1 - k / 15) for k in range(1, 15))
    assert d900 == pytest.approx(expected)
    assert 9 < d900 < 11
    assert overlap_design_effect(300, 60) < d900


def test_design_effects_and_ties() -> None:
    assert ar1_design_effect(0.0) == 1.0
    assert ar1_design_effect(0.2) == pytest.approx(1.5)
    assert required_total_trades(1000, deff=2.0, p_tie=0.2) == 2500


def test_outcomes_from_prices() -> None:
    out, move = outcomes_from_prices(
        np.array([1.0, 1.0, 1.0, np.nan]), np.array([1.02, 0.98, 1.001, 1.0]), 2
    )
    assert out.tolist() == ["CALL_WIN", "PUT_WIN", "TIE", "NOT_EVALUABLE"]
    assert np.isnan(move[3])

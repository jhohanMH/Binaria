from __future__ import annotations

import math

import numpy as np
import pytest
from scipy import stats

from oracle.decision.expected_value import (
    PayoffSpec,
    UnverifiedContractError,
    breakeven_win_probability,
    expected_value,
    mean_return_interval,
    most_likely_net_result,
    probability_of_net_loss,
    realized_returns,
    required_trades,
    win_rate_interval,
)
from oracle.domain import TieRule

P80 = PayoffSpec(payout_net=0.80, tie_rule=TieRule.REFUND)


def test_directive_example() -> None:
    # Ejemplo del encargo §10.1: p=0.60, pago 80 % => EV = 0.08
    assert expected_value(0.60, P80) == pytest.approx(0.08)


def test_breakeven_and_win_rate_is_not_profitability() -> None:
    p0 = breakeven_win_probability(P80)
    assert p0 == pytest.approx(1 / 1.8)
    assert expected_value(p0, P80) == pytest.approx(0.0, abs=1e-12)
    assert expected_value(0.55, P80) < 0  # 55 % de aciertos pierde dinero con pago 80 %


def test_ties_refund_vs_loss() -> None:
    refund = expected_value(0.55, P80, p_tie=0.05)
    loss = expected_value(0.55, PayoffSpec(0.80, TieRule.LOSS), p_tie=0.05)
    assert refund == pytest.approx(0.55 * 0.8 - 0.40)
    assert loss == pytest.approx(0.55 * 0.8 - 0.45)
    p0 = breakeven_win_probability(P80, p_tie=0.05)
    assert expected_value(p0, P80, p_tie=0.05) == pytest.approx(0.0, abs=1e-12)


def test_costs_reduce_ev() -> None:
    c = PayoffSpec(0.80, TieRule.REFUND, cost_per_trade=0.01)
    assert expected_value(0.6, c) == pytest.approx(0.07)
    assert breakeven_win_probability(c) > breakeven_win_probability(P80)


def test_unverified_tie_rule_blocks_ev() -> None:
    with pytest.raises(UnverifiedContractError):
        PayoffSpec(0.80, TieRule.UNVERIFIED)
    with pytest.raises(UnverifiedContractError):
        realized_returns(["CALL"], ["CALL_WIN"], 0.8, TieRule.UNVERIFIED)


def test_invalid_probabilities() -> None:
    with pytest.raises(ValueError):
        expected_value(0.7, P80, p_tie=0.4)
    with pytest.raises(ValueError):
        expected_value(-0.1, P80)


def test_realized_returns_mapping_with_variable_payout() -> None:
    r = realized_returns(
        ["CALL", "PUT", "CALL", "PUT"],
        ["CALL_WIN", "CALL_WIN", "TIE", "PUT_WIN"],
        [0.80, 0.85, 0.80, 0.70],
        TieRule.REFUND,
    )
    assert r.tolist() == [0.80, -1.0, 0.0, 0.70]
    with pytest.raises(ValueError, match="ABSTAIN"):
        realized_returns(["ABSTAIN"], ["CALL_WIN"], 0.8, TieRule.REFUND)
    with pytest.raises(ValueError, match="NOT_EVALUABLE"):
        realized_returns(["CALL"], ["NOT_EVALUABLE"], 0.8, TieRule.REFUND)


def test_asic_rep626_example_is_reproduced() -> None:
    """ASIC REP 626 (ago-2019), Example 1: 150 apuestas con pago bruto de $180 y probabilidad 0.5:
    "Tom has a 92% chance of losing money" y "most likely return ... is a loss of $1,500".
    El importe apostado ($100) no figura en el texto: se deduce de la pérdida más probable
    (75·180 − 150·s = −1500 ⇒ s = 100), es decir, pago neto 0.80.
    """
    assert probability_of_net_loss(150, 0.5, 0.80) == pytest.approx(0.92, abs=0.005)
    assert most_likely_net_result(150, 0.5, 0.80, stake=100.0) == pytest.approx(-1500.0)


def test_probability_of_loss_exact_threshold() -> None:
    # r=0.5 => equilibrio exacto con 100 victorias de 150: 100 victorias NO es pérdida.
    expected = stats.binom.cdf(99, 150, 0.6)
    assert probability_of_net_loss(150, 0.6, 0.5) == pytest.approx(expected)


def test_required_trades_has_claimed_power() -> None:
    """La n devuelta debe alcanzar ~80 % de potencia en una prueba binomial EXACTA."""
    p0 = breakeven_win_probability(P80)
    for n_tests in (1, 100):
        n = required_trades(p0, 0.02, alpha=0.05, power=0.80, n_tests=n_tests)
        alpha = 0.05 / n_tests
        k = int(stats.binom.isf(alpha, n, p0)) + 1  # rechazo si victorias >= k
        assert stats.binom.sf(k - 1, n, p0) <= alpha * 1.05
        power = stats.binom.sf(k - 1, n, p0 + 0.02)
        assert 0.77 <= power <= 0.84, (n_tests, n, power)
    assert required_trades(p0, 0.02, n_tests=100) > required_trades(p0, 0.02)
    assert required_trades(p0, 0.05) < required_trades(p0, 0.02)


def test_intervals() -> None:
    w = win_rate_interval(60, 100)
    cp = win_rate_interval(60, 100, method="clopper-pearson")
    assert w.low < 0.6 < w.high and cp.low < 0.6 < cp.high
    assert (cp.high - cp.low) >= (w.high - w.low)
    rng = np.random.default_rng(20261205)
    true_ev = expected_value(0.56, P80)
    covered = 0
    for _ in range(1000):
        wins = rng.random(300) < 0.56
        r = np.where(wins, 0.8, -1.0)
        iv = mean_return_interval(r)
        covered += iv.low <= true_ev <= iv.high
    assert 0.93 <= covered / 1000 <= 0.97


def test_most_likely_never_exceeds_n() -> None:
    assert most_likely_net_result(10, 1.0, 0.8) == pytest.approx(8.0)
    assert math.isfinite(most_likely_net_result(10, 0.0, 0.8))

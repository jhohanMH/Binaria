from __future__ import annotations

from datetime import timedelta

import polars as pl
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from oracle.domain import LabelResolution, Market, Outcome, PriceSelectionRule
from oracle.labels.contract import (
    ContractSpec,
    decision_grid,
    label_contracts,
    outcome_counts,
    price_series,
)
from oracle.schemas import OTC_QUOTES, REAL_BARS, REAL_TRADES
from tests.conftest import make_bars, make_otc_quotes, make_trades, utc

T0 = utc(2024, 1, 2)


def spec(**kw: object) -> ContractSpec:
    base: dict[str, object] = dict(
        market=Market.REAL,
        horizon_seconds=60,
        entry_latency_seconds=1.0,
        max_staleness_seconds=5.0,
        price_decimals=2,
    )
    base.update(kw)
    return ContractSpec(**base)  # type: ignore[arg-type]


def decisions(*seconds: float) -> pl.DataFrame:
    return pl.DataFrame({"decision_ts": [T0 + timedelta(seconds=s) for s in seconds]}).with_columns(
        pl.col("decision_ts").cast(pl.Datetime("us", "UTC"))
    )


def label(times: list[float], prices: list[float], *dec: float, **kw: object) -> pl.DataFrame:
    s = price_series(make_trades(times, prices), REAL_TRADES)
    return label_contracts(s, decisions(*dec), spec(**kw))


def test_call_put_tie_cases() -> None:
    # entrada objetivo t=1s; vencimiento objetivo t=61s
    up = label([0.5, 1.0, 30, 60.9, 61.0, 62], [100.0, 100.0, 101, 100.5, 100.7, 90], 0)
    assert up["outcome"][0] == Outcome.CALL_WIN and up["entry_price"][0] == 100.0
    assert up["settle_price"][0] == 100.7  # observación en t=61 exacto, no la posterior
    down = label([1.0, 61.0], [100.0, 99.99], 0)
    assert down["outcome"][0] == Outcome.PUT_WIN and down["move_ticks"][0] == -1
    tie = label([1.0, 61.0], [100.001, 100.004], 0)  # iguales tras redondear a 2 decimales
    assert tie["outcome"][0] == Outcome.TIE and tie["move_ticks"][0] == 0
    finer = label([1.0, 61.0], [100.001, 100.004], 0, price_decimals=3)
    assert finer["outcome"][0] == Outcome.CALL_WIN


def test_last_observation_wins_on_identical_timestamps() -> None:
    lab = label([1.0, 1.0, 61.0], [100.0, 105.0, 104.0], 0)
    assert lab["entry_price"][0] == 105.0 and lab["outcome"][0] == Outcome.PUT_WIN


def test_first_at_or_after_rule() -> None:
    lab = label(
        [0.0, 2.0, 60.0, 63.0],
        [100.0, 101.0, 50.0, 102.0],
        0,
        entry_rule=PriceSelectionRule.FIRST_AT_OR_AFTER,
        settlement_rule=PriceSelectionRule.FIRST_AT_OR_AFTER,
    )
    assert lab["entry_price"][0] == 101.0 and lab["settle_price"][0] == 102.0
    assert lab["outcome"][0] == Outcome.CALL_WIN
    assert lab["label_end"][0] == T0 + timedelta(seconds=63)  # se conoce al llegar la observación


def test_stale_or_missing_observations_not_evaluable() -> None:
    stale_settle = label([1.0, 50.0], [100.0, 101.0], 0)  # última obs 11 s antes del vencimiento
    assert stale_settle["outcome"][0] == Outcome.NOT_EVALUABLE
    assert stale_settle["move_ticks"][0] is None
    no_entry = label([10.0, 61.0], [100.0, 101.0], 0)  # nada antes de t=1
    assert no_entry["outcome"][0] == Outcome.NOT_EVALUABLE


def test_label_interval_for_purging() -> None:
    lab = label([1.0, 61.0], [100.0, 101.0], 0)
    assert lab["label_start"][0] == T0
    assert lab["label_end"][0] == T0 + timedelta(seconds=61)
    assert lab["resolution"][0] == LabelResolution.EXACT_TICK


def test_bar_labels_are_marked_approximate() -> None:
    s = price_series(make_bars(10), REAL_BARS)
    assert s.resolution is LabelResolution.APPROXIMATE_BAR
    lab = label_contracts(s, decisions(0, 60), spec())
    assert set(lab["resolution"]) == {LabelResolution.APPROXIMATE_BAR.value}


def test_domain_mismatch_rejected() -> None:
    s = price_series(make_otc_quotes(), OTC_QUOTES)
    with pytest.raises(ValueError, match="dominio"):
        label_contracts(s, decisions(0), spec(market=Market.REAL))


def test_spec_validation() -> None:
    with pytest.raises(ValueError):
        spec(max_staleness_seconds=60)
    with pytest.raises(ValueError):
        spec(horizon_seconds=0)


def test_decision_grid_requires_tz() -> None:
    with pytest.raises(ValueError):
        decision_grid(T0.replace(tzinfo=None), T0.replace(tzinfo=None) + timedelta(minutes=5), 60)
    g = decision_grid(T0, T0 + timedelta(minutes=5), 60)
    assert g.height == 5


def test_outcome_counts_cover_all_classes() -> None:
    lab = label([1.0, 61.0], [100.0, 101.0], 0)
    counts = outcome_counts(lab)
    assert set(counts) == {o.value for o in Outcome} and counts["CALL_WIN"] == 1


@settings(max_examples=60, deadline=None)
@given(
    steps=st.lists(st.floats(min_value=0.05, max_value=3.0), min_size=30, max_size=120),
    prices=st.lists(st.floats(min_value=50, max_value=150), min_size=120, max_size=120),
    shift=st.floats(min_value=-20, max_value=20).filter(lambda x: abs(x) > 1e-3),
    dec=st.integers(min_value=0, max_value=30),
)
def test_no_lookahead(steps: list[float], prices: list[float], shift: float, dec: int) -> None:
    """Alterar precios posteriores a un instante no cambia nada calculado con datos previos."""
    times: list[float] = []
    t = 0.0
    for s in steps:
        t += s
        times.append(t)
    px = prices[: len(times)]
    base = label(times, px, float(dec), horizon_seconds=60, max_staleness_seconds=30.0)
    entry_target = dec + 1.0
    expiry_target = entry_target + 60
    after_entry = [p + shift if tm > entry_target else p for tm, p in zip(times, px, strict=True)]
    pert = label(times, after_entry, float(dec), horizon_seconds=60, max_staleness_seconds=30.0)
    assert base["entry_price"].to_list() == pert["entry_price"].to_list()
    after_expiry = [p + shift if tm > expiry_target else p for tm, p in zip(times, px, strict=True)]
    pert2 = label(times, after_expiry, float(dec), horizon_seconds=60, max_staleness_seconds=30.0)
    assert base["outcome"].to_list() == pert2["outcome"].to_list()
    assert base["settle_price"].to_list() == pert2["settle_price"].to_list()

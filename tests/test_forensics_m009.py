"""M009: esquema forense, prohibición de variables retrospectivas y filtros frente al azar."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
import polars as pl
import pytest

from oracle.forensics.trades import assert_pre_entry, concentration, evaluate_filter, validate


def test_validate_rejects_entry_before_signal() -> None:
    t = datetime(2026, 1, 1, tzinfo=UTC)
    df = pl.DataFrame(
        {
            "experiment": ["E"],
            "strategy_version": ["v"],
            "instrument": ["ETH"],
            "side": [1],
            "signal_ts": [t],
            "entry_ts": [t - timedelta(hours=1)],
            "exit_ts": [t],
            "ret_gross": [0.01],
            "ret_net": [0.009],
            "provenance": ["OBSERVED"],
        }
    ).with_columns(pl.col("side").cast(pl.Int8))
    with pytest.raises(ValueError):
        validate(df)


def test_post_hoc_features_are_forbidden() -> None:
    with pytest.raises(ValueError):
        assert_pre_entry(["atr_rel", "mfe"])
    assert_pre_entry(["atr_rel", "btc_trend"])


def test_filter_that_removes_only_losers_beats_random() -> None:
    rng = np.random.default_rng(3)
    r = rng.normal(0.0, 0.02, 400)
    keep = ~(r < -0.03)  # oráculo: quita las peores (solo para la prueba)
    rep = evaluate_filter(r, keep, reps=500)
    assert rep.losers_avoided == rep.removed and rep.winners_sacrificed == 0
    assert rep.random_pct_net > 0.99 and rep.dd_after < rep.dd_before
    c = concentration(np.r_[np.full(10, 1.0), np.full(90, -0.01)], top=10)
    assert c["top"] == pytest.approx(10.0) and c["rest"] == pytest.approx(-0.9)

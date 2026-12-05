from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import numpy as np
import polars as pl
import pytest

from oracle.domain import QualityStatus
from oracle.quality.validators import QualityParams, assess
from oracle.schemas import OTC_CONTRACTS, REAL_BARS, REAL_QUOTES, REAL_TRADES
from tests.conftest import make_bars, make_trades, utc


def test_clean_bars_pass() -> None:
    rep = assess(make_bars(50), REAL_BARS)
    assert rep.status is QualityStatus.PASS, rep.to_dict()


def test_duplicates_fail() -> None:
    df = make_bars(10)
    rep = assess(pl.concat([df, df.slice(3, 1)]).sort("ts_open"), REAL_BARS)
    assert rep.check("unique_key").status is QualityStatus.FAIL
    assert rep.status is QualityStatus.FAIL


def test_unsorted_fails() -> None:
    df = make_bars(10)
    shuffled = pl.concat([df.slice(5), df.slice(0, 5)])
    assert assess(shuffled, REAL_BARS).check("time_sorted").status is QualityStatus.FAIL


def test_gaps_are_counted_not_filled() -> None:
    df = make_bars(20)
    gappy = df.filter(~pl.int_range(pl.len()).is_in([5, 6, 7]))
    rep = assess(gappy, REAL_BARS)
    c = rep.check("bar_gaps")
    assert c.status is QualityStatus.WARN and c.count == 3
    assert rep.n_rows == 17  # nada se rellena


def test_ohlc_inconsistency_fails() -> None:
    df = make_bars(5).with_columns(
        pl.when(pl.int_range(pl.len()) == 2)
        .then(pl.col("low") - 100)
        .otherwise(pl.col("high"))
        .alias("high")
    )
    assert assess(df, REAL_BARS).check("ohlc_consistent").status is QualityStatus.FAIL


def test_misaligned_bar_fails() -> None:
    df = make_bars(5, start=utc(2024, 1, 2, 0, 0, 30))
    assert assess(df, REAL_BARS).check("bar_alignment").status is QualityStatus.FAIL


def test_future_timestamp_fails() -> None:
    future = datetime.now(UTC).replace(second=0, microsecond=0) + timedelta(days=2)
    assert (
        assess(make_bars(3, start=future), REAL_BARS).check("no_future_ts").status
        is QualityStatus.FAIL
    )


def test_jump_flagged_but_kept() -> None:
    times = [float(i) for i in range(200)]
    prices = [100.0 + 0.01 * ((i * 7) % 5 - 2) for i in range(200)]
    prices[120] = 130.0  # salto aislado
    df = make_trades(times, prices)
    rep = assess(df, REAL_TRADES)
    c = rep.check("outlier_prints")
    assert c.status is QualityStatus.WARN and c.count == 1
    assert rep.n_rows == 200


def test_tick_data_bounce_and_crash_not_flagged() -> None:
    """Regresión DEF-001: rebote bid-ask de 1 tick y desplome sostenido no son atípicos."""
    n = 3000
    bounce = [44000.00 + (0.01 if i % 3 == 0 else 0.0) for i in range(n)]
    assert (
        assess(make_trades([i * 0.05 for i in range(n)], bounce), REAL_TRADES)
        .check("outlier_prints")
        .status
        is QualityStatus.PASS
    )
    crash = [44000.0 - 0.5 * i + (0.01 if i % 2 else 0.0) for i in range(n)]  # -3.4 % sostenido
    assert (
        assess(make_trades([i * 0.05 for i in range(n)], crash), REAL_TRADES)
        .check("outlier_prints")
        .status
        is QualityStatus.PASS
    )


def test_trade_id_sequence() -> None:
    df = make_trades([0, 1, 2, 3], [1.0, 1.0, 1.0, 1.0])
    gap = df.with_columns(pl.Series("trade_id", [1, 2, 5, 6]))
    assert assess(gap, REAL_TRADES).check("trade_id_sequence").status is QualityStatus.WARN
    back = df.with_columns(pl.Series("trade_id", [1, 3, 2, 4]))
    assert assess(back, REAL_TRADES).check("trade_id_sequence").status is QualityStatus.FAIL


def test_staleness_warn() -> None:
    df = make_trades([0, 1, 500], [1.0, 1.0, 1.0])
    rep = assess(df, REAL_TRADES, QualityParams(stale_seconds=60))
    assert rep.check("staleness").status is QualityStatus.WARN


def test_mixed_assets_fail() -> None:
    a = make_bars(3, asset="BTCUSDT")
    b = make_bars(3, asset="ETHUSDT")
    rep = assess(pl.concat([a, b]).sort("ts_open"), REAL_BARS)
    assert rep.check("single_provenance").status is QualityStatus.FAIL


def _quotes(bids: list[float], asks: list[float]) -> pl.DataFrame:
    n = len(bids)
    return (
        pl.DataFrame(
            {
                "ts": [utc(2024, 1, 2) + timedelta(seconds=i) for i in range(n)],
                "seq": list(range(n)),
                "bid": bids,
                "ask": asks,
                "bid_size": [None] * n,
                "ask_size": [None] * n,
            },
            schema_overrides={"bid_size": pl.Float64, "ask_size": pl.Float64},
        )
        .with_columns(
            pl.col("ts").cast(pl.Datetime("us", "UTC")),
            pl.lit("REAL").alias("market"),
            pl.lit("test_fixture").alias("source"),
            pl.lit("TEST").alias("venue"),
            pl.lit("EURUSD").alias("asset"),
            pl.lit("MID").alias("price_type"),
            pl.lit("TICK_COUNT").alias("volume_type"),
        )
        .select(list(REAL_QUOTES.columns))
    )


def test_crossed_quotes() -> None:
    ok = _quotes([1.1000, 1.1001], [1.1002, 1.1003])
    assert assess(ok, REAL_QUOTES).check("bid_le_ask").status is QualityStatus.PASS
    crossed = _quotes([1.1000, 1.1005], [1.1002, 1.1003])
    assert assess(crossed, REAL_QUOTES).check("bid_le_ask").status is QualityStatus.FAIL


def _contracts(
    result: str, direction: str = "CALL", open_p: float = 1.1, settle_p: float = 1.2
) -> pl.DataFrame:
    t = utc(2024, 1, 2)
    return pl.DataFrame(
        {
            "contract_id": ["c1"],
            "decision_ts": [t],
            "open_ts": [t + timedelta(seconds=1)],
            "expiry_ts": [t + timedelta(seconds=61)],
            "direction": [direction],
            "open_price_contract": [open_p],
            "settlement_price_contract": [settle_p],
            "payout_offered": [0.8],
            "stake": [1.0],
            "tie_rule": ["UNVERIFIED"],
            "result_credited": [result],
            "net_pnl_credited": [0.8],
            "market": ["OTC"],
            "platform": ["TEST_PLATFORM"],
            "asset": ["EURUSD_OTC"],
            "capture_method": ["test_fixture"],
        }
    ).with_columns(pl.col(["decision_ts", "open_ts", "expiry_ts"]).cast(pl.Datetime("us", "UTC")))


def test_otc_contract_credit_consistency() -> None:
    assert (
        assess(_contracts("WIN"), OTC_CONTRACTS).check("credited_vs_prices").status
        is QualityStatus.PASS
    )
    bad = assess(_contracts("LOSS"), OTC_CONTRACTS)
    assert bad.check("credited_vs_prices").status is QualityStatus.FAIL
    tie = _contracts("REFUND", open_p=1.1, settle_p=1.1)
    assert assess(tie, OTC_CONTRACTS).check("credited_vs_prices").status is QualityStatus.PASS


def test_report_is_serializable() -> None:
    json.dumps(assess(make_bars(5), REAL_BARS).to_dict())


# ------------------------------------------------- AUD-0003: comportamiento del filtro de atípicos
def _noisy_trades(n: int = 4000, seed: int = 7) -> tuple[list[float], list[float]]:
    rng = np.random.default_rng(seed)
    steps = rng.choice([-0.01, 0.0, 0.0, 0.01], size=n)  # paseo aleatorio en ticks de 0,01
    prices = [float(x) for x in (44000 + np.cumsum(steps)).round(2)]
    return [i * 0.05 for i in range(n)], prices


@pytest.mark.parametrize(
    "factor,should_flag", [(1.0001, False), (1.001, True), (1.01, True), (10.0, True), (0.1, True)]
)
def test_injected_isolated_errors(factor: float, should_flag: bool) -> None:
    """1 pb (≈4,4 USD) es indistinguible del ruido; 10 pb o más se detectan."""
    times, prices = _noisy_trades()
    base = assess(make_trades(times, prices), REAL_TRADES).check("outlier_prints").count
    prices[2000] = round(prices[2000] * factor, 2)
    c = assess(make_trades(times, prices), REAL_TRADES).check("outlier_prints")
    assert (c.count > base) is should_flag


def test_level_shift_is_not_flagged() -> None:
    """Un cambio de régimen persistente (salto de +2 % que se mantiene) no es un atípico."""
    times, prices = _noisy_trades()
    shifted = [p * 1.02 if i >= 2000 else p for i, p in enumerate(prices)]
    assert assess(make_trades(times, shifted), REAL_TRADES).check("outlier_prints").count == 0


def test_short_legitimate_excursion_is_flagged_not_removed() -> None:
    """Limitación documentada: una excursión real más corta que media ventana (<26 obs) se marca.

    Solo es WARN; ninguna fila se elimina.
    """
    times, prices = _noisy_trades()
    sweep = [p * 0.995 if 2000 <= i < 2010 else p for i, p in enumerate(prices)]
    rep = assess(make_trades(times, sweep), REAL_TRADES)
    assert rep.check("outlier_prints").count == 10 and rep.n_rows == len(prices)
    longer = [p * 0.995 if 2000 <= i < 2040 else p for i, p in enumerate(prices)]
    assert assess(make_trades(times, longer), REAL_TRADES).check("outlier_prints").count == 0


def test_disordered_and_duplicated_trades_fail_before_any_use() -> None:
    times, prices = _noisy_trades(200)
    df = make_trades(times, prices)
    shuffled = pl.concat([df.slice(100), df.slice(0, 100)])
    rep = assess(shuffled, REAL_TRADES)
    assert rep.check("time_sorted").status is QualityStatus.FAIL
    dup = pl.concat([df, df.slice(50, 3)]).sort("ts", maintain_order=True)
    rep2 = assess(dup, REAL_TRADES)
    assert rep2.check("unique_key").status is QualityStatus.FAIL
    assert rep2.status is QualityStatus.FAIL  # un dataset FAIL no se registra


def test_sub_minute_bars_use_local_median_not_return_scale() -> None:
    """DEF-010: velas de 1 s con precios casi constantes no deben marcarse en masa."""
    n = 3000
    df = (
        make_bars(n)
        .with_columns(
            pl.Series("open", [44000.0 + (0.01 if i % 7 == 0 else 0.0) for i in range(n)]),
        )
        .with_columns(
            pl.col("open").alias("close"),
            pl.col("open").alias("high"),
            pl.col("open").alias("low"),
            pl.Series("ts_open", [utc(2024, 1, 2) + timedelta(seconds=i) for i in range(n)]).cast(
                pl.Datetime("us", "UTC")
            ),
            pl.lit(1, dtype=pl.Int32).alias("interval_seconds"),
        )
        .with_columns(
            (pl.col("ts_open") + pl.duration(seconds=1) - pl.duration(microseconds=1)).alias(
                "ts_close"
            )
        )
    )
    rep = assess(df, REAL_BARS)
    assert "outlier_prints" in {c.name for c in rep.checks}
    assert rep.check("outlier_prints").status is QualityStatus.PASS

"""Utilidades de prueba.

Los datos generados aquí son FIXTURES SINTÉTICOS para comprobar código; nunca se almacenan
como datos de mercado ni se usan para conclusiones empíricas.
"""

from __future__ import annotations

import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

import polars as pl
import pytest

from oracle.domain import Market
from oracle.schemas import OTC_QUOTES, REAL_BARS, REAL_TRADES

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Copia aislada del proyecto (config + semilla de hipótesis) en un directorio temporal."""
    shutil.copytree(PROJECT_ROOT / "config", tmp_path / "config")
    (tmp_path / "knowledge" / "hypotheses").mkdir(parents=True)
    shutil.copy(
        PROJECT_ROOT / "knowledge" / "hypotheses" / "initial_hypotheses.yaml",
        tmp_path / "knowledge" / "hypotheses" / "initial_hypotheses.yaml",
    )
    return tmp_path


def utc(  # noqa: PLR0917 (misma firma posicional que datetime)
    year: int, month: int, day: int, hour: int = 0, minute: int = 0, second: int = 0
) -> datetime:
    return datetime(year, month, day, hour, minute, second, tzinfo=UTC)


def make_bars(
    n: int = 10, start: datetime | None = None, asset: str = "BTCUSDT", price0: float = 100.0
) -> pl.DataFrame:
    start = start or utc(2024, 1, 2)
    ts = [start + timedelta(minutes=i) for i in range(n)]
    opens = [price0 + i for i in range(n)]
    closes = [o + 0.5 for o in opens]
    df = (
        pl.DataFrame(
            {
                "ts_open": ts,
                "open": opens,
                "high": [c + 0.25 for c in closes],
                "low": [o - 0.25 for o in opens],
                "close": closes,
                "volume_base": [1.0] * n,
                "volume_quote": [100.0] * n,
                "n_trades": [10] * n,
                "taker_buy_base": [0.5] * n,
                "taker_buy_quote": [50.0] * n,
            }
        )
        .with_columns(
            pl.col("ts_open").cast(pl.Datetime("us", "UTC")),
        )
        .with_columns(
            (pl.col("ts_open") + pl.duration(seconds=60) - pl.duration(microseconds=1)).alias(
                "ts_close"
            ),
            pl.lit(60, dtype=pl.Int32).alias("interval_seconds"),
            pl.lit("REAL").alias("market"),
            pl.lit("test_fixture").alias("source"),
            pl.lit("TEST").alias("venue"),
            pl.lit(asset).alias("asset"),
            pl.lit("LAST_TRADE").alias("price_type"),
            pl.lit("EXCHANGE_TRADED_BASE").alias("volume_type"),
        )
    )
    return df.select(list(REAL_BARS.columns))


def make_trades(
    times_s: list[float], prices: list[float], start: datetime | None = None, asset: str = "BTCUSDT"
) -> pl.DataFrame:
    start = start or utc(2024, 1, 2)
    n = len(times_s)
    df = pl.DataFrame(
        {
            "ts": [start + timedelta(seconds=t) for t in times_s],
            "trade_id": list(range(1, n + 1)),
            "price": prices,
            "qty": [1.0] * n,
            "first_trade_id": list(range(1, n + 1)),
            "last_trade_id": list(range(1, n + 1)),
            "is_buyer_maker": [False] * n,
        }
    ).with_columns(
        pl.col("ts").cast(pl.Datetime("us", "UTC")),
        pl.lit("REAL").alias("market"),
        pl.lit("test_fixture").alias("source"),
        pl.lit("TEST").alias("venue"),
        pl.lit(asset).alias("asset"),
        pl.lit("LAST_TRADE").alias("price_type"),
        pl.lit("EXCHANGE_TRADED_BASE").alias("volume_type"),
    )
    return df.select(list(REAL_TRADES.columns))


def make_otc_quotes(n: int = 5) -> pl.DataFrame:
    start = utc(2024, 1, 2)
    df = pl.DataFrame(
        {
            "ts": [start + timedelta(seconds=i) for i in range(n)],
            "quote": [1.1 + i * 1e-5 for i in range(n)],
        }
    ).with_columns(
        pl.col("ts").cast(pl.Datetime("us", "UTC")),
        pl.lit(Market.OTC.value).alias("market"),
        pl.lit("TEST_PLATFORM").alias("platform"),
        pl.lit("EURUSD_OTC").alias("asset"),
        pl.lit("test_fixture").alias("capture_method"),
    )
    return df.select(list(OTC_QUOTES.columns))

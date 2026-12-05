from __future__ import annotations

import polars as pl
import pytest

from oracle.schemas import OTC_QUOTES, REAL_BARS, SchemaError, validate_frame
from tests.conftest import make_bars, make_otc_quotes


def test_valid_frames_pass() -> None:
    validate_frame(make_bars(), REAL_BARS)
    validate_frame(make_otc_quotes(), OTC_QUOTES)


def test_missing_and_extra_columns() -> None:
    with pytest.raises(SchemaError, match="faltan"):
        validate_frame(make_bars().drop("close"), REAL_BARS)
    with pytest.raises(SchemaError, match="sobran"):
        validate_frame(make_bars().with_columns(pl.lit(1).alias("x")), REAL_BARS)


def test_wrong_dtype() -> None:
    with pytest.raises(SchemaError, match="tipos"):
        validate_frame(make_bars().with_columns(pl.col("n_trades").cast(pl.Float64)), REAL_BARS)


def test_naive_or_non_utc_timestamps_rejected() -> None:
    naive = make_bars().with_columns(pl.col("ts_open").dt.replace_time_zone(None))
    with pytest.raises(SchemaError):
        validate_frame(naive, REAL_BARS)
    other = make_bars().with_columns(pl.col("ts_open").dt.convert_time_zone("America/Santiago"))
    with pytest.raises(SchemaError):
        validate_frame(other, REAL_BARS)


def test_domain_mixing_rejected() -> None:
    mixed = make_bars().with_columns(
        pl.when(pl.int_range(pl.len()) == 0)
        .then(pl.lit("OTC"))
        .otherwise(pl.col("market"))
        .alias("market")
    )
    with pytest.raises(SchemaError, match="exclusivamente REAL"):
        validate_frame(mixed, REAL_BARS)
    # Cotizaciones OTC etiquetadas como REAL tampoco pasan su propio esquema.
    with pytest.raises(SchemaError):
        validate_frame(make_otc_quotes().with_columns(pl.lit("REAL").alias("market")), OTC_QUOTES)


def test_null_provenance_rejected() -> None:
    df = make_bars().with_columns(pl.lit(None, dtype=pl.String).alias("source"))
    with pytest.raises(SchemaError, match="procedencia"):
        validate_frame(df, REAL_BARS)

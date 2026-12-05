"""Velas de 1 minuto construidas EXCLUSIVAMENTE desde velas spot de 1 s (DEC-023).

Solo contribuyen los segundos con operaciones: apertura = apertura del primer segundo con
operaciones del minuto; cierre = cierre del último; máximo/mínimo = extremos de esos segundos.
Los minutos sin ninguna operación NO se crean (no se rellena hacia delante): la estrategia exige
ventanas de minutos contiguos y se abstiene ante huecos.
Columnas adicionales de diagnóstico: ``min_close_1s`` / ``max_close_1s`` (extremos de los cierres
de 1 s, menos sensibles a impresiones aisladas) y ``n_seconds`` (segundos con operaciones).
"""

from __future__ import annotations

import polars as pl

from oracle.schemas import REAL_BARS, validate_frame


def minute_bars_from_seconds(sec: pl.DataFrame) -> pl.DataFrame:
    validate_frame(sec, REAL_BARS)
    if sec.height == 0:
        raise ValueError("sin velas de 1 s")
    if set(sec.get_column("interval_seconds").unique().to_list()) != {1}:
        raise ValueError("se requieren velas de 1 s")
    if sec.get_column("asset").n_unique() != 1:
        raise ValueError("un único activo")
    d = sec.filter(pl.col("n_trades") > 0).sort("ts_open")
    return (
        d.group_by_dynamic("ts_open", every="1m", closed="left", label="left")
        .agg(
            pl.col("open").first().alias("open"),
            pl.col("high").max().alias("high"),
            pl.col("low").min().alias("low"),
            pl.col("close").last().alias("close"),
            pl.col("volume_base").sum().alias("volume_base"),
            pl.col("volume_quote").sum().alias("volume_quote"),
            pl.col("n_trades").sum().alias("n_trades"),
            pl.col("close").min().alias("min_close_1s"),
            pl.col("close").max().alias("max_close_1s"),
            pl.len().cast(pl.Int32).alias("n_seconds"),
        )
        .with_columns(pl.lit(str(sec.get_column("asset")[0])).alias("asset"))
    )

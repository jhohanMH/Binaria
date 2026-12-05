"""Motor de variables: calcula todas las familias y fija su instante de disponibilidad.

Regla anti-anticipación (doble):
1. Cada variable de la vela t depende solo de velas <= t (verificado por la prueba de
   invariancia de prefijo en ``tests/test_features.py``).
2. Cada fila lleva ``available_at = ts_open + intervalo`` (fin de la vela). La unión con
   decisiones exige ``available_at <= decision_ts`` (``join_features``): una decisión nunca ve
   una vela que aún no ha cerrado.
Las primeras ``warmup`` filas quedan nulas: las medias exponenciales dependen del inicio de la
serie y necesitan un periodo de calentamiento; al procesar por trozos (p. ej. meses) hay que
incluir al menos ``warmup`` velas previas.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import polars as pl

from oracle.features.candles import CandleParams, anatomy, patterns
from oracle.features.recovery import RecoveryParams, recovery_features
from oracle.features.volatility_momentum import VolMomParams, log_return, momentum, volatility
from oracle.schemas import REAL_BARS, validate_frame


@dataclass(frozen=True)
class FeatureParams:
    candles: CandleParams = field(default_factory=CandleParams)
    volmom: VolMomParams = field(default_factory=VolMomParams)
    recovery: RecoveryParams = field(default_factory=RecoveryParams)

    @property
    def warmup(self) -> int:
        v = self.volmom
        return max(
            v.rv_long,
            2 * v.roc,
            v.atr,
            10 * v.rsi,
            10 * (v.macd_slow + v.macd_signal),
            self.recovery.window,
        )


def compute_features(bars: pl.DataFrame, params: FeatureParams | None = None) -> pl.DataFrame:
    """Variables por vela para UNA serie (un activo, un intervalo), ordenada por ``ts_open``."""
    p = params or FeatureParams()
    validate_frame(bars, REAL_BARS)
    if (
        bars.get_column("asset").n_unique() != 1
        or bars.get_column("interval_seconds").n_unique() != 1
    ):
        raise ValueError("compute_features requiere un único activo e intervalo")
    if not bars.get_column("ts_open").is_sorted():
        raise ValueError("las velas deben estar ordenadas por ts_open")
    base = bars.select("ts_open", "open", "high", "low", "close", "interval_seconds")
    feats = (
        base.with_columns(anatomy())
        .with_columns(patterns(p.candles))
        .with_columns(log_return())
        .with_columns(volatility(p.volmom))
        .with_columns(momentum(p.volmom))
        .with_columns(
            pl.col("ts_open").dt.hour().alias("t_hour_utc"),
            pl.col("ts_open").dt.weekday().alias("t_weekday"),
            (pl.col("ts_open") + pl.duration(seconds=pl.col("interval_seconds"))).alias(
                "available_at"
            ),
        )
    )
    feats = pl.concat([feats, recovery_features(bars, p.recovery)], how="horizontal")
    value_cols = [
        c
        for c in feats.columns
        if c not in ("ts_open", "available_at", "open", "high", "low", "close", "interval_seconds")
    ]
    warm = pl.int_range(pl.len()) < p.warmup
    return feats.with_columns(
        [pl.when(warm).then(None).otherwise(pl.col(c)).alias(c) for c in value_cols]
    ).drop("open", "high", "low", "close", "interval_seconds")


def join_features(decisions: pl.DataFrame, feats: pl.DataFrame) -> pl.DataFrame:
    """Asocia a cada decisión las variables de la última vela CERRADA (available_at <= decisión)."""
    return decisions.sort("decision_ts").join_asof(
        feats.sort("available_at"),
        left_on="decision_ts",
        right_on="available_at",
        strategy="backward",
    )

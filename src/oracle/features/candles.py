"""Anatomía de velas y patrones con definiciones matemáticas parametrizables (§7.A del encargo).

Todas las expresiones usan solo la vela actual y velas anteriores (``shift(k)`` con k >= 0).
Los patrones son *formas*; el contexto (p. ej. tendencia previa que distingue martillo de hombre
colgado) se mide aparte y se combina en la definición de cada hipótesis.

Notación por vela t: o, h, l, c; cuerpo B = c − o; rango R = h − l;
mecha superior U = h − max(o, c); mecha inferior L = min(o, c) − l.
"""

from __future__ import annotations

from dataclasses import dataclass

import polars as pl


@dataclass(frozen=True)
class CandleParams:
    """Umbrales de los patrones (fracciones del rango o del cuerpo)."""

    long_wick_body_multiple: float = 2.0  # mecha larga >= k · |cuerpo|
    short_wick_range_max: float = 0.1  # mecha corta <= k · rango
    small_body_range_max: float = 0.35  # cuerpo pequeño <= k · rango
    doji_body_range_max: float = 0.1  # doji: |cuerpo| <= k · rango
    star_body_range_max: float = 0.3  # estrella (vela central) en morning/evening star
    soldiers_close_location_min: float = 0.7  # cierre en el tercio superior (soldados)


def _o(k: int = 0) -> pl.Expr:
    return pl.col("open").shift(k)


def _c(k: int = 0) -> pl.Expr:
    return pl.col("close").shift(k)


def anatomy() -> list[pl.Expr]:
    rng = pl.col("high") - pl.col("low")
    body = pl.col("close") - pl.col("open")
    top = pl.max_horizontal("open", "close")
    bot = pl.min_horizontal("open", "close")
    safe = pl.when(rng > 0).then(rng).otherwise(None)
    return [
        body.alias("c_body"),
        body.abs().alias("c_body_abs"),
        rng.alias("c_range"),
        (pl.col("high") - top).alias("c_upper_wick"),
        (bot - pl.col("low")).alias("c_lower_wick"),
        (body.abs() / safe).fill_null(0.0).alias("c_body_range_ratio"),
        ((pl.col("close") - pl.col("low")) / safe).fill_null(0.5).alias("c_close_location"),
        (rng / pl.col("close")).alias("c_range_rel"),
    ]


def patterns(p: CandleParams) -> list[pl.Expr]:
    """Requiere las columnas de ``anatomy()``."""
    b, r = pl.col("c_body_abs"), pl.col("c_range")
    up, lo = pl.col("c_upper_wick"), pl.col("c_lower_wick")
    bull = pl.col("close") > pl.col("open")
    bear = pl.col("close") < pl.col("open")
    small = (r > 0) & (b <= p.small_body_range_max * r)
    hammer_shape = (
        small & (lo >= p.long_wick_body_multiple * b) & (up <= p.short_wick_range_max * r)
    )
    inverted_shape = (
        small & (up >= p.long_wick_body_multiple * b) & (lo <= p.short_wick_range_max * r)
    )
    prev_bull, prev_bear = _c(1) > _o(1), _c(1) < _o(1)
    bull_engulf = bull & prev_bear & (pl.col("open") <= _c(1)) & (pl.col("close") >= _o(1))
    bear_engulf = bear & prev_bull & (pl.col("open") >= _c(1)) & (pl.col("close") <= _o(1))
    prev_top = pl.max_horizontal(_o(1), _c(1))
    prev_bot = pl.min_horizontal(_o(1), _c(1))
    cur_top = pl.max_horizontal("open", "close")
    cur_bot = pl.min_horizontal("open", "close")
    harami = (cur_top <= prev_top) & (cur_bot >= prev_bot) & (b < (_c(1) - _o(1)).abs())
    star_small = pl.col("c_body_range_ratio").shift(1) <= p.star_body_range_max
    mid1 = (_o(2) + _c(2)) / 2
    morning = (_c(2) < _o(2)) & star_small & bull & (pl.col("close") > mid1)
    evening = (_c(2) > _o(2)) & star_small & bear & (pl.col("close") < mid1)
    loc = pl.col("c_close_location")
    soldiers = (
        bull
        & (_c(1) > _o(1))
        & (_c(2) > _o(2))
        & (pl.col("close") > _c(1))
        & (_c(1) > _c(2))
        & (loc >= p.soldiers_close_location_min)
        & (loc.shift(1) >= p.soldiers_close_location_min)
        & (loc.shift(2) >= p.soldiers_close_location_min)
    )
    crows = (
        bear
        & (_c(1) < _o(1))
        & (_c(2) < _o(2))
        & (pl.col("close") < _c(1))
        & (_c(1) < _c(2))
        & (loc <= 1 - p.soldiers_close_location_min)
        & (loc.shift(1) <= 1 - p.soldiers_close_location_min)
        & (loc.shift(2) <= 1 - p.soldiers_close_location_min)
    )
    out = {
        "p_hammer_shape": hammer_shape,  # martillo / hombre colgado (según contexto)
        "p_inverted_hammer_shape": inverted_shape,  # martillo invertido / estrella fugaz
        "p_doji": (r > 0) & (b <= p.doji_body_range_max * r),
        "p_bullish_engulfing": bull_engulf,
        "p_bearish_engulfing": bear_engulf,
        "p_harami": harami,
        "p_morning_star": morning,
        "p_evening_star": evening,
        "p_three_white_soldiers": soldiers,
        "p_three_black_crows": crows,
    }
    return [e.fill_null(False).alias(k) for k, e in out.items()]

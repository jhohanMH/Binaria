"""Volatilidad (§7.C) y momentum (§7.D) con ventanas exclusivamente hacia atrás.

Definiciones (vela t, retorno logarítmico r_t = ln(c_t / c_{t−1})):
* rv_n      = sqrt(Σ_{i=0}^{n−1} r_{t−i}²)                  volatilidad realizada
* atr_n     = media simple de TR en n velas / c_t,  TR = max(h−l, |h−c_{t−1}|, |l−c_{t−1}|)
* vol_ratio = rv_short / rv_long · sqrt(long/short)          compresión (<1) o expansión (>1)
* roc_n     = c_t / c_{t−n} − 1
* rsi_n     = RSI de Wilder (media exponencial con α = 1/n, sin ajuste)
* macd      = (EMA_f − EMA_s)/c_t, señal = EMA_g(macd), histograma = macd − señal
* mom_z_n   = roc_n / (rv_n · sqrt(1))                        momentum normalizado por volatilidad
* accel_n   = roc_n(t) − roc_n(t−n)                            aceleración
* persist_n = fracción de retornos positivos en n velas          persistencia de dirección
Ninguna expresión usa ``shift`` negativo ni ventanas centradas.
"""

from __future__ import annotations

from dataclasses import dataclass

import polars as pl


@dataclass(frozen=True)
class VolMomParams:
    rv_short: int = 10
    rv_long: int = 60
    atr: int = 14
    roc: int = 10
    rsi: int = 14
    macd_fast: int = 12
    macd_slow: int = 26
    macd_signal: int = 9
    persist: int = 10


def log_return() -> pl.Expr:
    return (pl.col("close") / pl.col("close").shift(1)).log().alias("f_logret")


def volatility(p: VolMomParams) -> list[pl.Expr]:
    r2 = pl.col("f_logret") ** 2
    tr = pl.max_horizontal(
        pl.col("high") - pl.col("low"),
        (pl.col("high") - pl.col("close").shift(1)).abs(),
        (pl.col("low") - pl.col("close").shift(1)).abs(),
    )
    rv_s = r2.rolling_sum(p.rv_short).sqrt()
    rv_l = r2.rolling_sum(p.rv_long).sqrt()
    return [
        rv_s.alias(f"v_rv_{p.rv_short}"),
        rv_l.alias(f"v_rv_{p.rv_long}"),
        (tr.rolling_mean(p.atr) / pl.col("close")).alias(f"v_atr_{p.atr}"),
        (rv_s / rv_l * (p.rv_long / p.rv_short) ** 0.5).alias("v_vol_ratio"),
    ]


def momentum(p: VolMomParams) -> list[pl.Expr]:
    c = pl.col("close")
    roc = c / c.shift(p.roc) - 1
    delta = c.diff()
    gain = delta.clip(lower_bound=0).ewm_mean(alpha=1 / p.rsi, adjust=False)
    loss = (-delta).clip(lower_bound=0).ewm_mean(alpha=1 / p.rsi, adjust=False)
    rsi = 100 - 100 / (1 + gain / loss)
    ema_f = c.ewm_mean(span=p.macd_fast, adjust=False)
    ema_s = c.ewm_mean(span=p.macd_slow, adjust=False)
    macd = (ema_f - ema_s) / c
    signal = macd.ewm_mean(span=p.macd_signal, adjust=False)
    rv = (pl.col("f_logret") ** 2).rolling_sum(p.roc).sqrt()
    return [
        roc.alias(f"m_roc_{p.roc}"),
        pl.when(loss == 0).then(100.0).otherwise(rsi).alias(f"m_rsi_{p.rsi}"),
        macd.alias("m_macd"),
        signal.alias("m_macd_signal"),
        (macd - signal).alias("m_macd_hist"),
        (roc / rv).alias(f"m_mom_z_{p.roc}"),
        (roc - roc.shift(p.roc)).alias(f"m_accel_{p.roc}"),
        (pl.col("f_logret") > 0)
        .cast(pl.Float64)
        .rolling_mean(p.persist)
        .alias(f"m_persist_{p.persist}"),
    ]

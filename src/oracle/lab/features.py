"""Variables causales del laboratorio (solo velas de 1 min cerradas hasta t; DEC-033).

Notación: c, o, h, l = precios de la vela t; v = volumen base; tb = volumen comprador tomador;
n = operaciones; lr = ln(c_t / c_{t−1}); σ_k = desviación típica de lr en k velas;
σp = σ_60 desplazada 5 velas (volatilidad ANTERIOR a un movimiento reciente, como en SR-01).
Las ventanas son por filas: la máscara ``feat_ok`` exige que las LOOKBACK velas previas sean
minutos consecutivos, de modo que fila = minuto. Ninguna variable usa velas posteriores a t:
lo verifican las pruebas de invariancia de prefijo y de mutación (tests/test_lab.py).
"""

from __future__ import annotations

import math

import numpy as np
import polars as pl

LOOKBACK = 305  # velas previas consecutivas exigidas (máximo alcance: σ_60 media en 240 = 300)
EPS = 1e-12


def _div(a: pl.Expr, b: pl.Expr) -> pl.Expr:
    return pl.when(b.abs() > EPS).then(a / b).otherwise(None)


def _log_ratio(a: pl.Expr, b: pl.Expr) -> pl.Expr:
    return pl.when((a > 0) & (b > 0)).then((a / b).log()).otherwise(None)


def base_features(df: pl.DataFrame) -> pl.DataFrame:
    """Variables de un activo. ``df``: velas de 1 min ordenadas (columnas de ``MINUTE_COLUMNS``)."""
    c, o, h, lo = pl.col("close"), pl.col("open"), pl.col("high"), pl.col("low")
    v, tb, n = pl.col("volume_base"), pl.col("taker_buy_base"), pl.col("n_trades")
    vq = pl.col("volume_quote")
    lr = (c / c.shift(1)).log()
    minute = pl.col("ts_open").dt.epoch("s") // 60
    st = pl.col("ts_open") + pl.duration(minutes=1)  # instante de decisión (cierre de t)

    def sd(k: int) -> pl.Expr:
        return lr.rolling_std(k, ddof=1)

    sp = sd(60).shift(5)  # σ previa al movimiento reciente

    def zr(k: int) -> pl.Expr:
        return _div((c / c.shift(k)).log(), sp * math.sqrt(k))

    rng = h - lo
    exprs: list[pl.Expr] = [
        (minute - minute.shift(LOOKBACK) == LOOKBACK).fill_null(False).alias("_win_ok"),
        sp.alias("_sigma_prev"),
        st.alias("signal_ts"),
    ]
    # Retornos normalizados y su secuencia reciente (familias A, B, G)
    exprs += [zr(k).alias(f"z_r{k}") for k in (1, 2, 3, 5, 10, 15, 30, 60, 240)]
    exprs += [_div(lr.shift(j), sp).alias(f"z_lag{j}") for j in range(1, 10)]
    # Volatilidad, compresión y expansión (familia D)
    exprs += [
        _log_ratio(sd(5), sd(60)).alias("v_5_60"),
        _log_ratio(sd(15), sd(60)).alias("v_15_60"),
        _log_ratio(sd(60), sd(240)).alias("v_60_240"),
        _log_ratio(sd(15), sd(240)).alias("v_15_240"),
        _div((h / lo).log(), sp).alias("v_range1"),
        _div((h / lo).log().rolling_mean(5), sp).alias("v_range5"),
    ]
    # Velocidad y aceleración (familia F)
    exprs += [
        _div(lr - lr.shift(1), sp).alias("acc1"),
        _div((c / c.shift(5)).log() - (c.shift(5) / c.shift(10)).log(), sp * math.sqrt(5)).alias(
            "acc5"
        ),
        _log_ratio(lr.abs().rolling_mean(3), lr.abs().rolling_mean(15).shift(3)).alias("speed3"),
    ]
    # Posición en el rango y rupturas (familias C, H)
    for k in (15, 60, 240):
        hi, lw = h.rolling_max(k), lo.rolling_min(k)
        exprs += [
            _div(c - lw, hi - lw).alias(f"pos{k}"),
            _div((c / hi.shift(1)).log(), sp).alias(f"brk_hi{k}"),
            _div((c / lw.shift(1)).log(), sp).alias(f"brk_lo{k}"),
        ]
    lvl_hi, lvl_lo = h.rolling_max(60).shift(3), lo.rolling_min(60).shift(3)
    exprs += [
        _div((h.rolling_max(3) / lvl_hi).log(), sp).alias("fb_ex_hi"),
        _div((c / lvl_hi).log(), sp).alias("fb_back_hi"),
        _div((lo.rolling_min(3) / lvl_lo).log(), sp).alias("fb_ex_lo"),
        _div((c / lvl_lo).log(), sp).alias("fb_back_lo"),
    ]
    # Anatomía de vela y secuencias (familia G)
    upw = _div(h - pl.max_horizontal(o, c), rng)
    low = _div(pl.min_horizontal(o, c) - lo, rng)
    body = _div(c - o, rng)
    sgn = lr.sign()
    exprs += [
        body.fill_null(0.0).alias("body"),
        upw.fill_null(0.0).alias("upwick"),
        low.fill_null(0.0).alias("lowwick"),
        body.shift(1).fill_null(0.0).alias("body_prev"),
        upw.shift(1).fill_null(0.0).alias("upwick_prev"),
        low.shift(1).fill_null(0.0).alias("lowwick_prev"),
        sgn.rolling_sum(15).alias("updown15"),
        sgn.rolling_sum(5).alias("updown5"),
    ]
    # Volumen, flujo tomador y su interacción con el precio (familia M)
    tbs = _div(tb, v) - 0.5
    tbs_k = {k: _div(tb.rolling_sum(k), v.rolling_sum(k)) - 0.5 for k in (5, 15, 60)}
    exprs += [
        _log_ratio(v, v.rolling_mean(60).shift(1)).alias("lv_rel1"),
        _log_ratio(v.rolling_sum(5), 5 * v.rolling_mean(60).shift(5)).alias("lv_rel5"),
        _log_ratio(n.cast(pl.Float64), n.cast(pl.Float64).rolling_mean(60).shift(1)).alias(
            "ln_ntr_rel"
        ),
        _log_ratio(
            _div(v, n.cast(pl.Float64)), _div(v, n.cast(pl.Float64)).rolling_mean(60).shift(1)
        ).alias("ln_size_rel"),
        tbs.alias("tbs1"),
        *[e.alias(f"tbs{k}") for k, e in tbs_k.items()],
        (tbs_k[5] * zr(5)).alias("flow_x_move5"),
        (tbs_k[15] * zr(15)).alias("flow_x_move15"),
        _div((c / _div(vq, v)).log(), sp).alias("vwap_dev1"),
        _div((c / _div(vq.rolling_sum(15), v.rolling_sum(15))).log(), sp).alias("vwap_dev15"),
        _div((c / _div(vq.rolling_sum(60), v.rolling_sum(60))).log(), sp).alias("vwap_dev60"),
    ]
    # Estacionalidad intradía del instante de decisión (familia L)
    mod60 = st.dt.minute().cast(pl.Float64)
    hour = st.dt.hour().cast(pl.Float64) + mod60 / 60.0
    exprs += [
        (2 * math.pi * mod60 / 60).sin().alias("s_min_sin"),
        (2 * math.pi * mod60 / 60).cos().alias("s_min_cos"),
        (2 * math.pi * hour / 24).sin().alias("s_hour_sin"),
        (2 * math.pi * hour / 24).cos().alias("s_hour_cos"),
        st.dt.weekday().cast(pl.Float64).alias("s_dow"),
        (st.dt.minute() % 5 == 0).cast(pl.Float64).alias("s_m5"),
        (st.dt.minute() % 15 == 0).cast(pl.Float64).alias("s_m15"),
        (st.dt.minute() == 0).cast(pl.Float64).alias("s_m60"),
        (((st.dt.hour() % 8) * 60 + st.dt.minute()).cast(pl.Float64) / 480.0).alias(
            "s_funding_phase"
        ),
    ]
    # Régimen de tendencia (familia E; el percentil de volatilidad se añade aparte)
    exprs += [
        _div((c / c.shift(60)).log().abs(), lr.abs().rolling_sum(60)).alias("er60"),
        _div((c / c.shift(240)).log().abs(), lr.abs().rolling_sum(240)).alias("er240"),
        _log_ratio(sd(60), sd(60).rolling_mean(240)).alias("v_60_rel4h"),
    ]
    # Shock y recuperación (lecciones de SR-01)
    for k in (5, 15):
        spk = sd(60).shift(k)
        lmin, hmax, cl = lo.rolling_min(k), h.rolling_max(k), c.shift(k)
        exprs += [
            _div((lmin / cl).log(), spk * math.sqrt(k)).alias(f"dz{k}"),
            _div((hmax / cl).log(), spk * math.sqrt(k)).alias(f"uz{k}"),
            _div(c - lmin, cl - lmin).clip(-1.0, 2.0).alias(f"rec{k}"),
            _div(hmax - c, hmax - cl).clip(-1.0, 2.0).alias(f"retr{k}"),
        ]
    out = df.with_columns(exprs)
    return out.with_columns(
        vol_pct30d=pl.Series(
            causal_daily_percentile(
                out.get_column("ts_open"), out.get_column("_sigma_prev").to_numpy()
            )
        )
    )


def causal_daily_percentile(ts_open: pl.Series, values: np.ndarray, days: int = 30) -> np.ndarray:
    """Percentil (0–100, punto medio) de cada valor frente a los valores de los ``days`` días UTC
    COMPLETOS anteriores (referencia que termina antes del día del valor). NaN si la referencia
    tiene menos de la mitad de los minutos posibles."""
    v = np.asarray(values, dtype=float)
    day = (ts_open.dt.epoch("s") // 86_400).to_numpy().astype(np.int64)
    out = np.full(v.size, np.nan)
    if v.size == 0:
        return out
    uniq = np.unique(day)
    starts = np.searchsorted(day, uniq, "left")
    ends = np.searchsorted(day, uniq, "right")
    min_n = days * 1440 // 2
    for d, a, b in zip(uniq, starts, ends, strict=True):
        lo_i = int(np.searchsorted(day, d - days, "left"))
        ref = v[lo_i:a]
        ref = np.sort(ref[np.isfinite(ref)])
        if ref.size < min_n:
            continue
        x = v[a:b]
        left = np.searchsorted(ref, x, "left")
        right = np.searchsorted(ref, x, "right")
        pct = 100.0 * (left + right) / (2.0 * ref.size)
        out[a:b] = np.where(np.isfinite(x), pct, np.nan)
    return out


CROSS_SOURCE = ("z_r1", "z_r5", "z_r15", "tbs5")


def add_cross(own: pl.DataFrame, other: pl.DataFrame) -> pl.DataFrame:
    """Variables del otro activo en el MISMO minuto t (ya cerrado) y relaciones entre ambos."""
    o = other.select(
        "ts_open",
        *[pl.col(x).alias(f"x_{x}") for x in CROSS_SOURCE],
        (pl.col("close") / pl.col("close").shift(1)).log().alias("_x_lr"),
        pl.col("_win_ok").alias("_x_win_ok"),
    )
    j = own.join(o, on="ts_open", how="left", maintain_order="left")
    lr = (pl.col("close") / pl.col("close").shift(1)).log()
    return j.with_columns(
        (pl.col("z_r5") - pl.col("x_z_r5")).alias("x_rel5"),
        (pl.col("z_r15") - pl.col("x_z_r15")).alias("x_rel15"),
        pl.rolling_corr(lr, pl.col("_x_lr"), window_size=60).alias("x_corr60"),
    ).drop("_x_lr")


def feature_columns(df: pl.DataFrame) -> list[str]:
    skip = set(MINUTE_SET) | {"asset", "signal_ts", "feat_ok"}
    return [
        c
        for c in df.columns
        if c not in skip and not c.startswith("_") and not c.startswith("out_")
    ]


MINUTE_SET = (
    "ts_open",
    "open",
    "high",
    "low",
    "close",
    "volume_base",
    "volume_quote",
    "n_trades",
    "taker_buy_base",
    "taker_buy_quote",
)


def valid_mask(df: pl.DataFrame) -> pl.Expr:
    """Filas utilizables: ventana consecutiva, σ previa finita > 0 y datos del otro activo."""
    ok = pl.col("_win_ok") & pl.col("_sigma_prev").is_finite() & (pl.col("_sigma_prev") > 0)
    if "_x_win_ok" in df.columns:
        ok = ok & pl.col("_x_win_ok").fill_null(False)
    return ok.fill_null(False)


def build(own: pl.DataFrame, other: pl.DataFrame | None = None) -> pl.DataFrame:
    """Variables + máscara. Los NaN se convierten en null: en polars ``NaN >= x`` es True, y una
    regla podría dispararse con un valor ausente; con null la comparación es null y no dispara."""
    f = base_features(own)
    if other is not None:
        f = add_cross(f, base_features(other))
    if not f.get_column("ts_open").is_sorted():
        raise RuntimeError("variables desordenadas tras el cruce de activos")
    floats = [c for c, t in f.schema.items() if t in (pl.Float64, pl.Float32)]
    f = f.with_columns(pl.col(c).fill_nan(None) for c in floats)
    return f.with_columns(valid_mask(f).alias("feat_ok"))

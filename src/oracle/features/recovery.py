"""Caída y recuperación (§7.E del encargo; base de H-001, H-002, H-009 y H-010).

Para cada vela t y una ventana de W velas [t−W+1, t] (solo pasado y presente):
* p   = índice del máximo de ``high`` en la ventana (la última aparición si hay empates)
* q   = índice del mínimo de ``low`` en [p, t] (la última aparición si hay empates)
* H = high_p, Lq = low_q
* drop_depth      = (H − Lq) / H                         intensidad de la caída (≥ 0)
* drop_bars       = q − p                                 duración de la caída (velas)
* drop_speed      = drop_depth / max(drop_bars, 1)        pendiente media por vela
* drop_accel      = pendiente de la 2ª mitad de la caída − pendiente de la 1ª mitad
                    (retornos logarítmicos de cierre medios; 0 si la caída dura < 2 velas)
* recovery_frac   = (c_t − Lq) / (H − Lq)                 fracción recuperada (0 si H = Lq)
* recovery_bars   = t − q                                 tiempo desde el mínimo
* recovery_speed  = recovery_frac · drop_depth / max(recovery_bars, 1)
* speed_ratio     = recovery_speed / drop_speed           relación de velocidades (H-010; NaN si
                    drop_speed = 0)
* depth_vol       = drop_depth / rv (volatilidad realizada de la ventana)  intensidad normalizada
Ninguna magnitud usa velas posteriores a t. Las primeras W−1 velas quedan como NaN.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import polars as pl
from numpy.lib.stride_tricks import sliding_window_view


@dataclass(frozen=True)
class RecoveryParams:
    window: int = 30


def _last_argmax(a: np.ndarray) -> np.ndarray:
    """Índice de la última aparición del máximo por fila."""
    rev = a[:, ::-1]
    out: np.ndarray = a.shape[1] - 1 - np.argmax(rev, axis=1)
    return out


def recovery_features(df: pl.DataFrame, p: RecoveryParams) -> pl.DataFrame:
    """Devuelve un DataFrame alineado con ``df`` con las columnas ``r_*``."""
    n, w = df.height, p.window
    cols = [
        "r_drop_depth",
        "r_drop_bars",
        "r_drop_speed",
        "r_drop_accel",
        "r_recovery_frac",
        "r_recovery_bars",
        "r_recovery_speed",
        "r_speed_ratio",
        "r_depth_vol",
    ]
    out = {c: np.full(n, np.nan) for c in cols}
    if n >= w:
        hi = sliding_window_view(df["high"].to_numpy().astype(float), w)
        lo = sliding_window_view(df["low"].to_numpy().astype(float), w)
        cl = sliding_window_view(df["close"].to_numpy().astype(float), w)
        m = hi.shape[0]
        rows = np.arange(m)
        p_idx = _last_argmax(hi)
        idx = np.arange(w)[None, :]
        lo_after = np.where(idx >= p_idx[:, None], lo, np.inf)
        q_idx = _last_argmax(-lo_after)
        peak = hi[rows, p_idx]
        trough = lo[rows, q_idx]
        depth = np.where(peak > 0, (peak - trough) / peak, np.nan)
        dbars = (q_idx - p_idx).astype(float)
        dspeed = depth / np.maximum(dbars, 1)
        lr = np.diff(np.log(cl), axis=1)  # lr[:, j] = ln(c_{j+1}/c_j) dentro de la ventana
        accel = np.zeros(m)
        for i in np.flatnonzero(dbars >= 2):  # caídas de >= 2 velas (bucle acotado por W)
            seg = lr[i, p_idx[i] : q_idx[i]]
            half = seg.size // 2
            if half >= 1 and seg.size - half >= 1:
                accel[i] = seg[half:].mean() - seg[:half].mean()
        span = peak - trough
        close_t = cl[:, -1]
        rfrac = np.where(span > 0, (close_t - trough) / np.where(span > 0, span, 1), 0.0)
        rbars = (w - 1 - q_idx).astype(float)
        rspeed = rfrac * depth / np.maximum(rbars, 1)
        with np.errstate(divide="ignore", invalid="ignore"):
            ratio = np.where(dspeed > 0, rspeed / dspeed, np.nan)
            rv = np.sqrt((lr**2).sum(axis=1))
            dvol = np.where(rv > 0, depth / rv, np.nan)
        vals = [depth, dbars, dspeed, accel, rfrac, rbars, rspeed, ratio, dvol]
        for c, v in zip(cols, vals, strict=True):
            out[c][w - 1 :] = v
    return pl.DataFrame(out)

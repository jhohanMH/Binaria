"""Régimen de volatilidad causal: percentil de una medida frente a sus valores ANTERIORES.

Para la vela q: valores de las velas con instante en [t_q − W, t_q) (estrictamente anteriores,
ventana de W segundos). Percentil de punto medio:
    pct = 100 · (#{v < x} + 0,5·#{v = x}) / #{v finitos}
Si hay menos de ``min_count`` valores finitos: régimen UNKNOWN.
Etiquetas: LOW (<= b_LOW), NORMAL (<= b_NORMAL), HIGH (<= b_HIGH), EXTREME (> b_HIGH).
"""

from __future__ import annotations

import numpy as np


def causal_percentiles(
    t_sec: np.ndarray, values: np.ndarray, query: np.ndarray, window_s: int, min_count: int
) -> np.ndarray:
    t = np.asarray(t_sec, dtype=np.int64)
    v = np.asarray(values, dtype=float)
    if t.size > 1 and (np.diff(t) <= 0).any():
        raise ValueError("t_sec debe ser estrictamente creciente")
    out = np.full(len(query), np.nan)
    for k, q in enumerate(np.asarray(query, dtype=np.int64)):
        x = v[q]
        if not np.isfinite(x):
            continue
        lo = int(np.searchsorted(t, t[q] - window_s, "left"))
        w = v[lo:q]
        w = w[np.isfinite(w)]
        if w.size < min_count:
            continue
        out[k] = 100.0 * ((w < x).sum() + 0.5 * (w == x).sum()) / w.size
    return out


def regime_labels(pct: np.ndarray, low: float, normal: float, high: float) -> np.ndarray:
    p = np.asarray(pct, dtype=float)
    lab = np.full(p.shape, "UNKNOWN", dtype=object)
    fin = np.isfinite(p)
    lab[fin & (p <= low)] = "LOW"
    lab[fin & (p > low) & (p <= normal)] = "NORMAL"
    lab[fin & (p > normal) & (p <= high)] = "HIGH"
    lab[fin & (p > high)] = "EXTREME"
    return lab

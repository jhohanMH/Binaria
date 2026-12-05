"""Política de selección de contratos simulados (sin solapes, primero en llegar).

Para UN activo y UN horizonte: los candidatos se recorren en orden de entrada; se acepta un
candidato si su entrada es posible (precio de entrada disponible, conocido a los pocos segundos
de la entrada) y su instante de entrada es >= el vencimiento del último contrato aceptado.
La decisión no usa ninguna información posterior a la entrada del candidato.
"""

from __future__ import annotations

import numpy as np


def select_non_overlapping(
    entry_ts: np.ndarray, expiry_ts: np.ndarray, entry_available: np.ndarray
) -> np.ndarray:
    """Máscara booleana de candidatos aceptados. ``entry_ts`` debe estar ordenado."""
    e = np.asarray(entry_ts, dtype=np.int64)
    x = np.asarray(expiry_ts, dtype=np.int64)
    ok = np.asarray(entry_available, dtype=bool)
    if not (e.shape == x.shape == ok.shape):
        raise ValueError("dimensiones distintas")
    if e.size > 1 and (np.diff(e) < 0).any():
        raise ValueError("los candidatos deben estar ordenados por entrada")
    if (x <= e).any():
        raise ValueError("el vencimiento debe ser posterior a la entrada")
    selected = np.zeros(e.size, dtype=bool)
    busy_until = np.iinfo(np.int64).min
    for i in np.flatnonzero(ok):
        if e[i] >= busy_until:
            selected[i] = True
            busy_until = x[i]
    return selected

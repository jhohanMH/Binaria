"""Validación temporal del descubrimiento: walk-forward expansivo por trimestres con embargo.

Pliegues de prueba 2022T3 … 2023T4 dentro de DEVELOPMENT. Entrenamiento = todo lo anterior al
pliegue menos un embargo de 1 día, mayor que cualquier horizonte (900 s), de modo que ninguna
etiqueta de entrenamiento se solapa con el pliegue de prueba.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np

EMBARGO_S = 86_400
TEST_QUARTERS = (
    ("2022Q3", "2022-07-01", "2022-10-01"),
    ("2022Q4", "2022-10-01", "2023-01-01"),
    ("2023Q1", "2023-01-01", "2023-04-01"),
    ("2023Q2", "2023-04-01", "2023-07-01"),
    ("2023Q3", "2023-07-01", "2023-10-01"),
    ("2023Q4", "2023-10-01", "2024-01-01"),
)


def _ep(d: str) -> int:
    return int(datetime.fromisoformat(d).replace(tzinfo=UTC).timestamp())


@dataclass(frozen=True)
class Fold:
    name: str
    test_start: int  # época (s), inclusive
    test_end: int  # exclusivo

    @property
    def train_end(self) -> int:
        return self.test_start - EMBARGO_S

    def train_mask(self, signal_ts: np.ndarray, horizon_s: int = 900) -> np.ndarray:
        """Decisiones cuya etiqueta termina antes del fin del entrenamiento (purga)."""
        t = np.asarray(signal_ts, dtype=np.int64)
        return t + horizon_s < self.train_end

    def test_mask(self, signal_ts: np.ndarray) -> np.ndarray:
        t = np.asarray(signal_ts, dtype=np.int64)
        return (t >= self.test_start) & (t < self.test_end)


FOLDS = tuple(Fold(n, _ep(a), _ep(b)) for n, a, b in TEST_QUARTERS)


def fold_index(signal_ts: np.ndarray) -> np.ndarray:
    """Índice del pliegue de prueba de cada decisión (−1 si no está en ninguno)."""
    out = np.full(np.asarray(signal_ts).shape, -1, dtype=np.int64)
    for k, f in enumerate(FOLDS):
        out[f.test_mask(signal_ts)] = k
    return out

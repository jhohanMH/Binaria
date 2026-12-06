"""Evaluación económica de direcciones: operaciones sin solapes, clasificación y métricas.

Dirección por decisión: +1 CALL, −1 PUT, 0 abstención. Contrato MA0 (primario) o L1 (robustez):
ver ``oracle.lab.data``. La disponibilidad de entrada se conoce en la entrada: para MA0, que exista
la vela siguiente; para L1 se aproxima con el resultado evaluable (solo robustez).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy import stats

from oracle.simulation.metrics import CellSpec, classify, summarize
from oracle.simulation.selection import select_non_overlapping

PAYOUTS = (0.60, 0.70, 0.75, 0.80, 0.85, 0.88, 0.90, 0.92)
PRIMARY_PAYOUT = 0.80


def breakeven(r: float) -> float:
    return 1.0 / (1.0 + r)


@dataclass(frozen=True)
class Market:
    """Arrays alineados por decisión (un activo, orden temporal)."""

    signal_ts: np.ndarray  # int64, época (s)
    next_bar_ok: np.ndarray  # bool: existe la vela siguiente (entrada MA0 posible)
    outcomes: dict[tuple[str, int], np.ndarray]  # (contrato, h) → CALL_WIN/PUT_WIN/TIE/NE
    day: np.ndarray  # int64, día UTC de la decisión


def select(direction: np.ndarray, m: Market, h: int, contract: str = "ma0") -> np.ndarray:
    """Índices de las operaciones aceptadas (sin solapes, primero en llegar)."""
    cand = np.flatnonzero(direction != 0)
    if cand.size == 0:
        return cand
    lat = 0 if contract == "ma0" else 1
    entry = m.signal_ts[cand] + lat
    avail = (
        m.next_bar_ok[cand]
        if contract == "ma0"
        else m.outcomes[(contract, h)][cand] != "NOT_EVALUABLE"
    )
    keep = select_non_overlapping(entry, entry + h, avail)
    return np.asarray(cand[keep], dtype=np.int64)


def classify_idx(
    direction: np.ndarray, m: Market, h: int, idx: np.ndarray, contract: str
) -> np.ndarray:
    d = np.where(direction[idx] > 0, "CALL", "PUT")
    return classify(m.outcomes[(contract, h)][idx], d)


def quick(cls_: np.ndarray, r: float = PRIMARY_PAYOUT) -> dict[str, Any]:
    """Métricas rápidas (sin bootstrap) para ensayos y selección."""
    c = cls_[~np.isnan(cls_)]
    w, lo, t = int((c == 1).sum()), int((c == -1).sum()), int((c == 0).sum())
    n, nt = w + lo + t, w + lo
    out: dict[str, Any] = {"n": n, "wins": w, "losses": lo, "ties": t}
    if nt:
        p = w / nt
        out["wr"] = p
        out["wr_lcb"] = wilson_lower(w, nt)
        out["ev"] = {f"{x:.2f}": (w * x - lo) / n for x in PAYOUTS}
        out["p_exact_vs_be"] = float(stats.binom.sf(w - 1, nt, breakeven(r)))
    return out


def wilson_lower(w: int, n: int, z: float = 1.959964) -> float:
    if n == 0:
        return 0.0
    p = w / n
    den = 1 + z * z / n
    centre = p + z * z / (2 * n)
    rad = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return float((centre - rad) / den)


def full_summary(cls_: np.ndarray, day: np.ndarray, *, boot: int, seed: int) -> dict[str, Any]:
    return summarize(cls_, day, CellSpec(PAYOUTS, PRIMARY_PAYOUT, 0.05, boot, seed))

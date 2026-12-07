"""Análisis secuencial SIEMPRE VÁLIDO para la tasa de acierto de contratos binarios (M009).

Permite mirar los resultados tantas veces como se quiera sin inflar el error de tipo I (desigualdad
de Ville para supermartingalas no negativas).

- ``e_value``: proceso e para H0: p ≤ p0 (p0 = acierto de equilibrio). Es la razón de verosimilitud
  mezclada con una previa uniforme sobre (p0, 1). Bajo cualquier p ≤ p0 es una supermartingala, así
  que P(sup E_n ≥ 1/α) ≤ α. Se rechaza H0 en cuanto E ≥ 1/α.
- ``confidence_sequence``: secuencia de confianza de Robbins, la mezcla Beta(1, 1) frente a cada p
  puntual. {p : B(W+1, L+1) / (p^W (1−p)^L) < 1/α} contiene el p verdadero en todo n a la vez con
  probabilidad ≥ 1 − α.
- Los empates (reembolsados) no cuentan.
"""

from __future__ import annotations

import math

import numpy as np

GRID = 4000


def breakeven(payout: float) -> float:
    """Acierto de equilibrio de un contrato que paga ``payout`` por unidad y pierde la unidad."""
    return 1.0 / (1.0 + payout)


def _logsumexp(x: np.ndarray) -> float:
    m = float(np.max(x))
    return m + math.log(float(np.exp(x - m).sum()))


def e_value(wins: int, losses: int, p0: float) -> float:
    """E-valor de la mezcla uniforme sobre (p0, 1) frente a p0 (H0: p ≤ p0)."""
    if wins + losses == 0:
        return 1.0
    q = p0 + (1.0 - p0) * (np.arange(GRID) + 0.5) / GRID  # punto medio de cada celda
    ll = wins * np.log(q) + losses * np.log1p(-q)
    l0 = wins * math.log(p0) + losses * math.log1p(-p0)
    return float(math.exp(_logsumexp(ll) - math.log(GRID) - l0))


def confidence_sequence(wins: int, losses: int, alpha: float = 0.05) -> tuple[float, float]:
    """Intervalo [lo, hi] de la secuencia de confianza de Robbins al nivel 1 − α."""
    p = (np.arange(1, 20000) / 20000.0).astype(float)
    log_mix = math.lgamma(wins + 1) + math.lgamma(losses + 1) - math.lgamma(wins + losses + 2)
    log_e = log_mix - (wins * np.log(p) + losses * np.log1p(-p))
    keep = p[log_e < math.log(1.0 / alpha)]
    if keep.size == 0:  # no ocurre con α < 1, salvo por la resolución de la rejilla
        return (0.0, 1.0)
    return (float(keep.min()), float(keep.max()))


def monitor(
    wins: int, losses: int, payout: float = 0.80, alpha: float = 0.05 / 3
) -> dict[str, object]:
    """Resumen secuencial de una estrategia: e-valor, secuencia de confianza y estado."""
    p0 = breakeven(payout)
    e = e_value(wins, losses, p0)
    lo, hi = confidence_sequence(wins, losses, alpha)
    n = wins + losses
    if e >= 1.0 / alpha:
        state = "VENTAJA_SECUENCIAL"  # p > p0 con error ≤ α en cualquier momento de parada
    elif hi < p0:
        state = "SIN_VENTAJA_SECUENCIAL"  # todo el intervalo por debajo del equilibrio
    else:
        state = "EN_CURSO"
    return {
        "n_nontie": n,
        "wins": wins,
        "losses": losses,
        "win_rate": wins / n if n else None,
        "breakeven": p0,
        "e_value": e,
        "threshold": 1.0 / alpha,
        "cs_low": lo,
        "cs_high": hi,
        "alpha": alpha,
        "state": state,
    }

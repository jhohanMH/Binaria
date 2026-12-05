"""Potencia estadística y tamaño muestral para contratos binarios de pago fijo (AUD-0005, DEC-018).

Planteamiento formal (por segmento activo × horizonte × hipótesis):

* Estadístico: número de victorias X entre n operaciones **no empatadas**.
* H0: p ≤ p0 = 1/(1+r)  (expectativa ≤ 0 con pago neto r; empates reembolsados).
  Si la regla es "empate = pérdida", los empates cuentan como derrotas y p0 se aplica sobre todas
  las operaciones.
* H1: p = p0 + δ  (δ = ventaja en puntos de acierto sobre el equilibrio).
* Prueba binomial exacta unilateral de nivel α/m (Bonferroni sobre m pruebas de la familia).
* Potencia objetivo 1 − β.
* Supuesto central: operaciones INDEPENDIENTES. Con dependencia, el tamaño efectivo es
  n_eff = n / DEFF y se necesitan n·DEFF operaciones para el mismo n_eff.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import stats


def breakeven(payout_net: float) -> float:
    """Acierto de equilibrio (sobre operaciones no empatadas con reembolso, o sobre todas si el
    empate se pierde)."""
    if payout_net <= 0:
        raise ValueError("payout_net > 0")
    return 1.0 / (1.0 + payout_net)


def normal_approx_n(p0: float, delta: float, alpha: float, power: float) -> int:
    za, zb = float(stats.norm.ppf(1 - alpha)), float(stats.norm.ppf(power))
    p1 = p0 + delta
    n = ((za * math.sqrt(p0 * (1 - p0)) + zb * math.sqrt(p1 * (1 - p1))) / delta) ** 2
    return math.ceil(n)


def exact_power(n: np.ndarray | int, p0: float, p1: float, alpha: float) -> np.ndarray:
    """Potencia de la prueba binomial exacta unilateral (rechazo si X ≥ k_crit)."""
    ns = np.atleast_1d(np.asarray(n, dtype=np.int64))
    k0 = stats.binom.ppf(1 - alpha, ns, p0)  # menor k con F(k) ≥ 1-α ⇒ P(X > k0) ≤ α
    return np.asarray(stats.binom.sf(k0, ns, p1), dtype=float)


@dataclass(frozen=True)
class ExactN:
    normal_approx: int
    first_reaching: int  # primer n con potencia ≥ objetivo
    stable_from: int  # n a partir del cual la potencia ya no baja del objetivo (diente de sierra)
    power_at_normal_approx: float


def exact_n(p0: float, delta: float, alpha: float, power: float) -> ExactN:
    approx = normal_approx_n(p0, delta, alpha, power)
    lo, hi = max(10, int(approx * 0.7)), int(approx * 1.4) + 200
    ns = np.arange(lo, hi)
    pw = exact_power(ns, p0, p0 + delta, alpha)
    ok = pw >= power
    if not ok.any():
        raise RuntimeError("rango de búsqueda insuficiente")
    first = int(ns[np.argmax(ok)])
    bad_idx = np.flatnonzero(~ok)
    stable = int(ns[bad_idx[-1] + 1]) if bad_idx.size else int(ns[0])
    return ExactN(approx, first, stable, float(exact_power(approx, p0, p0 + delta, alpha)[0]))


def overlap_design_effect(horizon_s: float, spacing_s: float) -> float:
    """DEFF de resultados con ventanas solapadas bajo paseo aleatorio sin deriva.

    Dos contratos separados k·s con horizonte h comparten la fracción f = 1 − k·s/h del recorrido;
    la correlación de los signos de dos gaussianas con correlación f es (2/π)·arcsin(f).
    DEFF = 1 + 2·Σ_{k: f>0} (2/π)·arcsin(f_k)  (serie larga; sin corrección de muestra finita).
    """
    if horizon_s <= 0 or spacing_s <= 0:
        raise ValueError("parámetros positivos")
    total = 0.0
    k = 1
    while (f := 1.0 - k * spacing_s / horizon_s) > 0:
        total += (2 / math.pi) * math.asin(f)
        k += 1
    return 1.0 + 2.0 * total


def ar1_design_effect(rho: float) -> float:
    """DEFF de una media con autocorrelación AR(1) ρ: (1+ρ)/(1−ρ)."""
    if not -1 < rho < 1:
        raise ValueError("|rho| < 1")
    return (1 + rho) / (1 - rho)


def required_total_trades(n_independent_nontie: int, deff: float = 1.0, p_tie: float = 0.0) -> int:
    """Operaciones totales para lograr ``n_independent_nontie`` efectivas no empatadas."""
    if not 0 <= p_tie < 1 or deff < 1:
        raise ValueError("p_tie en [0,1) y deff ≥ 1")
    return math.ceil(n_independent_nontie * deff / (1 - p_tie))

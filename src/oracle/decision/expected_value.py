"""Expectativa económica de contratos binarios de pago fijo.

Convención: importe invertido = 1 unidad. Con pago neto ``r`` (0.80 = +80 %):

* victoria: +r
* derrota:  -1
* empate:   0 si la regla es REFUND, -1 si es LOSS
* costes adicionales por operación: ``-c``

    EV = p_win·r + p_tie·tie_return − p_loss − c

Con r = 0.80 y sin empates, el acierto de equilibrio es 1/(1+r) ≈ 55.56 %: un 55 % de aciertos
PIERDE dinero. El porcentaje de acierto no es rentabilidad.

Si la regla de empate no está verificada (``TieRule.UNVERIFIED``) no se calcula expectativa.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction

import numpy as np
from scipy import stats

from oracle.domain import Action, Outcome, TieRule

_EPS = 1e-12


class UnverifiedContractError(ValueError):
    """No se puede evaluar la expectativa con reglas contractuales no verificadas."""


@dataclass(frozen=True)
class PayoffSpec:
    payout_net: float
    tie_rule: TieRule
    cost_per_trade: float = 0.0

    def __post_init__(self) -> None:
        if not (0 < self.payout_net <= 10):
            raise ValueError(f"payout_net fuera de rango: {self.payout_net}")
        if self.cost_per_trade < 0:
            raise ValueError("cost_per_trade no puede ser negativo")
        if self.tie_rule is TieRule.UNVERIFIED:
            raise UnverifiedContractError(
                "regla de empate no verificada: la expectativa no es calculable de forma honesta"
            )

    @property
    def tie_return(self) -> float:
        return 0.0 if self.tie_rule is TieRule.REFUND else -1.0


def _check_probs(p_win: float, p_tie: float) -> float:
    for name, p in (("p_win", p_win), ("p_tie", p_tie)):
        if not 0.0 <= p <= 1.0:
            raise ValueError(f"{name} debe estar en [0, 1]: {p}")
    p_loss = 1.0 - p_win - p_tie
    if p_loss < -_EPS:
        raise ValueError("p_win + p_tie > 1")
    return max(p_loss, 0.0)


def expected_value(p_win: float, payoff: PayoffSpec, p_tie: float = 0.0) -> float:
    """Expectativa por unidad invertida."""
    p_loss = _check_probs(p_win, p_tie)
    return p_win * payoff.payout_net + p_tie * payoff.tie_return - p_loss - payoff.cost_per_trade


def breakeven_win_probability(payoff: PayoffSpec, p_tie: float = 0.0) -> float:
    """Probabilidad de victoria que anula la expectativa, dada una probabilidad de empate."""
    _check_probs(0.0, p_tie)
    return (1.0 - p_tie * (1.0 + payoff.tie_return) + payoff.cost_per_trade) / (
        1.0 + payoff.payout_net
    )


def realized_returns(
    actions: Sequence[Action | str],
    outcomes: Sequence[Outcome | str],
    payouts: Sequence[float] | float,
    tie_rule: TieRule,
    cost_per_trade: float = 0.0,
) -> np.ndarray:
    """Retorno por unidad de cada operación ejecutada (simulada) con su pago observado.

    No admite ABSTAIN (no es una operación) ni NOT_EVALUABLE (no puede puntuarse): ambos casos
    deben filtrarse explícitamente antes, para que nunca se descarten en silencio.
    """
    if tie_rule is TieRule.UNVERIFIED:
        raise UnverifiedContractError("regla de empate no verificada")
    n = len(actions)
    if len(outcomes) != n:
        raise ValueError("actions y outcomes deben tener la misma longitud")
    pay = (
        np.full(n, float(payouts))
        if isinstance(payouts, (int, float))
        else np.asarray(payouts, float)
    )
    if pay.shape != (n,):
        raise ValueError("payouts debe ser escalar o de la misma longitud")
    if np.any(pay <= 0):
        raise ValueError("pagos deben ser positivos")
    tie_ret = 0.0 if tie_rule is TieRule.REFUND else -1.0
    out = np.empty(n, float)
    for i, (a, o) in enumerate(zip(actions, outcomes, strict=True)):
        act, oc = Action(a), Outcome(o)
        if act is Action.ABSTAIN:
            raise ValueError(f"posición {i}: ABSTAIN no es una operación")
        if oc is Outcome.NOT_EVALUABLE:
            raise ValueError(f"posición {i}: resultado NOT_EVALUABLE no puntuable")
        if oc is Outcome.TIE:
            out[i] = tie_ret
        elif (act is Action.CALL) == (oc is Outcome.CALL_WIN):
            out[i] = pay[i]
        else:
            out[i] = -1.0
    return out - cost_per_trade


@dataclass(frozen=True)
class Interval:
    estimate: float
    low: float
    high: float
    confidence: float
    method: str


def mean_return_interval(returns: np.ndarray, confidence: float = 0.95) -> Interval:
    """Intervalo t para la expectativa media. Supone independencia entre operaciones.

    Con dependencia temporal (solapamiento de etiquetas, agrupación de señales) este intervalo es
    demasiado estrecho; la Fase 4 usa bootstrap por bloques.
    """
    r = np.asarray(returns, float)
    if r.size < 2:
        raise ValueError("se necesitan al menos 2 operaciones")
    m = float(r.mean())
    se = float(r.std(ddof=1)) / math.sqrt(r.size)
    t = float(stats.t.ppf(0.5 + confidence / 2, df=r.size - 1))
    return Interval(m, m - t * se, m + t * se, confidence, "t-iid")


def win_rate_interval(
    wins: int, n: int, confidence: float = 0.95, method: str = "wilson"
) -> Interval:
    if not 0 <= wins <= n or n <= 0:
        raise ValueError("se requiere 0 <= wins <= n y n > 0")
    p = wins / n
    if method == "wilson":
        z = float(stats.norm.ppf(0.5 + confidence / 2))
        den = 1 + z * z / n
        center = (p + z * z / (2 * n)) / den
        half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
        return Interval(p, center - half, center + half, confidence, "wilson")
    if method == "clopper-pearson":
        a = 1 - confidence
        lo = 0.0 if wins == 0 else float(stats.beta.ppf(a / 2, wins, n - wins + 1))
        hi = 1.0 if wins == n else float(stats.beta.ppf(1 - a / 2, wins + 1, n - wins))
        return Interval(p, lo, hi, confidence, "clopper-pearson")
    raise ValueError(f"método desconocido: {method}")


def required_trades(
    p_breakeven: float, edge: float, alpha: float = 0.05, power: float = 0.80, n_tests: int = 1
) -> int:
    """Operaciones INDEPENDIENTES necesarias para detectar ``p = p_breakeven + edge``.

    Prueba binomial unilateral (aproximación normal) con corrección de Bonferroni para
    ``n_tests`` hipótesis evaluadas. Es un mínimo optimista: la dependencia temporal entre
    operaciones reduce el tamaño muestral efectivo.
    """
    if not 0 < p_breakeven < 1 or edge <= 0 or p_breakeven + edge >= 1:
        raise ValueError("parámetros fuera de rango")
    if n_tests < 1:
        raise ValueError("n_tests >= 1")
    a = alpha / n_tests
    za = float(stats.norm.ppf(1 - a))
    zb = float(stats.norm.ppf(power))
    p0, p1 = p_breakeven, p_breakeven + edge
    n = ((za * math.sqrt(p0 * (1 - p0)) + zb * math.sqrt(p1 * (1 - p1))) / edge) ** 2
    return math.ceil(n)


def probability_of_net_loss(n_trades: int, p_win: float, payout_net: float) -> float:
    """P(resultado neto < 0) tras ``n_trades`` operaciones independientes sin empates (exacta)."""
    if n_trades <= 0 or not 0 <= p_win <= 1 or payout_net <= 0:
        raise ValueError("parámetros fuera de rango")
    threshold = Fraction(n_trades) / (1 + Fraction(str(payout_net)))  # pérdida si wins < umbral
    max_losing_wins = math.ceil(threshold) - 1
    if max_losing_wins < 0:
        return 0.0
    return float(stats.binom.cdf(max_losing_wins, n_trades, p_win))


def most_likely_net_result(
    n_trades: int, p_win: float, payout_net: float, stake: float = 1.0
) -> float:
    """Resultado neto en la moda de la distribución binomial de victorias."""
    wins = math.floor((n_trades + 1) * p_win)
    wins = min(wins, n_trades)
    return stake * (wins * payout_net - (n_trades - wins))

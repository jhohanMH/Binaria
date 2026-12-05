"""Resultados económicos y estadísticos de contratos binarios simulados.

Por operación evaluable (importe 1): victoria +r, derrota −1, empate 0 (REFUND) o −1 (LOSS).
* Acierto (sin empates) = W/(W+L); acierto bruto = W/(W+L+T).
* EV_REFUND(r) = (W·r − L)/N ; EV_LOSS(r) = (W·r − L − T)/N ; N = W+L+T.
* Prueba principal: binomial EXACTA unilateral sobre las no empatadas, H0: p <= 1/(1+r).
  Como la binomial supone independencia, se calcula también un p unilateral con error típico
  robusto por conglomerados de DÍA (Wald, CR1). La regla de decisión usa el MAYOR de los dos
  (``p_one_sided_conservative``).
* IC de la EV y del acierto: bootstrap por DÍAS (conglomerados), para respetar la dependencia
  dentro del día.
* Máxima caída (drawdown) de la suma acumulada de resultados en orden temporal.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy import stats

from oracle.decision.expected_value import win_rate_interval

Outcomes = np.ndarray  # str: CALL_WIN / PUT_WIN / TIE / NOT_EVALUABLE
Directions = np.ndarray  # str: CALL / PUT


def classify(outcome: Outcomes, direction: Directions) -> np.ndarray:
    """+1 victoria, −1 derrota, 0 empate, NaN no evaluable."""
    o = np.asarray(outcome).astype(str)
    d = np.asarray(direction).astype(str)
    if o.shape != d.shape:
        raise ValueError("dimensiones distintas")
    if not np.isin(d, ["CALL", "PUT"]).all():
        raise ValueError("dirección inválida (ABSTAIN no es una operación)")
    win = ((d == "CALL") & (o == "CALL_WIN")) | ((d == "PUT") & (o == "PUT_WIN"))
    loss = ((d == "CALL") & (o == "PUT_WIN")) | ((d == "PUT") & (o == "CALL_WIN"))
    res = np.full(o.shape, np.nan)
    res[win] = 1.0
    res[loss] = -1.0
    res[o == "TIE"] = 0.0
    return res


def returns(cls_: np.ndarray, payout: float, tie_rule: str) -> np.ndarray:
    tie_ret = 0.0 if tie_rule == "REFUND" else -1.0
    out = np.where(cls_ == 1.0, payout, np.where(cls_ == -1.0, -1.0, tie_ret))
    return out[~np.isnan(cls_)]


def max_drawdown(r: np.ndarray) -> float:
    if r.size == 0:
        return 0.0
    eq = np.concatenate([[0.0], np.cumsum(r)])
    return float((np.maximum.accumulate(eq) - eq).max())


def holm(pvalues: dict[str, float]) -> dict[str, float]:
    """p-valores ajustados por Holm-Bonferroni (monótonos)."""
    items = sorted(pvalues.items(), key=lambda kv: kv[1])
    m = len(items)
    adj: dict[str, float] = {}
    running = 0.0
    for k, (name, p) in enumerate(items):
        running = max(running, min(1.0, (m - k) * p))
        adj[name] = running
    return adj


def exact_pvalue(wins: int, nontie: int, p0: float) -> float:
    if nontie == 0:
        return 1.0
    return float(stats.binom.sf(wins - 1, nontie, p0))


def cluster_robust_pvalue(cls_nontie: np.ndarray, day: np.ndarray, p0: float) -> float:
    """p unilateral (H1: p > p0) con error típico robusto por conglomerados de día (CR1).

    ``cls_nontie``: +1/−1 de operaciones no empatadas; ``day``: su día. Con p̂ = W/NT y
    e_d = W_d − p̂·NT_d: Var(p̂) = G/(G−1) · Σ_d e_d² / NT². Con menos de 2 días devuelve 1.
    """
    c = np.asarray(cls_nontie, dtype=float)
    d = np.asarray(day)
    if c.size == 0:
        return 1.0
    if not np.isin(c, [1.0, -1.0]).all():
        raise ValueError("solo operaciones no empatadas (+1/−1)")
    uniq, inv = np.unique(d, return_inverse=True)
    g = uniq.size
    if g < 2:
        return 1.0
    nt = float(c.size)
    p_hat = float((c == 1.0).sum()) / nt
    w_d = np.bincount(inv, weights=(c == 1.0).astype(float))
    n_d = np.bincount(inv)
    e = w_d - p_hat * n_d
    var = g / (g - 1) * float((e * e).sum()) / (nt * nt)
    if var <= 0.0:
        return 0.0 if p_hat > p0 else 1.0
    return float(stats.norm.sf((p_hat - p0) / np.sqrt(var)))


def mde_win_rate(nontie: int, p0: float, alpha: float, power: float = 0.8) -> float | None:
    """Menor acierto verdadero detectable con la prueba exacta (potencia >= power)."""
    if nontie < 10:
        return None
    k0 = stats.binom.ppf(1 - alpha, nontie, p0)
    for p1 in np.arange(p0, 0.999, 0.0005):
        if stats.binom.sf(k0, nontie, p1) >= power:
            return float(p1)
    return None


@dataclass(frozen=True)
class CellSpec:
    payouts: tuple[float, ...]
    primary_payout: float
    alpha_test: float
    bootstrap_reps: int
    seed: int


def summarize(cls_: np.ndarray, day: np.ndarray, spec: CellSpec) -> dict[str, Any]:
    """Resumen de una celda (operaciones en orden temporal; ``day`` = índice de día de cada una)."""
    ev_mask = ~np.isnan(cls_)
    c, dd = cls_[ev_mask], np.asarray(day)[ev_mask]
    w, lo, t = int((c == 1).sum()), int((c == -1).sum()), int((c == 0).sum())
    n, nt = w + lo + t, w + lo
    out: dict[str, Any] = {
        "trades": int(cls_.size),
        "evaluable": n,
        "not_evaluable": int((~ev_mask).sum()),
        "wins": w,
        "losses": lo,
        "ties": t,
    }
    if n == 0:
        return out
    wil = win_rate_interval(w, nt) if nt else None
    out.update(
        win_rate_nontie=w / nt if nt else None,
        win_rate_nontie_ci95_wilson=[wil.low, wil.high] if wil else None,
        win_rate_raw=w / n,
        tie_rate=t / n,
        breakeven_payout=(lo / w) if w else None,
        days_with_trades=int(np.unique(dd).size),
    )
    ev: dict[str, Any] = {}
    nontie_mask = (c == 1) | (c == -1)
    for r in spec.payouts:
        p0 = 1 / (1 + r)
        p_ex = exact_pvalue(w, nt, p0)
        p_cl = cluster_robust_pvalue(c[nontie_mask], dd[nontie_mask], p0)
        ev[f"{r:.2f}"] = {
            "ev_refund": (w * r - lo) / n,
            "ev_loss": (w * r - lo - t) / n,
            "p_exact_one_sided": p_ex,
            "p_cluster_day_one_sided": p_cl,
            "p_one_sided_conservative": max(p_ex, p_cl),
        }
    out["by_payout"] = ev
    out["max_drawdown_units_primary"] = max_drawdown(returns(cls_, spec.primary_payout, "REFUND"))
    out["max_drawdown_units_primary_tie_loss"] = max_drawdown(
        returns(cls_, spec.primary_payout, "LOSS")
    )
    out["mde_win_rate_primary"] = mde_win_rate(nt, 1 / (1 + spec.primary_payout), spec.alpha_test)
    if spec.bootstrap_reps > 0 and np.unique(dd).size >= 2:
        uniq, inv = np.unique(dd, return_inverse=True)
        wd = np.bincount(inv, weights=(c == 1).astype(float))
        ld = np.bincount(inv, weights=(c == -1).astype(float))
        td = np.bincount(inv, weights=(c == 0).astype(float))
        rng = np.random.default_rng(spec.seed)
        idx = rng.integers(0, uniq.size, size=(spec.bootstrap_reps, uniq.size))
        wb, lb, tb = wd[idx].sum(1), ld[idx].sum(1), td[idx].sum(1)
        nb = wb + lb + tb
        boot: dict[str, Any] = {}
        boot_loss: dict[str, Any] = {}
        for r in spec.payouts:
            evb = (wb * r - lb) / nb
            evl = (wb * r - lb - tb) / nb
            boot[f"{r:.2f}"] = [float(np.quantile(evb, 0.025)), float(np.quantile(evb, 0.975))]
            boot_loss[f"{r:.2f}"] = [
                float(np.quantile(evl, 0.025)),
                float(np.quantile(evl, 0.975)),
            ]
        wr = wb / np.where(wb + lb > 0, wb + lb, np.nan)
        out["ev_refund_ci95_day_bootstrap"] = boot
        out["ev_loss_ci95_day_bootstrap"] = boot_loss
        out["win_rate_nontie_ci95_day_bootstrap"] = [
            float(np.nanquantile(wr, 0.025)),
            float(np.nanquantile(wr, 0.975)),
        ]
    return out

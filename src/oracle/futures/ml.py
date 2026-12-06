"""H-029 — Modelo de aprendizaje automático (LightGBM) para el perpetuo, con walk-forward.

En cada pliegue [t0, t1):
1. Entrenamiento con las velas cuya etiqueta se conoce antes de ``t0 − embargo`` (la etiqueta de la
   vela ``i`` es el signo del rendimiento de ``o[i+1]`` a ``c[i+h]``).
2. Umbral τ elegido en una validación interna temporal (último 25 % del entrenamiento) por la t de
   la media neta de las operaciones simuladas; se predice con ese mismo modelo (75 % inicial).
3. Señal en el pliegue: LARGO si p ≥ τ, CORTO si p ≤ 1 − τ, FUERA en otro caso. Probabilidades
   calibradas por regresión isotónica ajustada en la validación interna.
Nada del pliegue de prueba interviene en el ajuste ni en el umbral.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from oracle.futures.lab import (
    HOUR,
    Costs,
    Panel,
    Trades,
    atr_rel,
    efficiency,
    lr,
    pct_rank,
    r1,
    roll_max,
    roll_min,
    roll_std,
    simulate,
    summarize,
    taker_imbalance,
    tstat,
    zscore,
)

MONTH = 720


def feature_matrix(p: Panel) -> tuple[np.ndarray, list[str]]:
    """Variables causales (valor en la vela i con datos ≤ cierre de i). NaN donde falta el dato."""
    r = r1(p)
    vol = roll_std(r, MONTH)
    cols: dict[str, np.ndarray] = {}
    for k in (1, 4, 24, 72, 168):
        cols[f"ret_{k}"] = lr(p.c, k) / (vol * np.sqrt(k))
    for k in (24, 72, 168):
        cols[f"er_{k}"] = efficiency(p, k)
    for k in (4, 24):
        cols[f"taker_{k}"] = zscore(taker_imbalance(p, k), MONTH)
    rv24 = roll_std(r, 24)
    cols["rv24_pct"] = pct_rank(rv24, MONTH)
    with np.errstate(invalid="ignore", divide="ignore"):
        cols["rv_ratio"] = rv24 / roll_std(r, 168)
    cols["atr24"] = atr_rel(p, 24)
    hi, lo = roll_max(p.h, 72), roll_min(p.l, 72)
    with np.errstate(invalid="ignore", divide="ignore"):
        cols["range_pos_72"] = (p.c - lo) / (hi - lo)
    cols["fund_z"] = zscore(p.fund_rate, MONTH * 3)
    cols["fund_level"] = p.fund_rate
    nan = np.full(p.size, np.nan)
    cols["prem_z"] = zscore(p.premium, 168) if p.premium is not None else nan
    if p.oi is not None:
        cols["oi_4"] = zscore(lr(p.oi, 4), MONTH)
        cols["oi_24"] = zscore(lr(p.oi, 24), MONTH)
    else:
        cols["oi_4"] = cols["oi_24"] = nan
    cols["ls_global_z"] = zscore(p.ls_global, MONTH) if p.ls_global is not None else nan
    cols["ls_top_z"] = zscore(p.ls_top_pos, MONTH) if p.ls_top_pos is not None else nan
    if p.ref_c is not None:
        rr = np.diff(np.log(p.ref_c), prepend=np.nan)
        rvol = roll_std(rr, MONTH)
        for k in (1, 4, 24):
            cols[f"ref_ret_{k}"] = lr(p.ref_c, k) / (rvol * np.sqrt(k))
    else:
        for k in (1, 4, 24):
            cols[f"ref_ret_{k}"] = nan
    hour = (p.t // HOUR) % 24
    dow = ((p.t // 86_400) + 3) % 7  # 0 = lunes
    cols["hour_sin"], cols["hour_cos"] = (
        np.sin(2 * np.pi * hour / 24),
        np.cos(2 * np.pi * hour / 24),
    )
    cols["dow_sin"], cols["dow_cos"] = np.sin(2 * np.pi * dow / 7), np.cos(2 * np.pi * dow / 7)
    names = list(cols)
    return np.column_stack([cols[n] for n in names]).astype(np.float32), names


def labels(p: Panel, h: int) -> np.ndarray:
    """1 si o[i+1] → c[i+h] sube, 0 si baja, NaN si no se puede calcular."""
    y = np.full(p.size, np.nan)
    if p.size > h + 1:
        fwd = np.log(p.c[h:] / p.o[1 : p.size - h + 1])
        y[: p.size - h] = (fwd[: p.size - h] > 0).astype(float)
        y[: p.size - h][~np.isfinite(fwd[: p.size - h])] = np.nan
    return y


@dataclass(frozen=True)
class GBMParams:
    n_estimators: int = 300
    learning_rate: float = 0.03
    num_leaves: int = 15
    min_child_samples: int = 200
    subsample: float = 0.8
    colsample_bytree: float = 0.8
    reg_lambda: float = 1.0
    seed: int = 20261206


def _fit(x: np.ndarray, y: np.ndarray, gp: GBMParams) -> Any:
    import lightgbm as lgb  # noqa: PLC0415

    m = lgb.LGBMClassifier(
        n_estimators=gp.n_estimators,
        learning_rate=gp.learning_rate,
        num_leaves=gp.num_leaves,
        min_child_samples=gp.min_child_samples,
        subsample=gp.subsample,
        subsample_freq=1,
        colsample_bytree=gp.colsample_bytree,
        reg_lambda=gp.reg_lambda,
        random_state=gp.seed,
        n_jobs=4,
        verbose=-1,
    )
    m.fit(x, y)
    return m


def _sides(prob: np.ndarray, tau: float) -> np.ndarray:
    s = np.zeros(prob.size)
    s[prob >= tau] = 1.0
    s[prob <= 1 - tau] = -1.0
    return s


def walk_forward_ml(
    p: Panel,
    folds: list[tuple[int, int]],
    h: int,
    *,
    taus: tuple[float, ...] = (0.55, 0.60, 0.65),
    embargo_s: int = 2 * 86_400,
    costs: Costs = Costs(),  # noqa: B008
    gp: GBMParams = GBMParams(),
    min_train: int = 2000,
) -> dict[str, Any]:
    from sklearn.isotonic import IsotonicRegression  # noqa: PLC0415

    x, names = feature_matrix(p)
    y = labels(p, h)
    known_at = p.t + (h + 1) * HOUR  # instante en que se conoce la etiqueta de la vela i
    oof_parts: list[Trades] = []
    picks: list[dict[str, Any]] = []
    importances = np.zeros(len(names))
    for t0, t1 in folds:
        tr_idx = np.flatnonzero((known_at <= t0 - embargo_s) & np.isfinite(y))
        if tr_idx.size < min_train:
            picks.append({"fold": [t0, t1], "tau": None, "train": int(tr_idx.size)})
            continue
        cut = tr_idx[int(tr_idx.size * 0.75)]
        fit_idx = tr_idx[(tr_idx < cut) & (known_at[tr_idx] <= p.t[cut] - embargo_s)]
        val_idx = tr_idx[tr_idx >= cut]
        m_in = _fit(x[fit_idx], y[fit_idx], gp)
        prob_val = m_in.predict_proba(x[val_idx])[:, 1]
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(
            prob_val, y[val_idx]
        )
        best_tau, best_t = None, -np.inf
        for tau in taus:
            side = np.zeros(p.size)
            side[val_idx] = _sides(iso.predict(prob_val), tau)
            trv = simulate(p, side, h, costs)
            if trv.n >= 20:
                tt = tstat(trv.net)
                if tt > best_t:
                    best_tau, best_t = tau, tt
        if best_tau is None:
            picks.append({"fold": [t0, t1], "tau": None, "train": int(tr_idx.size)})
            continue
        # Se predice con el MISMO modelo sobre el que se ajustaron la calibración y τ (auditoría D,
        # hallazgo 8): reentrenar con todo el entrenamiento dejaría τ y la isotónica descalibrados.
        model = m_in
        importances += model.feature_importances_
        te_idx = np.flatnonzero((p.t >= t0) & (p.t < t1))
        prob = iso.predict(model.predict_proba(x[te_idx])[:, 1])
        side = np.zeros(p.size)
        side[te_idx] = _sides(prob, best_tau)
        tr = simulate(p, side, h, costs)
        sel = (p.t[tr.entry_i] >= t0) & (p.t[tr.entry_i] < t1)
        part = tr.select(sel)
        oof_parts.append(part)
        picks.append(
            {
                "fold": [t0, t1],
                "tau": best_tau,
                "val_t": best_t,
                "train": int(tr_idx.size),
                "oof_trades": part.n,
                "oof_net": float(part.net.sum()),
            }
        )
    if oof_parts:
        oof = Trades(
            *(
                np.concatenate([getattr(q, f) for q in oof_parts])
                for f in ("entry_i", "exit_i", "side", "gross", "funding", "net", "stopped")
            )
        )
    else:
        oof = Trades(
            *(
                np.zeros(0, dtype=d)
                for d in (np.int64, np.int64, np.int64, float, float, float, bool)
            )
        )
    lo = int(np.searchsorted(p.t, folds[0][0]))
    hi = int(np.searchsorted(p.t, folds[-1][1]))
    summ = summarize(p, oof, lo, hi)
    summ["positive_folds"] = int(sum(1 for q in picks if q.get("oof_net", 0) > 0))
    summ["folds"] = len(folds)
    order = np.argsort(-importances)
    return {
        "family": f"H029_GBM_h{h}",
        "mechanism": "LightGBM: precio, flujo, funding, prima, OI, ratios, hora y BTC",
        "n_variants": len(taus),
        "picks": picks,
        "oof": summ,
        "top_features": [names[i] for i in order[:10]],
        "oof_trades_obj": oof,  # objeto Trades (no serializable): quitar antes de guardar en JSON
    }

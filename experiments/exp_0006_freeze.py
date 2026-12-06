"""EXP-0006 (paso 1) — Selección mecánica y congelamiento de candidatas a partir de EXP-0005.

Solo usa DEVELOPMENT (2022–2023). Regla de selección (docs/PREREGISTRATION_EXP-0006.md), igual para
todas las celdas estrategia × activo × horizonte, siempre sobre caminos WALK-FORWARD:
  (a) EV(0,80) OOF con límite inferior del IC 95 % (bootstrap por días) > 0, contrato MA0;
  (b) EV(0,80) OOF > 0 con el contrato L1 (DEC-027, latencia 1 s);
  (c) EV(0,80) > 0 en al menos 4 de los 6 pliegues trimestrales;
  (d) al menos 1.000 operaciones OOF.
Caminos walk-forward:
  - reglas: configuración elegida en cada pliegue con su entrenamiento (EXP-0005, parte rules);
  - modelos y meta-etiquetado: umbral τ elegido en cada pliegue con las operaciones OOF de los
    pliegues ANTERIORES (máximo límite inferior de Wilson, ≥ 300 no empatadas); primer pliegue con
    el τ predeclarado (0,56 modelos; 0,556 meta). Corrige el hallazgo 1 de la auditoría D2.
Parámetros finales: el mismo criterio sobre todo el periodo disponible (reglas: todo DEV; umbrales:
todos los pliegues OOF). Modelos finales reentrenados con todo DEV (70/15/15 temporal). Artefactos en
data/derived/models (no se publican: licencia); se publican SHA-256 y huellas de predicciones.

Uso: uv run python experiments/exp_0006_freeze.py
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exp_0005_discovery as X  # noqa: N812

from oracle.lab import features as F  # noqa: N812
from oracle.lab.artifacts import prediction_fingerprint, save
from oracle.lab.cv import FOLDS
from oracle.lab.evaluate import Market, classify_idx, full_summary, quick, select
from oracle.lab.models import Calibrated, FilteredHMM, Gbm, Logit, time_split
from oracle.lab.rules import Rule, all_rules
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = X.ROOT
RES = X.RES
OUT = ROOT / "experiments" / "candidates" / "EXP-0006_candidates.json"
MIN_OOF_TRADES = 1000
MIN_POS_FOLDS = 4
DEV_END = int(datetime(2024, 1, 1, tzinfo=UTC).timestamp())
MODEL_TAUS = X.TAUS
META_TAUS = (0.0, 0.54, 0.556, 0.57, 0.60)


def per_fold_ev(d: np.ndarray, m: Market, h: int) -> list[float]:
    out = []
    for fold in FOLDS:
        dd = np.where(fold.test_mask(m.signal_ts), d, 0).astype(np.int8)
        i = select(dd, m, h)
        out.append(float(quick(classify_idx(dd, m, h, i, "ma0")).get("ev", {}).get("0.80", np.nan)))
    return out


def path_summary(d: np.ndarray, m: Market, h: int) -> dict[str, Any]:
    i = select(d, m, h)
    c = classify_idx(d, m, h, i, "ma0")
    full = X._compact(full_summary(c, m.day[i], boot=1000, seed=X.SEED + h))
    i1 = select(d, m, h, "l1")
    return {
        "ma0": full,
        "l1": quick(classify_idx(d, m, h, i1, "l1")),
        "fold_ev": per_fold_ev(d, m, h),
    }


def criteria(s: dict[str, Any]) -> dict[str, bool]:
    ci = s["ma0"].get("ev_ci95_0.80") or [np.nan, np.nan]
    return {
        "a_ci_low_gt_0": bool(ci[0] > 0),
        "b_l1_ev_gt_0": bool(s["l1"].get("ev", {}).get("0.80", -1) > 0),
        "c_pos_folds_ge_4": int(sum(e > 0 for e in s["fold_ev"])) >= MIN_POS_FOLDS,
        "d_n_ge_1000": int(s["ma0"].get("evaluable") or 0) >= MIN_OOF_TRADES,
    }


def tau_direction(p: np.ndarray, tau: float, base: np.ndarray | None) -> np.ndarray:
    if base is None:
        return np.where(p >= tau, 1, np.where(p <= 1 - tau, -1, 0)).astype(np.int8)
    return np.where(np.isfinite(p) & (p >= tau), base, 0).astype(np.int8)


def tau_wfo(
    p: np.ndarray, base: np.ndarray | None, m: Market, h: int, taus: tuple[float, ...], tau0: float
) -> tuple[list[float], np.ndarray, float]:
    """τ por pliegue con las operaciones OOF anteriores; devuelve (τ por pliegue, camino, τ final)."""
    dirs = {t: tau_direction(p, t, base) for t in taus}
    trades = {}
    for t, d in dirs.items():
        i = select(d, m, h)
        trades[t] = (i, classify_idx(d, m, h, i, "ma0"))

    def best(limit: int | None) -> float | None:
        b, lcb = None, -1.0
        for t, (i, c) in trades.items():
            keep = m.signal_ts[i] >= FOLDS[0].test_start
            if limit is not None:
                keep &= m.signal_ts[i] + h < limit
            q = quick(c[keep])
            if (
                q.get("wins", 0) + q.get("losses", 0) >= X.MIN_TRAIN_NONTIE
                and q.get("wr_lcb", 0) > lcb
            ):
                b, lcb = t, q["wr_lcb"]
        return b

    chosen: list[float] = []
    path = np.zeros(m.signal_ts.size, dtype=np.int8)
    for k, fold in enumerate(FOLDS):
        t = tau0 if k == 0 else (best(fold.test_start) or tau0)
        chosen.append(t)
        tm = fold.test_mask(m.signal_ts)
        path[tm] = tau_direction(p, t, base)[tm]
    final = best(None) or tau0
    return chosen, path, final


def final_rule(
    group: list[Rule], f: pl.DataFrame, m: Market, h: int
) -> tuple[Rule, dict[str, Any]]:
    best, best_q = None, {"wr_lcb": -1.0}
    for r in group:
        d = r.direction(f)
        i = select(d, m, h)
        i = i[m.signal_ts[i] + h < DEV_END]
        q = quick(classify_idx(d, m, h, i, "ma0"))
        if (
            q.get("wins", 0) + q.get("losses", 0) >= X.MIN_TRAIN_NONTIE
            and q.get("wr_lcb", 0) > best_q["wr_lcb"]
        ):
            best, best_q = r, q
    if best is None:
        raise RuntimeError("ninguna configuración con muestra suficiente")
    return best, best_q


def asset_view(p_pooled: np.ndarray, P: dict[str, Any], k: int, n_rows: int) -> np.ndarray:
    own = P["owner"] == k
    out = np.full(n_rows, np.nan)
    out[P["row"][own]] = p_pooled[own]
    return out


def main() -> None:
    ws = Workspace.open(ROOT)
    fs = X.load(ws)
    cols = F.feature_columns(fs["BTCUSDT"])
    ms = {a: X.market(f) for a, f in fs.items()}
    P = X.pooled(fs, cols)
    rules_res = json.loads((RES / "EXP-0005_rules.json").read_text())["result"]["families"]
    by_key = {r.key: r for r in all_rules()}
    groups: dict[str, list[Rule]] = {}
    for r in all_rules():
        groups.setdefault(r.name, []).append(r)
    cands: list[dict[str, Any]] = []
    audit: list[dict[str, Any]] = []
    for name, assets in rules_res.items():
        for a, hs in assets.items():
            for h_s, cell in hs.items():
                h = int(h_s)
                m = ms[a]
                path = np.zeros(m.signal_ts.size, dtype=np.int8)
                for fold, ck in zip(FOLDS, cell["chosen_by_fold"], strict=True):
                    if ck:
                        tm = fold.test_mask(m.signal_ts)
                        path[tm] = by_key[ck].direction(fs[a])[tm]
                s = path_summary(path, m, h)
                crit = criteria(s)
                audit.append(
                    {
                        "kind": "rule",
                        "name": name,
                        "asset": a,
                        "horizon": h,
                        "chosen_by_fold": cell["chosen_by_fold"],
                        **s,
                        **crit,
                    }
                )
                if all(crit.values()):
                    r, q = final_rule(groups[name], fs[a], m, h)
                    cands.append(
                        {
                            "kind": "rule",
                            "family": r.family,
                            "rule": r.name,
                            "params": r.params,
                            "key": r.key,
                            "asset": a,
                            "horizon": h,
                            "dev_wfo": s,
                            "final_selection_all_dev": q,
                        }
                    )
        X.log("reglas evaluadas", name)
    for h in X.ML_HORIZONS:
        for name in ("LOGIT", "GBM", "TREE3", "ENS"):
            pp = np.load(X.OOF_DIR / f"oof_{name}_{h}.npy")
            for k, a in enumerate(X.ASSETS):
                m = ms[a]
                p = asset_view(pp, P, k, m.signal_ts.size)
                chosen, path, final = tau_wfo(p, None, m, h, MODEL_TAUS, X.PRIMARY_TAU)
                s = path_summary(path, m, h)
                crit = criteria(s)
                audit.append(
                    {
                        "kind": "model",
                        "name": name,
                        "asset": a,
                        "horizon": h,
                        "tau_by_fold": chosen,
                        "tau_final": final,
                        **s,
                        **crit,
                    }
                )
                if all(crit.values()) and name != "TREE3":
                    cands.append(
                        {
                            "kind": "model",
                            "model": name,
                            "asset": a,
                            "horizon": h,
                            "tau": final,
                            "tau_by_fold": chosen,
                            "dev_wfo": s,
                        }
                    )
        for kb in (5, 15):
            base_rule = next(
                r
                for r in all_rules()
                if r.name == "REV_Z" and r.params == {"k": float(kb), "theta": 2.0}
            )
            pp = np.load(X.OOF_DIR / f"oof_meta_REV_Z_k{kb}_{h}.npy")
            for k, a in enumerate(X.ASSETS):
                m = ms[a]
                p = asset_view(pp, P, k, m.signal_ts.size)
                base = base_rule.direction(fs[a])
                chosen, path, final = tau_wfo(p, base, m, h, META_TAUS, 0.556)
                s = path_summary(path, m, h)
                crit = criteria(s)
                audit.append(
                    {
                        "kind": "meta",
                        "name": base_rule.key,
                        "asset": a,
                        "horizon": h,
                        "tau_by_fold": chosen,
                        "tau_final": final,
                        **s,
                        **crit,
                    }
                )
                if all(crit.values()):
                    cands.append(
                        {
                            "kind": "meta",
                            "base": base_rule.key,
                            "base_params": base_rule.params,
                            "asset": a,
                            "horizon": h,
                            "tau": final,
                            "tau_by_fold": chosen,
                            "dev_wfo": s,
                        }
                    )
        X.log("modelos y meta evaluados", h)
    st, x, ok = P["st"], P["x"], P["ok"]
    rng = np.random.default_rng(X.SEED)
    artifacts: dict[str, Any] = {}
    needed = sorted({(c["model"], c["horizon"]) for c in cands if c["kind"] == "model"})
    needed_meta = sorted({(c["base"], c["horizon"]) for c in cands if c["kind"] == "meta"})
    probe = np.flatnonzero(ok)[:: max(int(ok.sum()) // 20_000, 1)][:20_000]
    for name, h in needed:
        y_str = np.concatenate(
            [fs[a].get_column(f"out_ma0_{h}").to_numpy().astype(str) for a in X.ASSETS]
        )
        y = (y_str == "CALL_WIN").astype(np.int8)
        tr = np.flatnonzero((st + h < DEV_END) & ok & np.isin(y_str, ["CALL_WIN", "PUT_WIN"]))
        tr = tr[np.argsort(st[tr], kind="stable")]
        s_fit, s_es, s_cal = time_split(tr.size)
        fit, es, cal = tr[s_fit], tr[s_es], tr[s_cal]
        models: dict[str, Calibrated] = {}
        if name in ("LOGIT", "ENS"):
            sub = np.sort(rng.choice(fit, size=min(X.LOGIT_MAX, fit.size), replace=False))
            models["LOGIT"] = Calibrated.fit(Logit.train(x[sub], y[sub]), x[cal], y[cal])
        if name in ("GBM", "ENS"):
            gfit = np.sort(rng.choice(fit, size=min(X.GBM_FIT_MAX, fit.size), replace=False))
            ges = np.sort(rng.choice(es, size=min(X.GBM_ES_MAX, es.size), replace=False))
            models["GBM"] = Calibrated.fit(
                Gbm.train(x[gfit], y[gfit], x[ges], y[ges]), x[cal], y[cal]
            )
        obj = {
            "kind": "model",
            "name": name,
            "horizon": h,
            "features": P["names"],
            "models": models,
        }
        path_, sha = save(obj, ROOT, f"EXP-0006_{name}_{h}")
        pr = np.mean([mm.predict(x[probe]) for mm in models.values()], axis=0)
        artifacts[f"{name}_{h}"] = {
            "file": str(path_.relative_to(ROOT)),
            "sha256": sha,
            "prediction_fingerprint": prediction_fingerprint(pr),
            "train_rows": int(tr.size),
        }
        X.log("congelado", name, h, sha[:12])
    for base_key, h in needed_meta:
        base_rule = next(r for r in all_rules() if r.key == base_key)
        dirs = np.concatenate([base_rule.direction(fs[a]) for a in X.ASSETS]).astype(np.int8)
        y_str = np.concatenate(
            [fs[a].get_column(f"out_ma0_{h}").to_numpy().astype(str) for a in X.ASSETS]
        )
        win = (((dirs > 0) & (y_str == "CALL_WIN")) | ((dirs < 0) & (y_str == "PUT_WIN"))).astype(
            np.int8
        )
        lab_ok = np.isin(y_str, ["CALL_WIN", "PUT_WIN"]) & (dirs != 0)
        tr = np.flatnonzero((st + h < DEV_END) & ok & lab_ok)
        tr = tr[np.argsort(st[tr], kind="stable")]
        s_fit, s_es, s_cal = time_split(tr.size)
        fit, es, cal = tr[s_fit], tr[s_es], tr[s_cal]
        g = Calibrated.fit(Gbm.train(x[fit], win[fit], x[es], win[es]), x[cal], win[cal])
        obj = {
            "kind": "meta",
            "base": base_key,
            "horizon": h,
            "features": P["names"],
            "models": {"GBM": g},
        }
        nm = f"EXP-0006_META_{base_rule.name}_k{int(base_rule.params['k'])}_{h}"
        path_, sha = save(obj, ROOT, nm)
        artifacts[f"META_{base_key}_{h}"] = {
            "file": str(path_.relative_to(ROOT)),
            "sha256": sha,
            "prediction_fingerprint": prediction_fingerprint(g.predict(x[probe])),
            "train_rows": int(tr.size),
        }
        X.log("congelado meta", base_key, h, sha[:12])
    hmm_art = {}
    end = int(datetime.fromisoformat(X.HMM_FIT_END).replace(tzinfo=UTC).timestamp())
    for a, f in fs.items():
        xx = f.select(
            ((pl.col("close") / pl.col("close").shift(1)).log() * 1e3).clip(-50, 50).fill_null(0.0),
            pl.col("v_15_60").fill_null(0.0).fill_nan(0.0),
        ).to_numpy()
        rows = (f.get_column("ts_open").dt.epoch("s") < end).to_numpy() & f.get_column(
            "feat_ok"
        ).to_numpy()
        path_, sha = save(FilteredHMM.fit(xx[rows]), ROOT, f"EXP-0006_HMM_{a}")
        hmm_art[a] = {"file": str(path_.relative_to(ROOT)), "sha256": sha}
    payload = {
        "experiment": "EXP-0006",
        "step": "freeze",
        "frozen_at": datetime.now(UTC).isoformat(),
        "code_version": code_version(ROOT),
        "selection_rule": "caminos walk-forward; a) IC95 inf EV(0,80) > 0 (MA0); b) EV(0,80) L1 > 0; c) EV > 0 en >= 4/6 pliegues; d) >= 1000 operaciones",
        "n_cells_examined": len(audit),
        "candidates": cands,
        "model_artifacts": artifacts,
        "hmm_artifacts": hmm_art,
        "selection_audit": audit,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, default=float), encoding="utf-8"
    )
    X.log("candidatas", len(cands), "de", len(audit), "celdas")


if __name__ == "__main__":
    main()

"""EXP-0005 — Descubrimiento en DEVELOPMENT (2022-01-01 … 2023-12-31) solamente.

Programa: docs/research/RESEARCH_PROGRAM.md. No carga 2024 ni la reserva de confirmación.
Todas las métricas de decisión son FUERA DE MUESTRA (walk-forward por trimestres 2022T3 … 2023T4,
embargo de 1 día). Cada configuración evaluada se anota en experiments/results/EXP-0005_trials.jsonl.

Partes:
1. Descriptiva (todo DEV): información mutua y P(sube) por deciles de cada variable.
2. Reglas por familia: rejillas fijas (oracle.lab.rules). Selección walk-forward por familia
   (máximo límite inferior de Wilson en el entrenamiento del pliegue) → operaciones OOF.
3. Modelos: logística, LightGBM, árbol de profundidad 3 y ENS = media de logística y LightGBM, con variables
   causales + HMM filtrado; calibración isotónica temporal; umbrales sobre p calibrada.
4. Meta-etiquetado: ¿qué eventos de reversión (REV_Z) tomar? LightGBM calibrado sobre los eventos.
Contrato primario MA0; robustez L1 (DEC-027, 1 s) para las configuraciones destacadas.

Uso: uv run python experiments/exp_0005_discovery.py
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
from scipy.stats import rankdata
from sklearn.feature_selection import mutual_info_classif

from oracle.lab import features as F  # noqa: N812
from oracle.lab.cv import FOLDS, fold_index
from oracle.lab.data import HORIZONS, lab_frame
from oracle.lab.evaluate import Market, classify_idx, full_summary, quick, select
from oracle.lab.models import Calibrated, FilteredHMM, Gbm, Logit, Tree3, time_split
from oracle.lab.rules import Rule, all_rules
from oracle.lab.trials import TrialLedger
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "experiments" / "results"
OOF_DIR = ROOT / "data" / "derived" / "lab"
ASSETS = ("BTCUSDT", "ETHUSDT")
TAUS = (0.52, 0.53, 0.54, 0.55, 0.56, 0.57, 0.58, 0.60)
# Presupuesto de cómputo (4 CPU): los modelos se entrenan para 300 y 900 s (a 60 s ninguna familia de
# reglas mostró ventaja estable) con submuestras temporales del tramo de ajuste.
ML_HORIZONS = (300, 900)
GBM_FIT_MAX, GBM_ES_MAX, LOGIT_MAX = 600_000, 200_000, 300_000
PRIMARY_TAU = 0.56
MIN_TRAIN_NONTIE = 300
SEED = 20261206
HMM_FIT_END = "2022-06-30"


def log(*a: Any) -> None:
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ------------------------------------------------------------------------------- datos
def load(ws: Workspace) -> dict[str, pl.DataFrame]:
    raw = {a: lab_frame(ws, ROOT, a, "DISCOVERY") for a in ASSETS}
    out = {}
    for a in ASSETS:
        other = raw["ETHUSDT" if a == "BTCUSDT" else "BTCUSDT"]
        f = F.build(raw[a], other)
        out[a] = add_hmm(f)
        log("variables", a, out[a].height, len(F.feature_columns(out[a])))
    return out


def add_hmm(f: pl.DataFrame) -> pl.DataFrame:
    """HMM de 3 estados sobre (retorno ×1e3, compresión v_15_60), ajustado SOLO con 2022T1–T2
    (anterior a todos los pliegues de prueba); probabilidades filtradas para todas las filas."""
    x = f.select(
        ((pl.col("close") / pl.col("close").shift(1)).log() * 1e3).clip(-50, 50).fill_null(0.0),
        pl.col("v_15_60").fill_null(0.0).fill_nan(0.0),
    ).to_numpy()
    end = int(datetime.fromisoformat(HMM_FIT_END).replace(tzinfo=UTC).timestamp())
    fit_rows = (f.get_column("ts_open").dt.epoch("s") < end).to_numpy()
    hmm = FilteredHMM.fit(x[fit_rows & f.get_column("feat_ok").to_numpy()])
    p = hmm.filter(x)
    return f.with_columns(
        pl.Series("hmm_p_lo", p[:, 0]),
        pl.Series("hmm_p_mid", p[:, 1]),
        pl.Series("hmm_p_hi", p[:, 2]),
    )


def market(f: pl.DataFrame) -> Market:
    st = (f.get_column("signal_ts").dt.epoch("s")).to_numpy().astype(np.int64)
    minute = (f.get_column("ts_open").dt.epoch("s") // 60).to_numpy().astype(np.int64)
    nxt = np.zeros(minute.size, dtype=bool)
    nxt[:-1] = minute[1:] == minute[:-1] + 1
    outcomes = {
        (k, h): f.get_column(f"out_{k}_{h}").to_numpy().astype(str)
        for k in ("ma0", "l1")
        for h in HORIZONS
    }
    return Market(st, nxt, outcomes, st // 86_400)


# ------------------------------------------------------------------------ evaluación común
def fold_stats(
    direction: np.ndarray, m: Market, h: int, contract: str = "ma0"
) -> tuple[np.ndarray, np.ndarray]:
    idx = select(direction, m, h, contract)
    return idx, classify_idx(direction, m, h, idx, contract)


def oof(idx: np.ndarray, cls_: np.ndarray, m: Market) -> tuple[np.ndarray, np.ndarray]:
    keep = fold_index(m.signal_ts[idx]) >= 0
    return idx[keep], cls_[keep]


# --------------------------------------------------------------------------- parte 1
def describe(fs: dict[str, pl.DataFrame], cols: list[str]) -> dict[str, Any]:
    res: dict[str, Any] = {}
    rng = np.random.default_rng(SEED)
    for a, f in fs.items():
        res[a] = {}
        for h in (300, 900):
            y = f.get_column(f"out_ma0_{h}").to_numpy().astype(str)
            ok = f.get_column("feat_ok").to_numpy() & np.isin(y, ["CALL_WIN", "PUT_WIN"])
            idx = np.flatnonzero(ok)
            up = (y[idx] == "CALL_WIN").astype(np.int8)
            x = f.select(cols).to_numpy().astype(np.float32)[idx]
            sub = rng.choice(idx.size, size=min(300_000, idx.size), replace=False)
            xs = np.where(np.isfinite(x[sub]), x[sub], np.nanmedian(x[sub], axis=0))
            mi = mutual_info_classif(xs, up[sub], random_state=SEED, n_neighbors=5)
            dec: dict[str, Any] = {}
            for j, c in enumerate(cols):
                dec[c] = {"up_rate_by_decile": decile_rates(x[:, j], up)}
            order = np.argsort(mi)[::-1]
            res[a][str(h)] = {
                "n": int(idx.size),
                "base_up_rate": float(up.mean()),
                "mi_top25": [(cols[i], round(float(mi[i]), 6)) for i in order[:25]],
                "decile_extremes_top25": sorted(
                    (
                        (c, d["up_rate_by_decile"][0], d["up_rate_by_decile"][-1])
                        for c, d in dec.items()
                        if d["up_rate_by_decile"]
                    ),
                    key=lambda t: -abs(t[1] - t[2]),
                )[:25],
            }
            log("descriptiva", a, h)
    return res


def decile_rates(v: np.ndarray, up: np.ndarray) -> list[float]:
    """P(sube) por deciles de RANGO (ordinal: sin deciles vacíos aunque haya empates)."""
    fin = np.isfinite(v)
    if fin.sum() < 10_000:
        return []
    # Rango medio: los empates comparten decil (sin deciles vacíos ni cortes arbitrarios).
    rk = rankdata(v[fin], method="average") - 1
    b = np.minimum((rk * 10 / fin.sum()).astype(np.int64), 9)
    rate = np.bincount(b, weights=up[fin], minlength=10) / np.bincount(b, minlength=10)
    return [round(float(r), 4) for r in rate]


# --------------------------------------------------------------------------- parte 2
def rules_part(
    fs: dict[str, pl.DataFrame], ms: dict[str, Market], ledger: TrialLedger
) -> dict[str, Any]:
    rules = all_rules()
    fams: dict[str, list[Rule]] = {}
    for r in rules:
        fams.setdefault(r.name, []).append(r)
    res: dict[str, Any] = {"n_configs": len(rules), "families": {}}
    for a, f in fs.items():
        m = ms[a]
        dirs = {r.key: r.direction(f) for r in rules}
        for h in HORIZONS:
            trades = {k: fold_stats(d, m, h) for k, d in dirs.items()}
            for r in rules:
                i, c = trades[r.key]
                _oi, oc = oof(i, c, m)
                ledger.log(
                    part="rules",
                    family=r.family,
                    rule=r.key,
                    asset=a,
                    horizon=h,
                    contract="ma0",
                    scope="OOF_2022Q3_2023Q4",
                    **quick(oc),
                )
            for name, group in fams.items():
                chosen: list[str | None] = []
                for fold in FOLDS:
                    best, best_lcb = None, -1.0
                    for r in group:
                        i, c = trades[r.key]
                        trn = m.signal_ts[i] + h < fold.train_end
                        q = quick(c[trn])
                        if (
                            q.get("wins", 0) + q.get("losses", 0) >= MIN_TRAIN_NONTIE
                            and q.get("wr_lcb", 0) > best_lcb
                        ):
                            best, best_lcb = r, q["wr_lcb"]
                    chosen.append(best.key if best else None)
                d_sel = np.zeros(m.signal_ts.size, dtype=np.int8)
                for fold, ck in zip(FOLDS, chosen, strict=True):
                    if ck:
                        tm = fold.test_mask(m.signal_ts)
                        d_sel[tm] = dirs[ck][tm]
                # Reselección sin solapes sobre la unión (las fronteras entre pliegues no se solapan).
                idx = select(d_sel, m, h, "ma0")
                cls_ = classify_idx(d_sel, m, h, idx, "ma0")
                summ = full_summary(cls_, m.day[idx], boot=1000, seed=SEED + h)
                # Robustez L1: mismas configuraciones elegidas, contrato DEC-027 latencia 1 s.
                i1 = select(d_sel, m, h, "l1")  # d_sel solo es distinto de 0 en los pliegues
                c1 = classify_idx(d_sel, m, h, i1, "l1")
                res["families"].setdefault(name, {}).setdefault(a, {})[str(h)] = {
                    "family": group[0].family,
                    "chosen_by_fold": chosen,
                    "ma0": _compact(summ),
                    "l1": quick(c1),
                }
                ledger.log(
                    part="rules_wfo",
                    family=group[0].family,
                    rule=name,
                    asset=a,
                    horizon=h,
                    contract="ma0",
                    scope="WFO_OOF",
                    **quick(cls_),
                )
            log("reglas", a, h)
    return res


def _compact(s: dict[str, Any]) -> dict[str, Any]:
    keep = (
        "evaluable",
        "wins",
        "losses",
        "ties",
        "win_rate_nontie",
        "win_rate_nontie_ci95_wilson",
        "breakeven_payout",
        "max_drawdown_units_primary",
        "days_with_trades",
    )
    out = {k: s.get(k) for k in keep}
    bp = s.get("by_payout", {})
    out["ev"] = {k: v["ev_refund"] for k, v in bp.items()}
    out["p_cons_0.80"] = bp.get("0.80", {}).get("p_one_sided_conservative")
    out["ev_ci95_0.80"] = s.get("ev_refund_ci95_day_bootstrap", {}).get("0.80")
    out["ev_ci95_0.85"] = s.get("ev_refund_ci95_day_bootstrap", {}).get("0.85")
    return out


# --------------------------------------------------------------------------- parte 3
def pooled(fs: dict[str, pl.DataFrame], cols: list[str]) -> dict[str, Any]:
    xs, owners, rows = [], [], []
    for k, a in enumerate(ASSETS):
        f = fs[a]
        x = f.select(cols).to_numpy().astype(np.float32)
        x = np.column_stack([x, np.full(x.shape[0], float(k), dtype=np.float32)])
        xs.append(x)
        owners.append(np.full(x.shape[0], k, dtype=np.int8))
        rows.append(np.arange(x.shape[0]))
    return {
        "x": np.vstack(xs),
        "owner": np.concatenate(owners),
        "row": np.concatenate(rows),
        "st": np.concatenate(
            [fs[a].get_column("signal_ts").dt.epoch("s").to_numpy() for a in ASSETS]
        ),
        "ok": np.concatenate([fs[a].get_column("feat_ok").to_numpy() for a in ASSETS]),
        "names": [*cols, "asset_eth"],
    }


def models_part(
    fs: dict[str, pl.DataFrame], ms: dict[str, Market], P: dict[str, Any], ledger: TrialLedger
) -> dict[str, Any]:
    x, st, ok = P["x"], P["st"], P["ok"]
    res: dict[str, Any] = {}
    imp_acc: dict[int, np.ndarray] = {}
    for h in ML_HORIZONS:
        y_str = np.concatenate(
            [fs[a].get_column(f"out_ma0_{h}").to_numpy().astype(str) for a in ASSETS]
        )
        lab_ok = np.isin(y_str, ["CALL_WIN", "PUT_WIN"])
        y = (y_str == "CALL_WIN").astype(np.int8)
        preds = {name: np.full(st.size, np.nan) for name in ("LOGIT", "GBM", "TREE3", "ENS")}
        trees: list[str] = []
        for fold in FOLDS:
            tr = np.flatnonzero(fold.train_mask(st, h) & ok & lab_ok)
            tr = tr[np.argsort(st[tr], kind="stable")]
            te = np.flatnonzero(fold.test_mask(st) & ok)
            s_fit, s_es, s_cal = time_split(tr.size)
            fit, es, cal = tr[s_fit], tr[s_es], tr[s_cal]
            rng = np.random.default_rng(SEED)
            sub = np.sort(rng.choice(fit, size=min(LOGIT_MAX, fit.size), replace=False))
            lg = Calibrated.fit(Logit.train(x[sub], y[sub]), x[cal], y[cal])
            gfit = np.sort(rng.choice(fit, size=min(GBM_FIT_MAX, fit.size), replace=False))
            ges = np.sort(rng.choice(es, size=min(GBM_ES_MAX, es.size), replace=False))
            gb_base = Gbm.train(x[gfit], y[gfit], x[ges], y[ges])
            gb = Calibrated.fit(gb_base, x[cal], y[cal])
            t3_base = Tree3.train(x[fit], y[fit])
            t3 = Calibrated.fit(t3_base, x[cal], y[cal])
            preds["LOGIT"][te] = lg.predict(x[te])
            preds["GBM"][te] = gb.predict(x[te])
            preds["TREE3"][te] = t3.predict(x[te])
            preds["ENS"][te] = (preds["LOGIT"][te] + preds["GBM"][te]) / 2
            imp_acc[h] = imp_acc.get(h, 0) + gb_base.importance() / max(
                gb_base.importance().sum(), 1e-12
            )
            trees.append(t3_base.rules_text(P["names"]))
            log("modelos", h, fold.name, "gbm_iter", gb_base.best_iter, "n_train", tr.size)
        hres: dict[str, Any] = {"trees_last_fold": trees[-1]}
        for name, p in preds.items():
            hres[name] = {"calibration": calibration(p, y, lab_ok), "by_tau": {}}
            for tau in TAUS:
                for k, a in enumerate(ASSETS):
                    own = P["owner"] == k
                    pa = np.full(ms[a].signal_ts.size, np.nan)
                    pa[P["row"][own]] = p[own]
                    d = np.where(pa >= tau, 1, np.where(pa <= 1 - tau, -1, 0)).astype(np.int8)
                    i, c = fold_stats(d, ms[a], h)
                    q = quick(c)
                    ledger.log(
                        part="models",
                        model=name,
                        tau=tau,
                        asset=a,
                        horizon=h,
                        contract="ma0",
                        scope="OOF_2022Q3_2023Q4",
                        **q,
                    )
                    cell: dict[str, Any] = {"ma0": q}
                    if tau == PRIMARY_TAU or (
                        q.get("n", 0) >= 300 and q.get("ev", {}).get("0.80", -1) > 0
                    ):
                        cell["ma0_full"] = _compact(
                            full_summary(c, ms[a].day[i], boot=1000, seed=SEED)
                        )
                        i1 = select(d, ms[a], h, "l1")
                        cell["l1"] = quick(classify_idx(d, ms[a], h, i1, "l1"))
                    hres[name]["by_tau"].setdefault(f"{tau:.2f}", {})[a] = cell
            np.save(OOF_DIR / f"oof_{name}_{h}.npy", p)
        res[str(h)] = hres
    names = P["names"]
    res["gbm_importance_top30"] = {
        str(h): sorted(
            ((names[j], float(v / len(FOLDS))) for j, v in enumerate(imp)), key=lambda t: -t[1]
        )[:30]
        for h, imp in imp_acc.items()
    }
    return res


def calibration(p: np.ndarray, y: np.ndarray, lab_ok: np.ndarray) -> list[tuple[float, float, int]]:
    ok = np.isfinite(p) & lab_ok
    if ok.sum() == 0:
        return []
    q = np.quantile(p[ok], np.linspace(0, 1, 11))
    b = np.clip(np.searchsorted(q, p[ok], "right") - 1, 0, 9)
    out = []
    for k in range(10):
        s = b == k
        if s.any():
            out.append(
                (round(float(p[ok][s].mean()), 4), round(float(y[ok][s].mean()), 4), int(s.sum()))
            )
    return out


# --------------------------------------------------------------------------- parte 4
def meta_part(
    fs: dict[str, pl.DataFrame], ms: dict[str, Market], P: dict[str, Any], ledger: TrialLedger
) -> dict[str, Any]:
    res: dict[str, Any] = {}
    bases = [r for r in all_rules() if r.name == "REV_Z" and r.params["theta"] == 2.0]
    for base in bases:
        dirs = np.concatenate([base.direction(fs[a]) for a in ASSETS]).astype(np.int8)
        for h in (300, 900):
            y_str = np.concatenate(
                [fs[a].get_column(f"out_ma0_{h}").to_numpy().astype(str) for a in ASSETS]
            )
            win = ((dirs > 0) & (y_str == "CALL_WIN")) | ((dirs < 0) & (y_str == "PUT_WIN"))
            lab_ok = np.isin(y_str, ["CALL_WIN", "PUT_WIN"]) & (dirs != 0)
            p = np.full(dirs.size, np.nan)
            for fold in FOLDS:
                tr = np.flatnonzero(fold.train_mask(P["st"], h) & P["ok"] & lab_ok)
                tr = tr[np.argsort(P["st"][tr], kind="stable")]
                te = np.flatnonzero(fold.test_mask(P["st"]) & P["ok"] & (dirs != 0))
                s_fit, s_es, s_cal = time_split(tr.size)
                fit, es, cal = tr[s_fit], tr[s_es], tr[s_cal]
                yy = win.astype(np.int8)
                g = Calibrated.fit(
                    Gbm.train(P["x"][fit], yy[fit], P["x"][es], yy[es]), P["x"][cal], yy[cal]
                )
                p[te] = g.predict(P["x"][te])
            key = f"{base.key}_{h}"
            np.save(OOF_DIR / f"oof_meta_{base.name}_k{int(base.params['k'])}_{h}.npy", p)
            res[key] = {}
            for tau in (0.0, 0.54, 0.556, 0.57, 0.60):
                for k, a in enumerate(ASSETS):
                    own = P["owner"] == k
                    pa = np.full(ms[a].signal_ts.size, np.nan)
                    pa[P["row"][own]] = p[own]
                    da = dirs[own]
                    d = (
                        np.where(np.isfinite(pa) & (pa >= tau), da, 0).astype(np.int8)
                        if tau > 0
                        else np.where(np.isfinite(pa), da, 0).astype(np.int8)
                    )
                    _i, c = fold_stats(d, ms[a], h)
                    q = quick(c)
                    ledger.log(
                        part="meta",
                        base=base.key,
                        tau=tau,
                        asset=a,
                        horizon=h,
                        contract="ma0",
                        scope="OOF_2022Q3_2023Q4",
                        **q,
                    )
                    cell: dict[str, Any] = {"ma0": q}
                    if q.get("n", 0) >= 200:
                        i1 = select(d, ms[a], h, "l1")
                        cell["l1"] = quick(classify_idx(d, ms[a], h, i1, "l1"))
                    res[key].setdefault(f"{tau:.3f}", {})[a] = cell
            log("meta", key)
    return res


# ------------------------------------------------------------------------------- main
def main(parts: list[str]) -> None:
    started = code_version(ROOT)
    t0 = datetime.now(UTC)
    ws = Workspace.open(ROOT)
    ledger = TrialLedger(RES / "EXP-0005_trials.jsonl", f"EXP-0005@{t0.isoformat()}")
    fs = load(ws)
    cols = F.feature_columns(fs["BTCUSDT"])
    if cols != F.feature_columns(fs["ETHUSDT"]):
        raise RuntimeError("columnas de variables distintas entre activos")
    ms = {a: market(f) for a, f in fs.items()}
    head = {
        "experiment": "EXP-0005",
        "scope": "DEVELOPMENT 2022-01-01..2023-12-31 (descubrimiento; sin 2024 ni reserva)",
        "code_version": started,
        "n_features": len(cols),
        "features": cols,
        "folds": [f.name for f in FOLDS],
    }
    P = pooled(fs, cols) if {"models", "meta"} & set(parts) else {}
    for part in parts:
        t = datetime.now(UTC)
        if part == "describe":
            out = describe(fs, cols)
        elif part == "rules":
            out = rules_part(fs, ms, ledger)
        elif part == "models":
            out = models_part(fs, ms, P, ledger)
        elif part == "meta":
            out = meta_part(fs, ms, P, ledger)
        else:
            raise SystemExit(f"parte desconocida: {part}")
        payload = {
            **head,
            "part": part,
            "started_at": t.isoformat(),
            "finished_at": datetime.now(UTC).isoformat(),
            "trials_logged_total": ledger.count,
            "result": out,
        }
        (RES / f"EXP-0005_{part}.json").write_text(
            json.dumps(payload, indent=1, ensure_ascii=False, default=float), encoding="utf-8"
        )
        log("parte", part, "terminada; ensayos totales:", ledger.count)


if __name__ == "__main__":
    import sys

    main(sys.argv[1:] or ["describe", "rules", "models", "meta"])

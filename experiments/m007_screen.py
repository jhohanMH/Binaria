"""M007 — Cribado oficial en DEV y selección (prerregistro docs/research/PREREGISTRATION_M007.md §5).

Fases (cada una se ejecuta UNA vez y su resultado se publica antes de la siguiente):
  --phase dev  → panel SOLO DEV [2022-01-01, 2024-01-01); walk-forward por familia con 6 pliegues
                 trimestrales (2022-Q3…2023-Q4); PBO por familia; DSR con todas las variantes.
                 Escribe experiments/results/M007_dev_screen.json.
  --phase sel  → panel DEV+SELECCIÓN [2022-01-01, 2025-02-01), SOLO para las familias que pasaron
                 DEV; pliegues 2024-01-08…2025-01-31; Holm, PBO (DEV+SEL), DSR, beta, placebo.
                 Escribe experiments/results/M007_selection.json.
Toda variante evaluada queda registrada con su resumen. El PnL diario de cada variante se guarda en
data/derived/m007/ (local) para no recalcular.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m007_common as cm

from oracle.futures.multi import (
    DAY,
    MultiPanel,
    PortfolioCosts,
    daily,
    decision_grid,
    deflated_sharpe,
    holm,
    pbo_cscv,
    quarterly_folds,
    simulate_portfolio,
    summary,
    walk_forward,
)
from oracle.futures.multi_families import BENCHMARKS, FAMILIES, MFamily
from oracle.storage.datasets import code_version

ROOT = cm.ROOT
COSTS = PortfolioCosts()
BAND = 0.25
SWITCH_COST = 2 * (COSTS.fee + COSTS.slippage)  # cambio de variante entre pliegues: rotación total
DEV_FOLDS = ("2022-07-01", cm.DEV_END)
SEL_FOLDS = (cm.SEL_START, cm.SEL_END)


def families() -> list[MFamily]:
    fams = list(FAMILIES)
    try:  # familias añadidas por la adenda (especialistas), si existen
        from oracle.futures.multi_families_extra import EXTRA  # noqa: PLC0415

        fams += list(EXTRA)
    except ImportError:
        pass
    return fams


def pval(p: Any) -> float:
    """p del bootstrap; solo un p ausente o no finito cuenta como 1 (auditoría M007, hallazgo 2)."""
    return float(p) if p is not None and np.isfinite(p) else 1.0


def run_variant(
    mp: MultiPanel,
    fam: MFamily,
    kw: dict[str, float],
    r: int,
    lo: str,
    hi: str,
    perm: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """PnL diario de una variante (desde su primera posición; sin días sin datos). ``perm``:
    placebo que aplica los pesos de cada activo a otro activo fijo durante todo el periodo."""
    tag = json.dumps(
        [
            fam.name,
            kw,
            r,
            mp.meta.get("start"),
            mp.meta.get("end"),
            mp.symbols,
            lo,
            hi,
            COSTS.__dict__,
            BAND,
            cm.code_hash(),
            None if perm is None else perm.tolist(),
        ]
    )
    key = hashlib.sha256(tag.encode()).hexdigest()[:20]
    path = cm.CACHE / "variants" / f"{key}.npz"
    if path.exists():
        z = np.load(path)
        stats = json.loads(str(z["stats"]))
        return np.asarray(z["x"]), np.asarray(z["days"]), stats
    dec = decision_grid(mp, r, start=cm.ts(lo))
    w = fam.fn(mp, dec, kw)
    if perm is not None:
        w = w[:, perm]
    run = simulate_portfolio(mp, dec, w, COSTS, band=BAND, tick=cm.tick_array(mp.symbols))
    x, days = daily(run, cm.ts(lo), cm.ts(hi), from_active=True)
    stats = {
        "turnover_per_day": float(run.turnover.sum() / max(days.size, 1)),
        "avg_gross": float(run.gross.mean()) if run.gross.size else 0.0,
        "avg_positions": float(run.npos.mean()) if run.npos.size else 0.0,
        "fees_total": float(run.fees.sum()),
        "funding_total": float(run.funding.sum()),
        "price_total": float(run.price.sum()),
        "delist_closes": run.delist_closes,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, x=x, days=days, stats=np.array(json.dumps(stats)))
    return x, days, stats


def charge_switches(wf: dict[str, Any]) -> np.ndarray:
    """Cobra una rotación completa el primer día de cada pliegue en que cambia la variante
    (auditoría M007, hallazgo menor: el cambio de cartera entre pliegues tiene coste)."""
    oof = np.array(wf["oof"], dtype=float)
    days = wf["oof_days"]
    prev = None
    for pk in wf["picks"]:
        if prev is not None and pk["variant"] != prev:
            idx = np.flatnonzero(days >= pk["fold"][0] // DAY)
            if idx.size:
                oof[idx[0]] -= SWITCH_COST
        prev = pk["variant"]
    wf["switches"] = sum(
        1
        for a, b in zip(wf["picks"], wf["picks"][1:], strict=False)
        if a["variant"] != b["variant"]
    )
    return oof


def market_daily(mp: MultiPanel, lo: str, hi: str) -> tuple[np.ndarray, np.ndarray]:
    b = BENCHMARKS[0]
    x, d, _ = run_variant(mp, b, {}, 24, lo, hi)
    return x, d


def beta(x: np.ndarray, days: np.ndarray, mx: np.ndarray, mdays: np.ndarray) -> float:
    idx = np.searchsorted(mdays, days)
    ok = (idx < mdays.size) & (mdays[np.minimum(idx, mdays.size - 1)] == days)
    if ok.sum() < 30:
        return float("nan")
    m = mx[idx[ok]]
    v = float(np.var(m, ddof=1))
    return float(np.cov(x[ok], m, ddof=1)[0, 1] / v) if v > 0 else float("nan")


def evaluate(
    mp: MultiPanel,
    fams: list[MFamily],
    lo: str,
    hi: str,
    fold_range: tuple[str, str],
    n_trials: int,
) -> dict[str, Any]:
    folds = quarterly_folds(*fold_range)
    mx, mdays = market_daily(mp, lo, hi)
    out: dict[str, Any] = {"families": {}, "variants": {}}
    all_sr = []
    for fam in fams:
        series = {}
        for key, kw, r in fam.variants():
            x, days, st = run_variant(mp, fam, kw, r, lo, hi)
            series[key] = (x, days)
            s = summary(x)
            out["variants"][key] = {
                "family": fam.name,
                "mean_bps_day": s.get("mean_bps_day"),
                "sharpe_ann": s.get("sharpe_ann"),
                **st,
            }
            if x.size > 2 and x.std() > 0:
                all_sr.append(float(x.mean() / x.std(ddof=1)))
        wf = walk_forward(series, folds, cm.ts(cm.DEV_START), embargo_days=2, min_train_days=90)
        oof = charge_switches(wf)
        s = summary(oof)
        all_days = sorted({int(d) for _, (_, dd) in series.items() for d in dd})
        mat = np.full((len(all_days), len(series)), 0.0)
        pos = {d: i for i, d in enumerate(all_days)}
        for j, (x, dd) in enumerate(series.values()):
            for v, d in zip(x, dd, strict=True):
                mat[pos[int(d)], j] = v
        out["families"][fam.name] = {
            "mechanism": fam.mechanism,
            "n_variants": len(series),
            "picks": wf["picks"],
            "oof": s,
            "positive_folds": wf["positive_folds"],
            "switches": wf.get("switches", 0),
            "folds": wf["folds"],
            "pbo": pbo_cscv(mat) if len(series) > 1 else {"pbo": float("nan")},
            "beta_to_market": beta(oof, wf["oof_days"], mx, mdays) if oof.size else None,
            "_oof": oof,
            "_oof_days": wf["oof_days"],
        }
    var_sr = float(np.var(all_sr, ddof=1)) if len(all_sr) > 1 else 0.0
    for f in out["families"].values():
        f["dsr"] = deflated_sharpe(f["_oof"], n_trials, var_sr) if f["_oof"].size > 2 else None
    out["market_benchmark"] = summary(mx)
    out["var_daily_sharpe_trials"] = var_sr
    return out


def strip(d: dict[str, Any]) -> dict[str, Any]:
    for f in d["families"].values():
        f.pop("_oof", None)
        f.pop("_oof_days", None)
    return d


def phase_dev() -> None:
    mp = cm.load_panel(end=cm.DEV_END)
    fams = families()
    n_trials = sum(len(f.variants()) for f in fams)
    res = evaluate(mp, fams, cm.DEV_START, cm.DEV_END, DEV_FOLDS, n_trials)
    for f in res["families"].values():
        s = f["oof"]
        f["passes_dev"] = bool(
            s.get("mean_bps_day") is not None
            and s["mean_bps_day"] > 0
            and pval(s.get("p_mean_le_0")) < 0.10
            and f["positive_folds"] >= 4
        )
    res["panel"] = cm.describe_panel(mp)
    res["n_trials"] = n_trials
    res["rule"] = "media OOF > 0, p < 0,10 (bloques 7 d) y ≥ 4/6 pliegues positivos"
    res["code_version"] = code_version(ROOT)
    res["written_at"] = datetime.now(UTC).isoformat()
    out = cm.RES / "M007_dev_screen.json"
    out.write_text(json.dumps(strip(res), indent=1, default=float) + "\n", encoding="utf-8")
    for name, f in res["families"].items():
        s = f["oof"]
        print(
            f"{name:16s} OOF {s.get('mean_bps_day') or 0:7.2f} pb/día  p={s.get('p_mean_le_0')}"
            f"  pliegues {f['positive_folds']}/{f['folds']}  PBO={f['pbo'].get('pbo'):.2f}"
            f"  pasa={f['passes_dev']}"
        )


def placebo(
    mp: MultiPanel, fam: MFamily, lo: str, hi: str, fold_range: tuple[str, str], reps: int = 50
) -> dict[str, Any]:
    """Placebo con la MISMA rotación: cada repetición aplica todos los pesos de cada activo a otro
    activo fijo (permutación aleatoria constante en el tiempo) y repite el walk-forward de la
    familia. Se compara la media OOF real con la distribución (auditoría M007, hallazgo 1)."""
    folds = quarterly_folds(*fold_range)
    rng = np.random.default_rng(20261206)
    means = []
    for _ in range(reps):
        perm = rng.permutation(mp.N)
        series = {}
        for key, kw, r in fam.variants():
            x, d, _ = run_variant(mp, fam, kw, r, lo, hi, perm=perm)
            series[key] = (x, d)
        wf = walk_forward(series, folds, cm.ts(cm.DEV_START), embargo_days=2, min_train_days=90)
        oof = charge_switches(wf)
        if oof.size:
            means.append(float(oof.mean()))
    arr = np.asarray(means)
    return {
        "placebo_median_bps_day": float(np.median(arr) * 1e4) if arr.size else float("nan"),
        "placebo_p95_bps_day": float(np.quantile(arr, 0.95) * 1e4) if arr.size else float("nan"),
        "reps": int(arr.size),
        "_means": arr.tolist(),
    }


def phase_sel() -> None:
    dev = json.loads((cm.RES / "M007_dev_screen.json").read_text())
    passing = [n for n, f in dev["families"].items() if f["passes_dev"]]
    fams = [f for f in families() if f.name in passing]
    out: dict[str, Any] = {"passing_dev": passing, "code_version": code_version(ROOT)}
    if not fams:
        out["result"] = "ninguna familia pasó DEV: no hay selección"
        (cm.RES / "M007_selection.json").write_text(json.dumps(out, indent=1) + "\n")
        print(out["result"])
        return
    mp = cm.load_panel(end=cm.SEL_END)
    res = evaluate(mp, fams, cm.DEV_START, cm.SEL_END, SEL_FOLDS, int(dev["n_trials"]))
    pv = {n: pval(f["oof"].get("p_mean_le_0")) for n, f in res["families"].items()}
    adj = holm(pv)
    cutoff_day = cm.ts(cm.SEL_END) // DAY - 2
    for n, f in res["families"].items():
        s = f["oof"]
        f["p_holm"] = adj[n]
        f["passes_sel"] = bool(
            (s.get("mean_bps_day") or 0) > 0
            and adj[n] < 0.05
            and (f["pbo"].get("pbo") if np.isfinite(f["pbo"].get("pbo", np.nan)) else 1.0) <= 0.5
        )
        fam = next(x for x in fams if x.name == n)
        best, best_t = None, -np.inf
        for key, kw, r in fam.variants():
            x, days, _ = run_variant(mp, fam, kw, r, cm.DEV_START, cm.SEL_END)
            m = days < cutoff_day
            from oracle.futures.lab import tstat  # noqa: PLC0415

            t = tstat(x[m])
            if np.isfinite(t) and t > best_t:
                best, best_t = (key, kw, r), t
        f["freeze_pick"] = (
            {"variant": best[0], "params": best[1], "rebalance_h": best[2], "train_t": best_t}
            if best
            else None
        )
        pl = placebo(mp, fam, cm.DEV_START, cm.SEL_END, SEL_FOLDS)
        real = f["oof"].get("mean_bps_day")
        means = np.asarray(pl.pop("_means")) * 1e4
        pl["strategy_oof_mean_bps_day"] = real
        pl["percentile"] = float((means < real).mean()) if means.size and real is not None else None
        f["placebo"] = pl
    ranked = sorted(
        res["families"].items(), key=lambda kv: kv[1]["oof"].get("t") or -np.inf, reverse=True
    )
    principal = next((n for n, f in ranked if f["passes_sel"]), None)
    oofs = {n: (f["_oof"], f["_oof_days"]) for n, f in res["families"].items()}
    alt = None
    if principal:
        px, pd_ = oofs[principal]
        for n, f in ranked:
            if n == principal or not f["passes_sel"]:
                continue
            x, d = oofs[n]
            common, ia, ib = np.intersect1d(pd_, d, return_indices=True)
            if common.size > 30 and abs(np.corrcoef(px[ia], x[ib])[0, 1]) < 0.3:
                alt = n
                break
    best_candidate = None
    if principal is None:
        cand = [(n, f) for n, f in ranked if (f["oof"].get("mean_bps_day") or 0) > 0]
        best_candidate = cand[0][0] if cand else None
    out.update(strip(res))
    out["principal"] = principal
    out["alternative"] = alt
    out["best_candidate_if_none"] = best_candidate
    out["rule"] = "media OOF > 0, Holm < 0,05 entre las que pasaron DEV y PBO ≤ 0,5"
    out["written_at"] = datetime.now(UTC).isoformat()
    (cm.RES / "M007_selection.json").write_text(
        json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8"
    )
    for n, f in res["families"].items():
        s = f["oof"]
        print(
            f"{n:16s} SEL {s.get('mean_bps_day') or 0:7.2f} pb/día  p={s.get('p_mean_le_0')}"
            f"  Holm={f['p_holm']:.3f}  PBO={f['pbo'].get('pbo')}  pasa={f['passes_sel']}"
        )
    print("PRINCIPAL:", principal, "ALTERNATIVA:", alt, "MEJOR CANDIDATA:", best_candidate)


R2_FOLDS = ("2022-07-01", cm.SEL_END)


def phase_r2() -> None:
    """Ronda 2 (docs/research/PREREGISTRATION_M007_R2.md): walk-forward de las 14 familias sobre
    DEV + SELECCIÓN (11 pliegues 2022-07…2025-01). Elegible: media > 0, PBO ≤ 0,5 y ≥ 6/11
    pliegues positivos; pasa con Holm < 0,05 entre las elegibles."""
    mp = cm.load_panel(end=cm.SEL_END)
    fams = families()
    n_trials = sum(len(f.variants()) for f in fams)
    res = evaluate(mp, fams, cm.DEV_START, cm.SEL_END, R2_FOLDS, n_trials)
    cutoff_day = cm.ts(cm.SEL_END) // DAY - 2
    elig: dict[str, float] = {}
    for n, f in res["families"].items():
        s = f["oof"]
        pbo = f["pbo"].get("pbo")
        f["eligible_r2"] = bool(
            (s.get("mean_bps_day") or 0) > 0
            and pbo is not None
            and np.isfinite(pbo)
            and pbo <= 0.5
            and f["positive_folds"] >= 6
        )
        if f["eligible_r2"]:
            elig[n] = pval(s.get("p_mean_le_0"))
    adj = holm(elig) if elig else {}
    from oracle.futures.lab import tstat  # noqa: PLC0415

    for n, f in res["families"].items():
        f["p_holm_r2"] = adj.get(n)
        f["passes_r2"] = bool(f["eligible_r2"] and adj.get(n, 1.0) < 0.05)
        fam = next(x for x in fams if x.name == n)
        best, best_t = None, -np.inf
        for key, kw, r in fam.variants():
            x, days, _ = run_variant(mp, fam, kw, r, cm.DEV_START, cm.SEL_END)
            m = days < cutoff_day
            t = tstat(x[m]) if m.sum() > 2 else float("nan")
            if np.isfinite(t) and t > best_t:
                best, best_t = (key, kw, r), t
        f["freeze_pick"] = (
            {"variant": best[0], "params": best[1], "rebalance_h": best[2], "train_t": best_t}
            if best
            else None
        )
    ranked = sorted(
        res["families"].items(), key=lambda kv: kv[1]["oof"].get("t") or -np.inf, reverse=True
    )
    principal = next((n for n, f in ranked if f["passes_r2"]), None)
    oofs = {n: (f["_oof"], f["_oof_days"]) for n, f in res["families"].items()}
    alt = None
    if principal:
        px, pd_ = oofs[principal]
        for n, f in ranked:
            if n == principal or not f["passes_r2"]:
                continue
            x, d = oofs[n]
            common, ia, ib = np.intersect1d(pd_, d, return_indices=True)
            if common.size > 30 and abs(np.corrcoef(px[ia], x[ib])[0, 1]) < 0.3:
                alt = n
                break
    best_candidate = None
    if principal is None:
        best_candidate = next((n for n, f in ranked if f["eligible_r2"]), None)
    observation = next(
        (n for n, f in ranked if (f["oof"].get("mean_bps_day") or 0) > 0), ranked[0][0]
    )
    for n in {principal, alt, best_candidate} - {None}:
        fam = next(x for x in fams if x.name == n)
        pl = placebo(mp, fam, cm.DEV_START, cm.SEL_END, R2_FOLDS)
        real = res["families"][n]["oof"].get("mean_bps_day")
        means = np.asarray(pl.pop("_means")) * 1e4
        pl["strategy_oof_mean_bps_day"] = real
        pl["percentile"] = float((means < real).mean()) if means.size and real is not None else None
        res["families"][n]["placebo"] = pl
    out: dict[str, Any] = strip(res)
    out.update(
        {
            "principal": principal,
            "alternative": alt,
            "best_candidate_if_none": best_candidate,
            "observation_candidate": observation,
            "rule": "R2: media OOF > 0, PBO ≤ 0,5, ≥ 6/11 pliegues; pasa con Holm < 0,05",
            "n_trials": n_trials,
            "code_version": code_version(ROOT),
            "written_at": datetime.now(UTC).isoformat(),
        }
    )
    (cm.RES / "M007_r2.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    for n, f in ranked:
        s = f["oof"]
        print(
            f"{n:20s} R2 {s.get('mean_bps_day') or 0:7.2f} pb/día p={s.get('p_mean_le_0')}"
            f" pliegues {f['positive_folds']}/{f['folds']} PBO={f['pbo'].get('pbo')}"
            f" elegible={f['eligible_r2']} pasa={f['passes_r2']}"
        )
    print("PRINCIPAL:", principal, "ALT:", alt, "MEJOR:", best_candidate, "OBS:", observation)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=("dev", "sel", "r2"), required=True)
    a = ap.parse_args()
    {"dev": phase_dev, "sel": phase_sel, "r2": phase_r2}[a.phase]()


if __name__ == "__main__":
    main()

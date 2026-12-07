"""M008 — Desarrollo (walk-forward 2022-07…2025-01) y confirmación única del carry cubierto.

--phase dev      Panel cubierto (perpetuo + spot) del universo M007 sin contratos 1000x,
                 2022-01-01…2025-02-01. 3 familias: M8_HEDGED_CARRY (18 variantes),
                 M8_PREMIUM_CONV (12), M8_ALWAYS_HEDGED (1). Walk-forward de 11 pliegues, PBO,
                 Holm, DSR y placebo (permutación de pares). Escribe M008_dev.json.
--freeze         Congela la principal/alternativa o la mejor elegible → config/strategies/m008_frozen.json.
--confirm        UNA vez, tras publicar el congelamiento: ingesta auditada 2024-11…2026-11 del
                 universo NUEVO (M008_universe.json, nunca abierto en las ventanas protegidas) y
                 simulación desde 2025-02-19. CONFIRMADA si media > 0 y p < 0,05 (Holm).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m007_common as cm
import m007_screen as s7

from oracle.futures.carry import (
    CARRY_FAMILIES,
    always_hedged,
    hedge_spells,
    hedged_panel,
    spot_panel,
)
from oracle.futures.lab import build_panel, tstat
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
from oracle.futures.multi_families import MFamily
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = cm.ROOT
RES = cm.RES
COSTS = PortfolioCosts()
BAND = 0.25
PLACEBO_REPS = 50
FOLDS = ("2022-07-01", cm.SEL_END)
FROZEN = ROOT / "config" / "strategies" / "m008_frozen.json"
C_START, C_END, WARM = "2025-02-19", "2026-12-01", "2024-11-01"
WINDOWS = ("CONFIRMATION_RESERVE_2025", "HISTORICAL_BLIND_HOLDOUT")
REASON = (
    "M008: confirmación ÚNICA del carry cubierto congelado y publicado; universo nuevo nunca "
    "abierto en estas ventanas (fuera de M007, sin BTC/ETH)"
)
CODE = [
    "src/oracle/futures/lab.py",
    "src/oracle/futures/multi.py",
    "src/oracle/futures/multi_families.py",
    "src/oracle/futures/carry.py",
    "experiments/m007_common.py",
    "experiments/m007_data.py",
    "experiments/m008_data.py",
    "experiments/m008_screen.py",
]
ALWAYS = MFamily(
    "M8_ALWAYS_HEDGED", "Carry pasivo: todas las coberturas siempre", always_hedged, {}, (8,)
)


def families() -> list[MFamily]:
    return [*CARRY_FAMILIES, ALWAYS]


def sha(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()


def _frames(ws: Workspace, ids: list[str], col: str, lo: int, hi: int, mode: str) -> Any:
    if not ids:
        return None
    kw: dict[str, Any] = {"holdout": mode}
    if mode == "allow_only":
        kw |= {"allow_windows": WINDOWS, "reason": REASON}
    df = pl.concat([ws.datasets.load(i, **kw) for i in ids], how="vertical")
    df = df.unique(subset=[col]).sort(col)
    e = df.get_column(col).dt.epoch("s")
    return df.filter((e >= lo) & (e < hi))


def load_hedged(syms: list[str], start: str, end: str, mode: str = "exclude") -> MultiPanel:
    ws = Workspace.open(ROOT)
    lo, hi = cm.ts(start), cm.ts(end)
    s8 = json.loads((RES / "M008_inputs.json").read_text())
    perp, spot = {}, {}
    used: list[str] = []
    for s in syms:
        ids = cm.dataset_ids(s)
        kl = _frames(ws, ids["klines"], "ts_open", lo, hi, mode)
        fu = _frames(ws, ids["funding"], "ts", lo, hi, mode)
        pr = _frames(ws, ids["premium"], "ts_open", lo, hi, mode)
        sp_ids = [
            v["dataset_id"]
            for k, v in sorted(s8.items())
            if k.split("|")[0] == s and v.get("dataset_id")
        ]
        sp = _frames(ws, sp_ids, "ts_open", lo, hi, mode)
        if kl is None or fu is None or sp is None or not kl.height or not sp.height:
            continue
        perp[s] = build_panel(f"{s}_PERP", kl, fu, premium=pr)
        spot[s] = spot_panel(s, sp)
        used += ids["klines"] + ids["funding"] + ids["premium"] + sp_ids
    mp = hedged_panel(perp, spot, start=lo, end=hi)
    mp.meta |= {"start": start, "end": end, "datasets": sorted(set(used))}
    return mp


def dataset_digest(ids: list[str]) -> dict[str, Any]:
    """Huella de los datos: identificador y SHA-256 del parquet de cada conjunto usado."""
    ws = Workspace.open(ROOT)
    lines = [f"{i}:{ws.datasets.manifest(i).sha256}" for i in sorted(ids)]
    return {
        "n": len(lines),
        "sha256": hashlib.sha256("\n".join(lines).encode()).hexdigest(),
        "ids": sorted(ids),
    }


def core_pairs(mp: MultiPanel, lo: str, hi: str) -> np.ndarray:
    """Pares con perpetuo y spot en ≥ 90 % de las horas de [lo, hi): el placebo solo permuta
    entre ellos para no cambiar la exposición (los demás conservan su propia puntuación)."""
    m = (mp.t >= cm.ts(lo)) & (mp.t < cm.ts(hi))
    keep = []
    for k, (i_s, i_p, _s) in enumerate(mp.meta["pairs"]):
        both = np.isfinite(mp.c[m, i_s]) & np.isfinite(mp.c[m, i_p])
        if both.mean() >= 0.9:
            keep.append(k)
    return np.array(keep, dtype=int)


def ticks(mp: MultiPanel) -> np.ndarray:
    perp = json.loads((RES / "M007_production_specs.json").read_text()).get("symbols", {})
    spot = dict(json.loads((RES / "M008_spot_specs.json").read_text())["symbols"])
    spot |= json.loads((RES / "M008_unew_spot_specs.json").read_text())["symbols"]
    out = []
    for name in mp.symbols:
        s, kind = name.split(":")
        src = perp if kind == "PERP" else spot
        tk = (src.get(s) or {}).get("tickSize")
        out.append(float(tk) if tk else np.nan)
    return np.array(out)


def run(
    mp: MultiPanel,
    fam: MFamily,
    kw: dict[str, float],
    r: int,
    lo: str,
    hi: str,
    perm: np.ndarray | None = None,
    fee_mult: float = 1.0,
) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Simula una variante. ``perm``: placebo, cada par usa la puntuación de otro par (mapa fijo)
    con su PROPIA elegibilidad y la misma máquina de estados. ``fee_mult``: sensibilidad a la
    comisión de ambas patas."""
    dec = decision_grid(mp, r, start=cm.ts(lo))
    mp.meta["score_perm"] = perm
    try:
        w = fam.fn(mp, dec, kw)
    finally:
        mp.meta.pop("score_perm", None)
    res = simulate_portfolio(
        mp, dec, w, COSTS, band=BAND, tick=ticks(mp), fee=mp.meta["fee"] * fee_mult
    )
    x, days = daily(res, cm.ts(lo), cm.ts(hi), from_active=True)
    st = {
        "turnover_per_day": float(res.turnover.sum() / max(days.size, 1)),
        "fees_total": float(res.fees.sum()),
        "funding_total": float(res.funding.sum()),
        "price_total": float(res.price.sum()),
        "avg_gross": float(res.gross.mean()),
        "avg_positions": float(res.npos.mean()) / 2,
        "spells": hedge_spells(mp, dec, w),
    }
    return x, days, st


def phase_dev() -> None:
    syms = [s for s in cm.universe() if not s.startswith("1000")]
    mp = load_hedged(syms, cm.DEV_START, cm.SEL_END)
    folds = quarterly_folds(*FOLDS)
    fams = families()
    n_trials = sum(len(f.variants()) for f in fams)
    out: dict[str, Any] = {
        "families": {},
        "variants": {},
        "pairs": [p[2] for p in mp.meta["pairs"]],
    }
    srs, oofs = [], {}
    for fam in fams:
        series = {}
        for key, kw, r in fam.variants():
            x, d, st = run(mp, fam, kw, r, cm.DEV_START, cm.SEL_END)
            series[key] = (x, d)
            out["variants"][key] = {"mean_bps_day": summary(x).get("mean_bps_day"), **st}
            if x.size > 2 and x.std() > 0:
                srs.append(float(x.mean() / x.std(ddof=1)))
        wf = walk_forward(series, folds, cm.ts(cm.DEV_START), embargo_days=2, min_train_days=90)
        oof = s7.charge_switches(wf)
        days = sorted({int(v) for _, (_, dd) in series.items() for v in dd})
        mat = np.zeros((len(days), len(series)))
        pos = {v: i for i, v in enumerate(days)}
        for j, (x, dd) in enumerate(series.values()):
            for v, dday in zip(x, dd, strict=True):
                mat[pos[int(dday)], j] = v
        pbo = (
            pbo_cscv(mat)
            if len(series) > 1
            else {"pbo": None, "note": "una variante: sin selección"}
        )
        oofs[fam.name] = (oof, wf["oof_days"])
        out["families"][fam.name] = {
            "mechanism": fam.mechanism,
            "n_variants": len(series),
            "picks": wf["picks"],
            "oof": summary(oof),
            "positive_folds": wf["positive_folds"],
            "folds": wf["folds"],
            "switches": wf.get("switches", 0),
            "pbo": pbo,
        }
    var_sr = float(np.var(srs, ddof=1)) if len(srs) > 1 else 0.0
    elig: dict[str, float] = {}
    for n, f in out["families"].items():
        f["dsr"] = deflated_sharpe(oofs[n][0], n_trials, var_sr) if oofs[n][0].size > 2 else None
        s = f["oof"]
        pbo = f["pbo"].get("pbo")
        f["eligible"] = bool(
            (s.get("mean_bps_day") or 0) > 0
            and (pbo is None or pbo <= 0.5)
            and f["positive_folds"] >= 6
        )
        if f["eligible"]:
            elig[n] = s7.pval(s.get("p_mean_le_0"))
    adj = holm(elig) if elig else {}
    cutoff = cm.ts(cm.SEL_END) // DAY - 2
    for n, f in out["families"].items():
        f["p_holm"] = adj.get(n)
        f["passes"] = bool(f["eligible"] and adj.get(n, 1.0) < 0.05)
        fam = next(x for x in fams if x.name == n)
        best, best_t = None, -np.inf
        for key, kw, r in fam.variants():
            x, d, _ = run(mp, fam, kw, r, cm.DEV_START, cm.SEL_END)
            t = tstat(x[d < cutoff])
            if np.isfinite(t) and t > best_t:
                best, best_t = (key, kw, r), t
        f["freeze_pick"] = (
            {"variant": best[0], "params": best[1], "rebalance_h": best[2], "train_t": best_t}
            if best
            else None
        )
    ranked = sorted(
        out["families"].items(), key=lambda kv: kv[1]["oof"].get("t") or -np.inf, reverse=True
    )
    principal = next((n for n, f in ranked if f["passes"]), None)
    best_cand = None if principal else next((n for n, f in ranked if f["eligible"]), None)
    rng = np.random.default_rng(20261207)
    core = core_pairs(mp, FOLDS[0], cm.SEL_END)
    out["placebo_core_pairs"] = [mp.meta["pairs"][i][2] for i in core]
    for n in {principal, best_cand} - {None}:
        fam = next(x for x in fams if x.name == n)
        if not fam.grid:  # sin puntuación que permutar (cobertura pasiva)
            out["families"][n]["placebo"] = {"note": "no aplica: no hay selección"}
            continue
        means = []
        for _ in range(PLACEBO_REPS):
            perm = np.arange(len(mp.meta["pairs"]))
            perm[core] = rng.permutation(perm[core])
            ser = {
                k: run(mp, fam, kw, r, cm.DEV_START, cm.SEL_END, perm)[:2]
                for k, kw, r in fam.variants()
            }
            wf = walk_forward(ser, folds, cm.ts(cm.DEV_START), embargo_days=2, min_train_days=90)
            o = s7.charge_switches(wf)
            if o.size:
                means.append(float(o.mean() * 1e4))
        real = out["families"][n]["oof"].get("mean_bps_day")
        arr = np.array(means)
        out["families"][n]["placebo"] = {
            "median_bps_day": float(np.median(arr)),
            "p95_bps_day": float(np.quantile(arr, 0.95)),
            "percentile": float((arr < real).mean()),
            "reps": arr.size,
        }
    # Diagnósticos descriptivos (no deciden nada): diferencia frente a la cobertura pasiva en los
    # mismos días fuera de muestra y sensibilidad de la variante a congelar a la comisión.
    base, base_d = oofs[ALWAYS.name]
    for n, f in out["families"].items():
        x, d = oofs[n]
        common, ia, ib = np.intersect1d(d, base_d, return_indices=True)
        f["vs_always_hedged"] = summary(x[ia] - base[ib]) if common.size > 2 else None
        pick = f["freeze_pick"]
        if pick:
            fam = next(y for y in fams if y.name == n)
            f["fee_sensitivity"] = {
                str(m): summary(
                    run(
                        mp,
                        fam,
                        pick["params"],
                        pick["rebalance_h"],
                        cm.DEV_START,
                        cm.SEL_END,
                        fee_mult=m,
                    )[0]
                ).get("mean_bps_day")
                for m in (1.0, 1.5, 2.0)
            }
    out |= {
        "principal": principal,
        "best_candidate_if_none": best_cand,
        "n_trials": n_trials,
        "datasets": dataset_digest(mp.meta["datasets"]),
        "rule": "elegible: media > 0, PBO ≤ 0,5 (o 1 variante) y ≥ 6/11 pliegues; pasa: Holm < 0,05",
        "code_version": code_version(ROOT),
        "written_at": datetime.now(UTC).isoformat(),
    }
    (RES / "M008_dev.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    for n, f in ranked:
        s = f["oof"]
        print(
            f"{n:18s} {s.get('mean_bps_day') or 0:7.2f} pb/día p={s.get('p_mean_le_0')} "
            f"pliegues {f['positive_folds']}/{f['folds']} PBO={f['pbo'].get('pbo')} "
            f"elegible={f['eligible']} pasa={f['passes']}"
        )
    print("PRINCIPAL:", principal, "MEJOR:", best_cand)


def freeze() -> None:
    dev = json.loads((RES / "M008_dev.json").read_text())
    name = dev.get("principal") or dev.get("best_candidate_if_none")
    if not name:
        raise SystemExit("ninguna familia elegible: nada que congelar")
    pick = dev["families"][name]["freeze_pick"]
    frozen = {
        "strategy": {"family": name, **pick},
        "status": "PRINCIPAL (Holm)"
        if dev.get("principal")
        else "MEJOR ELEGIBLE; máximo PROMETEDORA",
        "confirmation_universe": json.loads((RES / "M008_universe.json").read_text())["universe"],
        "window": [C_START, C_END],
        "costs": COSTS.__dict__,
        "band": BAND,
        "frozen_at": datetime.now(UTC).isoformat(),
        "code_version": code_version(ROOT),
        "code_sha256": {c: sha(c) for c in CODE},
        "dev_result_sha256": sha("experiments/results/M008_dev.json"),
        "dev_datasets_sha256": dev["datasets"]["sha256"],
    }
    FROZEN.parent.mkdir(parents=True, exist_ok=True)
    FROZEN.write_text(json.dumps(frozen, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(frozen["strategy"], indent=1, default=float), frozen["status"])


def confirm() -> None:
    out_path = RES / "M008_confirmation.json"
    if out_path.exists():
        raise SystemExit("la confirmación ya se ejecutó")
    fr = json.loads(FROZEN.read_text())
    for c in CODE:
        if fr["code_sha256"][c] != sha(c):
            raise SystemExit(f"el código cambió desde el congelamiento: {c}")
    syms = fr["confirmation_universe"]
    for args in (
        ["m007_data.py", "--symbols", ",".join(syms), "--start", "2024-11", "--end", "2026-11"],
        ["m008_data.py", "--symbols", ",".join(syms), "--start", "2024-11", "--end", "2026-11"],
    ):
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "experiments" / args[0]),
                *args[1:],
                "--allow",
                ",".join(WINDOWS),
                "--reason",
                REASON,
            ],
            check=True,
        )
    mp = load_hedged(syms, WARM, C_END, mode="allow_only")
    st = fr["strategy"]
    fam = next(x for x in families() if x.name == st["family"])
    x, d, stats = run(
        mp,
        fam,
        {k: float(v) for k, v in st["params"].items()},
        int(st["rebalance_h"]),
        C_START,
        C_END,
    )
    xb, db, _ = run(mp, ALWAYS, {}, 8, C_START, C_END)
    params = {k: float(v) for k, v in st["params"].items()}
    sub = {}
    for name, (a, b) in {
        "2025": ("2025-02-19", "2026-01-01"),
        "2026-H1": ("2026-01-01", "2026-07-01"),
        "2026-H2": ("2026-07-01", "2026-12-01"),
    }.items():
        xs, _, _ = run(mp, fam, params, int(st["rebalance_h"]), a, b)
        sub[name] = summary(xs)
    full = summary(x)
    p = s7.pval(full.get("p_mean_le_0"))
    _, ia, ib = np.intersect1d(d, db, return_indices=True)
    out = {
        "frozen_sha256": hashlib.sha256(FROZEN.read_bytes()).hexdigest(),
        "pairs": [q[2] for q in mp.meta["pairs"]],
        "datasets": dataset_digest(mp.meta["datasets"]),
        "full": full,
        "sub": sub,
        "stats": stats,
        "benchmark_always_hedged": summary(xb),
        "vs_always_hedged": summary(x[ia] - xb[ib]) if ia.size > 2 else None,
        "fee_sensitivity": {
            str(m): summary(
                run(mp, fam, params, int(st["rebalance_h"]), C_START, C_END, fee_mult=m)[0]
            ).get("mean_bps_day")
            for m in (1.5, 2.0)
        },
        "p_holm": p,
        "verdict": "CONFIRMADA"
        if (full.get("mean_bps_day") or 0) > 0 and p < 0.05
        else "NO_CONFIRMADA",
        "code_version": code_version(ROOT),
        "written_at": datetime.now(UTC).isoformat(),
    }
    out_path.write_text(json.dumps(out, indent=1, default=float) + "\n")
    print(
        out["verdict"],
        full.get("mean_bps_day"),
        p,
        {k: v.get("mean_bps_day") for k, v in sub.items()},
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=("dev", "freeze", "confirm"), required=True)
    {"dev": phase_dev, "freeze": freeze, "confirm": confirm}[ap.parse_args().phase]()


if __name__ == "__main__":
    main()

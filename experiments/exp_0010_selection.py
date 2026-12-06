"""EXP-0010 (Misión 006) — Selección en 2024-01-08 … 2025-12-31 de las familias que pasaron EXP-0009.

Protocolo: docs/research/PREREGISTRATION_EXP-0009.md §5 (publicado antes del cribado).
- Walk-forward trimestral 2024T1 … 2025T4 (8 pliegues), entrenamiento expansivo desde 2022-01-01,
  embargo de 2 días; misma regla de elección dentro de la familia que en DEV.
- La reserva 2025 se abre con acceso auditado SOLO para selección (modo allow_only: la semana
  sandbox 2024-W01 sigue excluida). No es confirmación.
- Pasa: media neta OOF > 0, p de Holm < 0,05 (sobre las familias × activo evaluadas), ≥ 5/8
  trimestres positivos y ≥ 40 operaciones. Principal: mayor Sharpe OOF (preferencia ETHUSDT).
  Alternativa: también pasa y |correlación del PnL diario| con la principal < 0,3.
- Congelamiento: para la principal (y la alternativa), la variante que la regla elige con todas las
  operaciones que terminan antes de 2026-01-01 − embargo.
``--descriptive FAM`` añade familias que NO pasaron el cribado, marcadas como no elegibles.
Escribe experiments/results/EXP-0010_selection.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from oracle.futures.hypotheses import families
from oracle.futures.lab import (
    HOUR,
    Costs,
    Panel,
    build_panel,
    daily_pnl,
    quarter_folds,
    simulate,
    tstat,
    walk_forward,
)
from oracle.futures.ml import walk_forward_ml
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "EXP-0010_selection.json"
SCREEN = ROOT / "experiments" / "results" / "EXP-0009_dev_screen.json"
LO, HI = "2022-01-01", "2026-01-01"
EVAL_LO = "2024-01-08"
WINDOW = "CONFIRMATION_RESERVE_2025"
REASON = "EXP-0010 (Misión 006): SELECCIÓN de estrategias de futuros (no confirmación); reserva ya abierta"
EMBARGO = 2 * 86_400
RULE = {"min_trades": 40, "alpha_holm": 0.05, "min_positive_folds": 5}


def load(ws: Workspace, key: str, inputs: dict[str, Any]) -> pl.DataFrame | None:
    ds = inputs["datasets"].get(key)
    if ds is None:
        return None
    df = ws.datasets.load(
        ds["dataset_id"],
        holdout="allow_only",
        allow_windows=(WINDOW,),
        reason=REASON,
        purpose="research",
    )
    return df


def rng(df: pl.DataFrame | None, col: str) -> pl.DataFrame | None:
    if df is None:
        return None
    lo = datetime.fromisoformat(LO).replace(tzinfo=UTC)
    hi = datetime.fromisoformat(HI).replace(tzinfo=UTC)
    return df.filter((pl.col(col) >= lo) & (pl.col(col) < hi))


def holm(p: dict[str, float]) -> dict[str, float]:
    items = sorted(p.items(), key=lambda kv: kv[1])
    m, out, prev = len(items), {}, 0.0
    for i, (k, v) in enumerate(items):
        adj = min(1.0, max(prev, (m - i) * v))
        out[k], prev = adj, adj
    return out


def panels(ws: Workspace) -> dict[str, Panel]:
    in8 = json.loads((ROOT / "experiments/results/EXP-0008_inputs.json").read_text())
    in9 = json.loads((ROOT / "experiments/results/EXP-0009_inputs.json").read_text())
    bars = {
        a: rng(load(ws, f"{a}|klines_monthly", in8), "ts_open")
        for a in ("ETHUSDT_PERP", "BTCUSDT_PERP")
    }
    out = {}
    for a in ("ETHUSDT_PERP", "BTCUSDT_PERP"):
        ref = "BTCUSDT_PERP" if a.startswith("ETH") else "ETHUSDT_PERP"
        out[a] = build_panel(
            a,
            bars[a],
            rng(load(ws, f"{a}|fundingRate_monthly", in8), "ts"),
            premium=rng(load(ws, f"{a}|premiumIndexKlines_monthly", in9), "ts_open"),
            positioning=rng(load(ws, f"{a}|metrics_daily", in9), "ts"),
            ref_bars=bars[ref],
        )
    return out


def final_pick(p: Panel, fam_name: str, cutoff: int, costs: Costs) -> dict[str, Any]:
    fam = next(f for f in families() if f.name == fam_name)
    best, best_t = None, -np.inf
    for v, hz in fam.variants():
        tr = simulate(p, fam.fn(p, v.kw()), hz, costs)
        m = p.t[tr.exit_i] + HOUR <= cutoff - EMBARGO
        if m.sum() >= 20:
            t = tstat(tr.net[m])
            if t > best_t:
                best, best_t = v, t
    assert best is not None
    return {"family": fam_name, "variant": best.key, "params": dict(best.params), "train_t": best_t}


STOP_GRID = (4.0, 6.0, 8.0, 10.0, 15.0)


def protective_stop(p: Panel, fam_name: str, params: dict[str, float], costs: Costs) -> float:
    """Stop de protección para operar (motor en vivo): el MENOR k de STOP_GRID con el que, en DEV
    (2022-2023), salta en ≤ 5 % de las operaciones de la variante congelada. Regla fijada antes de
    ejecutar; la confirmación EXP-0011 evalúa la estrategia CON este stop (la misma que se opera)."""
    fam = next(f for f in families() if f.name == fam_name)
    kw = {k: v for k, v in params.items() if k != "h"}
    h = int(params["h"])
    dev_hi = int(datetime(2024, 1, 1, tzinfo=UTC).timestamp())
    side = fam.fn(p, kw)
    for k in STOP_GRID:
        tr = simulate(p, side, h, costs, stop_k=k)
        m = p.t[tr.entry_i] < dev_hi
        if m.any() and float(tr.stopped[m].mean()) <= 0.05:
            return k
    return STOP_GRID[-1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--descriptive", nargs="*", default=[])
    a = ap.parse_args()
    screen = json.loads(SCREEN.read_text())
    ws = Workspace.open(ROOT)
    pans = panels(ws)
    folds = quarter_folds("2024-01", "2026-01")
    costs = Costs()
    res: dict[str, Any] = {
        "code_version": code_version(ROOT),
        "screen_code_version": screen.get("code_version"),
        "folds": folds,
        "rule": RULE,
        "results": {},
    }
    targets: list[tuple[str, str, bool]] = []
    for asset, r in screen["assets"].items():
        for fam in r["advancing"]:
            targets.append((asset, fam, True))
        for fam in a.descriptive:
            if fam not in r["advancing"]:
                targets.append((asset, fam, False))
    for asset, fam_name, eligible in targets:
        p = pans[asset]
        if fam_name.startswith("H029_GBM_h"):
            r = walk_forward_ml(p, folds, int(fam_name.split("_h")[1]), costs=costs)
        else:
            fam = next(f for f in families() if f.name == fam_name)
            r = walk_forward(p, fam, folds, costs=costs)
        r["eligible"] = eligible
        r["_oof_trades"] = r.pop("oof_trades_obj", None)
        res["results"][f"{asset}|{fam_name}"] = r
        o = r["oof"]
        print(
            asset,
            fam_name,
            "eligible" if eligible else "descriptivo",
            o["trades"],
            o["mean_net_bps"],
            o["sharpe_daily_ann"],
            o["p_mean_le_0"],
            o["positive_folds"],
            flush=True,
        )
    elig = {
        k: v["oof"]["p_mean_le_0"]
        for k, v in res["results"].items()
        if v["eligible"] and np.isfinite(v["oof"]["p_mean_le_0"])
    }
    adj = holm(elig)
    passing = []
    for k, v in res["results"].items():
        o = v["oof"]
        v["p_holm"] = adj.get(k)
        v["passes"] = bool(
            v["eligible"]
            and o["trades"] >= RULE["min_trades"]
            and (o["mean_net_bps"] or 0) > 0
            and v["p_holm"] is not None
            and v["p_holm"] < RULE["alpha_holm"]
            and o["positive_folds"] >= RULE["min_positive_folds"]
        )
        if v["passes"]:
            passing.append(k)
    # El modelo H-029 no puede congelarse como principal (un modelo ajustado con datos de Vision no
    # puede operarse, DEC-039; EXP-0011 solo evalúa reglas): adenda del prerregistro, antes de ejecutar.
    rule_passing = [k for k in passing if not k.split("|")[1].startswith("H029")]
    principal = alternative = None
    daily: dict[str, np.ndarray] = {}
    for k in passing:
        a_k, _f_k = k.split("|")
        pk = pans[a_k]
        lo_i = int(np.searchsorted(pk.t, folds[0][0]))
        hi_i = int(np.searchsorted(pk.t, folds[-1][1]))
        oof = res["results"][k]["_oof_trades"]
        daily[k] = daily_pnl(pk, oof, lo_i, hi_i)
    if rule_passing:
        eth = [k for k in rule_passing if k.startswith("ETH")]
        pool = eth or rule_passing
        principal = max(pool, key=lambda k: res["results"][k]["oof"]["sharpe_daily_ann"] or -9)
        # Alternativa (prerregistro §5): también pasa y corr(PnL diario, principal) < 0,3.
        for k in sorted(
            rule_passing, key=lambda k: -(res["results"][k]["oof"]["sharpe_daily_ann"] or -9)
        ):
            if k == principal:
                continue
            n = min(daily[k].size, daily[principal].size)
            c = (
                float(np.corrcoef(daily[k][:n], daily[principal][:n])[0, 1])
                if n > 2
                else float("nan")
            )
            res["results"][k]["corr_with_principal"] = c
            if np.isfinite(c) and c < 0.3:
                alternative = k
                break
    for v in res["results"].values():
        v.pop("_oof_trades", None)
    res["passing"] = passing
    res["principal"] = principal
    res["alternative"] = alternative
    cutoff = int(datetime(2026, 1, 1, tzinfo=UTC).timestamp())
    for role, key in (("frozen_principal", principal), ("frozen_alternative", alternative)):
        if key:
            asset, fam = key.split("|")
            pick = final_pick(pans[asset], fam, cutoff, costs)
            pick["stop_k"] = protective_stop(pans[asset], fam, pick["params"], costs)
            res[role] = {"asset": asset, **pick}
    res["written_at"] = datetime.now(UTC).isoformat()
    res["script_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    OUT.write_text(json.dumps(res, indent=1, default=float) + "\n", encoding="utf-8")
    print(
        "PASAN:",
        passing,
        "PRINCIPAL:",
        principal,
        "ALTERNATIVA (candidata):",
        alternative,
        flush=True,
    )


if __name__ == "__main__":
    main()

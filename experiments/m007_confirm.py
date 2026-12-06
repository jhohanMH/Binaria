"""M007 — Congelamiento y confirmación ÚNICA (prerregistro docs/research/PREREGISTRATION_M007.md §5).

--freeze   Lee M007_selection.json y escribe config/strategies/m007_frozen.json con la(s)
           estrategia(s) congelada(s): principal (+ alternativa) o, si ninguna pasó, la mejor
           candidata. Incluye las huellas SHA-256 del código. Se publica ANTES de --confirm.
--confirm  Una sola vez, tras publicar el congelamiento:
           1) ingesta auditada 2025-02…2026-11 del universo SIN BTC ni ETH (activos que ORACLE
              nunca abrió en 2025-02-19…2026-12-01);
           2) panel 2024-11-01…2026-12-01 en modo allow_only (calentamiento sin ventanas);
           3) simulación de lo congelado, decisiones desde 2025-02-19, con los mismos costes;
           4) veredicto: media diaria neta > 0 y p < 0,05 (Holm si son dos).
           Escribe experiments/results/M007_confirmation.json.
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m007_common as cm

from oracle.futures.lab import build_panel
from oracle.futures.multi import (
    MultiPanel,
    PortfolioCosts,
    daily,
    decision_grid,
    from_panels,
    holm,
    simulate_portfolio,
    summary,
)
from oracle.futures.multi_families import BENCHMARKS
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = cm.ROOT
FROZEN = ROOT / "config" / "strategies" / "m007_frozen.json"
OUT = cm.RES / "M007_confirmation.json"
WINDOWS = ("CONFIRMATION_RESERVE_2025", "HISTORICAL_BLIND_HOLDOUT")
REASON = (
    "M007: confirmación ÚNICA de lo congelado y publicado (PREREGISTRATION_M007 §5); solo activos "
    "que ORACLE nunca abrió en estas ventanas (sin BTC ni ETH)"
)
C_START, C_END, WARM = "2025-02-19", "2026-12-01", "2024-11-01"
SUB = {
    "2025-02-19…2025-12-31": ("2025-02-19", "2026-01-01"),
    "2026-01…2026-06": ("2026-01-01", "2026-07-01"),
    "2026-07…2026-11 (tras el corte de conocimiento)": ("2026-07-01", "2026-12-01"),
}
CODE = [
    "src/oracle/futures/lab.py",
    "src/oracle/futures/multi.py",
    "src/oracle/futures/multi_families.py",
    "src/oracle/futures/multi_families_extra.py",
    "experiments/m007_common.py",
    "experiments/m007_data.py",
    "experiments/m007_screen.py",
    "experiments/m007_confirm.py",
]


def family(name: str) -> Any:
    """Busca la familia entre las del cribado (incluidas las de la adenda); falla ANTES de abrir
    ninguna ventana (auditoría M007, hallazgo 7)."""
    import m007_screen as scr  # noqa: PLC0415

    for f in scr.families():
        if f.name == name:
            return f
    raise SystemExit(f"familia desconocida: {name}")


EXCLUDED = ("BTCUSDT", "ETHUSDT")


def sha(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()


def freeze(source: str = "M007_selection.json") -> None:
    sel = json.loads((cm.RES / source).read_text())
    names = [n for n in (sel.get("principal"), sel.get("alternative")) if n]
    status = "SELECCIONADA (pasó Holm y PBO)"
    if not names and sel.get("best_candidate_if_none"):
        names = [sel["best_candidate_if_none"]]
        status = "MEJOR CANDIDATA (ninguna pasó la selección/Holm); máximo posible: PROMETEDORA"
    if not names:
        raise SystemExit("no hay nada que congelar: ninguna familia con media de selección > 0")
    strategies = []
    for n in names:
        family(n)  # valida que existe antes de congelar
        pick = sel["families"][n]["freeze_pick"]
        strategies.append(
            {
                "family": n,
                "variant": pick["variant"],
                "params": pick["params"],
                "rebalance_h": pick["rebalance_h"],
                "selection_oof": sel["families"][n]["oof"],
            }
        )
    universe = [s for s in cm.universe() if s not in EXCLUDED]
    frozen = {
        "strategies": strategies,
        "status": status,
        "confirmation_universe": universe,
        "costs": PortfolioCosts().__dict__,
        "band": 0.25,
        "confirmation_window": [C_START, C_END],
        "source": source,
        "frozen_at": datetime.now(UTC).isoformat(),
        "freeze_code_version": code_version(ROOT),
        "code_sha256": {c: sha(c) for c in CODE},
    }
    FROZEN.parent.mkdir(parents=True, exist_ok=True)
    FROZEN.write_text(json.dumps(frozen, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: frozen[k] for k in ("strategies", "status")}, indent=1, default=float))


def load_confirmation_panel(ws: Workspace, syms: list[str]) -> MultiPanel:
    inputs = json.loads((cm.RES / "M007_inputs.json").read_text())
    lo, hi = cm.ts(WARM), cm.ts(C_END)
    panels = {}
    for s in syms:
        ids: dict[str, list[str]] = {"klines": [], "funding": [], "premium": []}
        for key, v in sorted(inputs.items()):
            k_sym, kind, _a, _b = key.split("|")
            if k_sym == f"{s}_PERP":
                ids[kind].append(v["dataset_id"])
        frames: dict[str, Any] = {}
        for kind, col in (("klines", "ts_open"), ("funding", "ts"), ("premium", "ts_open")):
            if not ids[kind]:
                frames[kind] = None
                continue
            import polars as pl  # noqa: PLC0415

            dfs = [
                ws.datasets.load(i, holdout="allow_only", allow_windows=WINDOWS, reason=REASON)
                for i in ids[kind]
            ]
            df = pl.concat(dfs, how="vertical").unique(subset=[col]).sort(col)
            e = df.get_column(col).dt.epoch("s")
            frames[kind] = df.filter((e >= lo) & (e < hi))
        if frames["klines"] is None or frames["funding"] is None or not frames["klines"].height:
            continue
        panels[s] = build_panel(
            f"{s}_PERP", frames["klines"], frames["funding"], premium=frames["premium"]
        )
    mp = from_panels(panels, start=lo, end=hi)
    mp.meta = {"start": WARM, "end": C_END, "symbols": sorted(panels)}
    return mp


def confirm() -> None:
    if OUT.exists():
        raise SystemExit("la confirmación ya se ejecutó: no se repite")
    frozen = json.loads(FROZEN.read_text())
    for c in CODE:
        if frozen["code_sha256"][c] != sha(c):
            raise SystemExit(f"el código cambió desde el congelamiento: {c}")
    syms = frozen["confirmation_universe"]
    for st in frozen["strategies"]:
        family(st["family"])  # antes de abrir las ventanas protegidas
    cmd = [
        sys.executable,
        str(ROOT / "experiments" / "m007_data.py"),
        "--symbols",
        ",".join(syms),
        "--start",
        "2025-02",
        "--end",
        "2026-11",
        "--allow",
        ",".join(WINDOWS),
        "--reason",
        REASON,
    ]
    subprocess.run(cmd, check=True)
    ws = Workspace.open(ROOT)
    mp = load_confirmation_panel(ws, syms)
    out: dict[str, Any] = {
        "frozen_sha256": hashlib.sha256(FROZEN.read_bytes()).hexdigest(),
        "panel_symbols": mp.meta["symbols"],
        "code_version": code_version(ROOT),
        "results": {},
    }
    pvals = {}
    for st in frozen["strategies"]:
        fam = family(st["family"])
        dec = decision_grid(mp, int(st["rebalance_h"]), start=cm.ts(C_START))
        w = fam.fn(mp, dec, {k: float(v) for k, v in st["params"].items()})
        run = simulate_portfolio(
            mp, dec, w, PortfolioCosts(), band=float(frozen["band"]), tick=cm.tick_array(mp.symbols)
        )
        x, _ = daily(run, cm.ts(C_START), cm.ts(C_END))
        res: dict[str, Any] = {"full": summary(x), "sub": {}}
        for name, (a, b) in SUB.items():
            xs, _ = daily(run, cm.ts(a), cm.ts(b))
            res["sub"][name] = summary(xs)
        res["fees_total"] = float(run.fees.sum())
        res["funding_total"] = float(run.funding.sum())
        res["turnover_total"] = float(run.turnover.sum())
        res["delist_closes"] = run.delist_closes
        out["results"][st["family"]] = res
        p_ = res["full"].get("p_mean_le_0")
        pvals[st["family"]] = float(p_) if p_ is not None and np.isfinite(p_) else 1.0
    bdec = decision_grid(mp, 24, start=cm.ts(C_START))
    bw = BENCHMARKS[0].fn(mp, bdec, {})
    brun = simulate_portfolio(mp, bdec, bw, PortfolioCosts(), tick=cm.tick_array(mp.symbols))
    bx, _ = daily(brun, cm.ts(C_START), cm.ts(C_END))
    out["benchmark_market_long"] = summary(bx)
    adj = holm(pvals)
    for n, r in out["results"].items():
        r["p_holm"] = adj[n]
        r["verdict"] = (
            "CONFIRMADA"
            if (r["full"].get("mean_bps_day") or 0) > 0 and adj[n] < 0.05
            else "NO_CONFIRMADA"
        )
    out["written_at"] = datetime.now(UTC).isoformat()
    OUT.write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
    for n, r in out["results"].items():
        f = r["full"]
        print(
            f"{n}: {f.get('mean_bps_day')} pb/día, p={f.get('p_mean_le_0')}, "
            f"Holm={r['p_holm']}, {r['verdict']}"
        )


def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--freeze", action="store_true")
    g.add_argument("--confirm", action="store_true")
    ap.add_argument("--source", default="M007_selection.json")
    a = ap.parse_args()
    freeze(a.source) if a.freeze else confirm()


if __name__ == "__main__":
    main()

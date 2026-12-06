"""EXP-0009 (Misión 006) — Cribado de descubrimiento en DEV (2022-01-01 … 2023-12-31).

Protocolo: docs/research/PREREGISTRATION_EXP-0009.md (publicado antes de ejecutar).
Walk-forward trimestral 2022-07 … 2023-12 por familia (H-018 … H-029) y activo. Escribe
experiments/results/EXP-0009_dev_screen.json (añade/actualiza por activo).

Uso: uv run python experiments/exp_0009_dev_screen.py [--assets ETHUSDT_PERP BTCUSDT_PERP]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from oracle.futures.hypotheses import benchmarks, families
from oracle.futures.lab import Costs, build_panel, quarter_folds, walk_forward
from oracle.futures.ml import walk_forward_ml
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "EXP-0009_dev_screen.json"
DEV_LO, DEV_HI = "2022-01-01", "2024-01-01"
PROTOCOL_FILES = [
    "docs/research/PREREGISTRATION_EXP-0009.md",
    "src/oracle/futures/lab.py",
    "src/oracle/futures/hypotheses.py",
    "src/oracle/futures/ml.py",
    "experiments/exp_0009_dev_screen.py",
]
RULE = {"min_trades": 30, "p_max": 0.10, "min_positive_folds": 4}


def sha(path: str) -> str:
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def load(ws: Workspace, key: str, inputs: dict[str, Any]) -> Any:
    ds = inputs["datasets"].get(key)
    if ds is None:
        return None
    return ws.datasets.load(ds["dataset_id"], holdout="exclude", purpose="research")


def dev(df: Any, col: str) -> Any:
    import polars as pl  # noqa: PLC0415

    lo = datetime.fromisoformat(DEV_LO).replace(tzinfo=UTC)
    hi = datetime.fromisoformat(DEV_HI).replace(tzinfo=UTC)
    return df.filter((pl.col(col) >= lo) & (pl.col(col) < hi))


def passes(oof: dict[str, Any]) -> bool:
    return bool(
        oof["trades"] >= RULE["min_trades"]
        and (oof["mean_net_bps"] or 0) > 0
        and oof["total_net"] > 0
        and np.isfinite(oof["p_mean_le_0"])
        and oof["p_mean_le_0"] < RULE["p_max"]
        and oof["positive_folds"] >= RULE["min_positive_folds"]
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets", nargs="+", default=["ETHUSDT_PERP", "BTCUSDT_PERP"])
    a = ap.parse_args()
    ws = Workspace.open(ROOT)
    in8 = json.loads((ROOT / "experiments/results/EXP-0008_inputs.json").read_text())
    in9 = json.loads((ROOT / "experiments/results/EXP-0009_inputs.json").read_text())
    folds = quarter_folds("2022-07", "2024-01")
    costs = Costs()
    out: dict[str, Any] = json.loads(OUT.read_text()) if OUT.exists() else {"assets": {}}
    out.update(
        {
            "code_version": code_version(ROOT),
            "protocol_sha256": {f: sha(f) for f in PROTOCOL_FILES},
            "range": [DEV_LO, DEV_HI],
            "folds": folds,
            "costs": costs.__dict__,
            "rule": RULE,
        }
    )
    bars = {
        x: dev(load(ws, f"{x}|klines_monthly", in8), "ts_open")
        for x in ("ETHUSDT_PERP", "BTCUSDT_PERP")
    }
    for asset in a.assets:
        t_start = time.time()
        ref = "BTCUSDT_PERP" if asset.startswith("ETH") else "ETHUSDT_PERP"
        posi = load(ws, f"{asset}|metrics_daily", in9)
        panel = build_panel(
            asset,
            bars[asset],
            dev(load(ws, f"{asset}|fundingRate_monthly", in8), "ts"),
            premium=dev(load(ws, f"{asset}|premiumIndexKlines_monthly", in9), "ts_open"),
            positioning=dev(posi, "ts") if posi is not None else None,
            ref_bars=bars[ref],
        )
        res: dict[str, Any] = {
            "positioning_available": posi is not None,
            "bars": panel.size,
            "families": {},
        }
        cache: dict[str, Any] = {}
        for fam in [*families(), *benchmarks()]:
            r = walk_forward(panel, fam, folds, costs=costs, cache=cache)
            r.pop("oof_trades_obj", None)
            needs_pos = fam.name in ("H020_OI_PRICE", "H021_LIQ_CASCADE")
            r["status"] = (
                "SIN_DATOS"
                if (needs_pos and posi is None)
                else ("PASA" if passes(r["oof"]) else "NO_PASA")
            )
            res["families"][fam.name] = r
            o = r["oof"]
            print(
                asset,
                fam.name,
                r["status"],
                o["trades"],
                o["mean_net_bps"],
                o["sharpe_daily_ann"],
                o["p_mean_le_0"],
                o["positive_folds"],
                flush=True,
            )
        for h in (8, 24):
            r = walk_forward_ml(panel, folds, h, costs=costs)
            r.pop("oof_trades_obj", None)
            r["status"] = "PASA" if passes(r["oof"]) else "NO_PASA"
            res["families"][r["family"]] = r
            o = r["oof"]
            print(
                asset,
                r["family"],
                r["status"],
                o["trades"],
                o["mean_net_bps"],
                o["sharpe_daily_ann"],
                o["p_mean_le_0"],
                o["positive_folds"],
                flush=True,
            )
        res["seconds"] = round(time.time() - t_start, 1)
        res["advancing"] = [
            k
            for k, v in res["families"].items()
            if v["status"] == "PASA" and not k.startswith("B_")
        ]
        out["assets"][asset] = res
        out["written_at"] = datetime.now(UTC).isoformat()
        OUT.write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
        print(asset, "AVANZAN:", res["advancing"], flush=True)


if __name__ == "__main__":
    main()

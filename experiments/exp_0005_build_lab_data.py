"""EXP-0005 — Construye y guarda en caché los marcos del laboratorio de un periodo.

Uso: uv run python experiments/exp_0005_build_lab_data.py DISCOVERY
Solo carga los meses del periodo pedido (DISCOVERY = 2022-01 … 2023-12). Escribe
data/derived/lab/<ACTIVO>_<PERIODO>.parquet (no versionado) y un resumen de integridad en
experiments/results/EXP-0005_lab_data_<PERIODO>.json, sin resultados de ninguna estrategia.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import polars as pl

from oracle.lab.data import HORIZONS, PERIOD_MONTHS, lab_frame
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]


def main(period: str) -> None:
    if period not in PERIOD_MONTHS:
        raise SystemExit(f"periodo desconocido: {period}")
    ws = Workspace.open(ROOT)
    summary: dict[str, object] = {"period": period, "built_at": datetime.now(UTC).isoformat()}
    for asset in ("BTCUSDT", "ETHUSDT"):
        df = lab_frame(ws, ROOT, asset, period, refresh=True)
        ts = df.get_column("ts_open")
        summary[asset] = {
            "rows": df.height,
            "first": str(ts.min()),
            "last": str(ts.max()),
            # Solo integridad: proporción de decisiones con etiqueta evaluable (no resultados).
            "evaluable_share": {
                f"{kind}_{h}": (df.get_column(f"out_{kind}_{h}") != "NOT_EVALUABLE").sum()
                / max(df.height, 1)
                for kind in ("ma0", "l1")
                for h in HORIZONS
            },
            "zero_volume_minutes": int((df.get_column("volume_base") <= 0).sum()),
        }
        print(asset, df.height, flush=True)
        del df
    out = ROOT / "experiments" / "results" / f"EXP-0005_lab_data_{period}.json"
    out.write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    pl.Config.set_tbl_rows(5)
    main(sys.argv[1] if len(sys.argv) > 1 else "DISCOVERY")

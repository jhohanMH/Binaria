"""EXP-0003 — Insumos: velas spot de 1 s, diarias, SOLO 2024-01-01..07 (sandbox metodológico).

Descarga con verificación SHA-256, guarda en RAW y normaliza. Escribe los dataset_id en
experiments/results/EXP-0003_inputs.json. La guarda de ingesta impide tocar ventanas protegidas.

Uso: uv run python experiments/exp_0003_build_inputs.py
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from oracle.ingestion.pipeline import ingest_binance
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "EXP-0003_inputs.json"


def main() -> None:
    ws = Workspace.open(ROOT)
    ids = {}
    for sym in ("BTCUSDT", "ETHUSDT"):
        m = ingest_binance(
            ws,
            symbol=sym,
            data_type="klines",
            interval="1s",
            start=date(2024, 1, 1),
            end=date(2024, 1, 7),
        )
        ids[sym] = m.dataset_id
        print(
            sym,
            m.dataset_id,
            m.n_rows,
            m.quality_status,
            {c["name"]: c["count"] for c in m.quality["checks"] if c["status"] != "PASS"},
            flush=True,
        )
    OUT.write_text(json.dumps(ids, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

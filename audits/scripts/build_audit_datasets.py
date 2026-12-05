"""Normaliza los insumos RAW de la auditoría post-Fase 0 y registra los dataset_id resultantes.

No descarga nada nuevo si la capa RAW ya contiene los archivos (verificados por SHA-256).
Salida: audits/evidence/AUD-0002_datasets.json (mapa nombre lógico -> dataset_id).

Uso: uv run python audits/scripts/build_audit_datasets.py
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from oracle.ingestion.pipeline import ingest_binance, ingest_binance_um
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "audits" / "evidence" / "AUD-0002_datasets.json"
W0, W1 = date(2024, 1, 1), date(2024, 1, 7)


def main() -> None:
    ws = Workspace.open(ROOT)
    built: dict[str, dict[str, object]] = {}

    def keep(name: str, m) -> None:  # type: ignore[no-untyped-def]
        built[name] = {
            "dataset_id": m.dataset_id,
            "rows": m.n_rows,
            "first": m.time_start,
            "last": m.time_end,
            "quality": m.quality_status,
        }
        print(name, m.dataset_id, m.n_rows, m.quality_status, flush=True)

    for sym in ("BTCUSDT", "ETHUSDT"):
        keep(
            f"spot_klines_1m_{sym}_2024W01",
            ingest_binance(ws, symbol=sym, data_type="klines", start=W0, end=W1),
        )
        keep(
            f"spot_aggTrades_{sym}_2024W01",
            ingest_binance(ws, symbol=sym, data_type="aggTrades", start=W0, end=W1),
        )
        for kind in ("indexPriceKlines", "markPriceKlines"):
            suffix = "INDEX" if kind == "indexPriceKlines" else "MARK"
            keep(
                f"um_{kind}_1m_{sym}_2024W01",
                ingest_binance_um(ws, asset=f"{sym}_PERP_{suffix}", kind=kind, start=W0, end=W1),
            )
        keep(
            f"um_klines_15m_{sym}_PERP_2022_2025",
            ingest_binance_um(
                ws,
                asset=f"{sym}_PERP",
                kind="klines_monthly",
                start=date(2022, 1, 1),
                end=date(2025, 12, 31),
                interval="15m",
            ),
        )
        keep(
            f"um_funding_{sym}_PERP_2022_2025",
            ingest_binance_um(
                ws,
                asset=f"{sym}_PERP",
                kind="fundingRate_monthly",
                start=date(2022, 1, 1),
                end=date(2025, 12, 31),
            ),
        )
    keep(
        "um_bookTicker_BTCUSDT_PERP_2024-01-02",
        ingest_binance_um(
            ws,
            asset="BTCUSDT_PERP",
            kind="bookTicker",
            start=date(2024, 1, 2),
            end=date(2024, 1, 2),
        ),
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(built, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()

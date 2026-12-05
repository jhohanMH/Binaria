"""AUD-0006 (diagnóstico posterior, NO prerregistrado): ¿las discrepancias de agregación del
paquete subido son del paquete o de Binance? Compara las velas de 1h del paquete con los
archivos ORIGINALES de 1h de Binance (UM, mensuales) en los meses afectados, y ambas con la
agregación de las velas de 15m originales.

Uso: uv run python audits/scripts/aud0006_diagnostic_1h.py <ruta_zip>
"""

from __future__ import annotations

import io
import json
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import polars as pl

from oracle.domain import Market, UseCase
from oracle.ingestion import binance_vision as bv
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[2]
DATASETS = json.loads((ROOT / "audits/evidence/AUD-0002_datasets.json").read_text(encoding="utf-8"))
OUT = ROOT / "audits" / "evidence" / "AUD-0006b_hourly_diagnostic.json"
CASES = [("BTCUSDT", "2023-11"), ("BTCUSDT", "2025-01"), ("ETHUSDT", "2025-01")]


def main(zip_path: str) -> None:
    ws = Workspace.open(ROOT)
    client = bv.HttpClient(ws.cfg.settings.network)
    z = zipfile.ZipFile(io.BytesIO(Path(zip_path).read_bytes()))
    out = {}
    for sym, ym in CASES:
        url = f"{bv.BASE_URL}/futures/um/monthly/klines/{sym}/1h/{sym}-1h-{ym}.zip"
        fname = url.rsplit("/", 1)[1]
        rec = ws.raw.find(
            market=Market.REAL,
            source=bv.SOURCE,
            asset=f"{sym}_PERP",
            data_type="um_monthly_klines_1h",
            filename=fname,
        )
        if rec is None:
            dl = bv.fetch_verified(client, url)
            rec = ws.raw.put_bytes(
                dl.content,
                market=Market.REAL,
                source=bv.SOURCE,
                asset=f"{sym}_PERP",
                data_type="um_monthly_klines_1h",
                filename=fname,
                source_url=url,
                upstream_sha256=dl.sha256,
            )
        b1h = bv.parse_klines(
            ws.raw.read_bytes(rec), f"{sym}_PERP", "1h", venue=bv.VENUE_UM
        ).select(
            pl.col("ts_open").dt.epoch("ms").alias("open_time_ms"),
            "open",
            "high",
            "low",
            "close",
            pl.col("n_trades").alias("trades_binance_1h"),
            pl.col("volume_base").alias("volume_binance_1h"),
        )
        u = pl.read_csv(
            io.BytesIO(z.read(f"BTC_ETH_perpetuo_2022-2025/{sym}_perp_1h_2022-2025.csv"))
        )
        j = u.join(b1h, on="open_time_ms", how="inner", suffix="_b")
        diff = j.filter(
            (pl.col("trades") != pl.col("trades_binance_1h"))
            | (pl.col("close") != pl.col("close_b"))
            | (pl.col("volume") != pl.col("volume_binance_1h"))
        )
        b15 = ws.datasets.load(
            DATASETS[f"um_klines_15m_{sym}_PERP_2022_2025"]["dataset_id"],
            purpose="methodology",
            use=UseCase.METHODOLOGY,
        ).sort("ts_open")
        agg = (
            b15.group_by_dynamic("ts_open", every="1h", closed="left", label="left")
            .agg(pl.col("n_trades").sum().alias("trades_15m_sum"))
            .with_columns(pl.col("ts_open").dt.epoch("ms").alias("open_time_ms"))
        )
        k = b1h.join(agg, on="open_time_ms").filter(
            pl.col("trades_binance_1h") != pl.col("trades_15m_sum")
        )
        out[f"{sym}_{ym}"] = {
            "binance_1h_raw": rec.relpath,
            "rows_compared": j.height,
            "user_vs_binance_1h_mismatches": diff.height,
            "binance_1h_vs_binance_15m_sum_mismatches": [
                {
                    "hour_utc": str(datetime.fromtimestamp(r["open_time_ms"] / 1000, UTC)),
                    "trades_1h": r["trades_binance_1h"],
                    "trades_15m_sum": r["trades_15m_sum"],
                }
                for r in k.iter_rows(named=True)
            ],
        }
        print(
            sym,
            ym,
            out[f"{sym}_{ym}"]["user_vs_binance_1h_mismatches"],
            len(out[f"{sym}_{ym}"]["binance_1h_vs_binance_15m_sum_mismatches"]),
            flush=True,
        )
    OUT.write_text(
        json.dumps(
            {
                "audit": "AUD-0006b",
                "preregistered": False,
                "run_at": datetime.now(UTC).isoformat(),
                "code_version": code_version(ROOT),
                "results": out,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main(sys.argv[1])

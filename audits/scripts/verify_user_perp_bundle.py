"""AUD-0006 — Verificación independiente del paquete subido por el usuario
``BTC_ETH_perpetuo_2022-2025.zip`` (CSV ya procesados, de procedencia declarada pero no
verificada) contra los archivos ORIGINALES de data.binance.vision descargados por ORACLE.

Diseño:
1. El ZIP del usuario se guarda tal cual en la capa RAW (fuente ``user_upload``).
2. Se comprueban las huellas SHA-256 de los CSV frente a las declaradas en LEEME.txt.
3. 15m y funding: comparación fila a fila, campo a campo, con los datasets normalizados desde
   los originales de Binance (verificados por su CHECKSUM oficial).
4. 1h, 4h, 8h y 1d: coherencia de agregación con las velas de 15m verificadas (OHLC y número de
   operaciones exactos; volúmenes con tolerancia relativa 1e-9). Esto verifica coherencia, no
   identidad literal con los archivos 1h/4h/8h/1d de Binance (no descargados).
Se leen SOLO filas < 2026-01-01 (comprobado: el paquete no contiene filas de 2026).

Uso: uv run python audits/scripts/verify_user_perp_bundle.py <ruta_zip>
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import polars as pl

from oracle.domain import Market, UseCase
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "audits" / "evidence" / "AUD-0006_user_perp_bundle.json"
DATASETS = json.loads((ROOT / "audits/evidence/AUD-0002_datasets.json").read_text(encoding="utf-8"))
PREFIX = "BTC_ETH_perpetuo_2022-2025/"
BAR_COLS = [
    "open",
    "high",
    "low",
    "close",
    "volume",
    "quote_volume",
    "trades",
    "taker_buy_volume",
    "taker_buy_quote_volume",
]


def main(zip_path: str) -> None:
    ws = Workspace.open(ROOT)
    blob = Path(zip_path).read_bytes()
    rec = ws.raw.put_bytes(
        blob,
        market=Market.REAL,
        source="user_upload",
        asset="BTC_ETH_PERP_BUNDLE",
        data_type="csv_bundle",
        filename="BTC_ETH_perpetuo_2022-2025.zip",
    )
    z = zipfile.ZipFile(io.BytesIO(ws.raw.read_bytes(rec)))
    readme = z.read(PREFIX + "LEEME.txt").decode("utf-8")
    declared = dict((name, h) for h, name in re.findall(r"([0-9a-f]{64})\s+(\S+\.csv)", readme))
    res: dict[str, Any] = {"raw_record": rec.relpath, "zip_sha256": rec.sha256, "files": {}}

    def csv(name: str) -> pl.DataFrame:
        return pl.read_csv(io.BytesIO(z.read(PREFIX + name)), infer_schema_length=0)

    for name in sorted(n.removeprefix(PREFIX) for n in z.namelist() if n.endswith(".csv")):
        res["files"][name] = {
            "sha256_matches_leeme": hashlib.sha256(z.read(PREFIX + name)).hexdigest()
            == declared.get(name)
        }

    for sym in ("BTCUSDT", "ETHUSDT"):
        ref15 = ws.datasets.load(
            DATASETS[f"um_klines_15m_{sym}_PERP_2022_2025"]["dataset_id"],
            use=UseCase.HISTORICAL_RESEARCH,
            holdout="exclude",
        )
        # holdout="exclude" retira SOLO la semana sandbox del 2024-01-01..07; se compara aparte.
        ref15_all = ws.datasets.load(
            DATASETS[f"um_klines_15m_{sym}_PERP_2022_2025"]["dataset_id"],
            purpose="methodology",
            use=UseCase.METHODOLOGY,
        )
        ref = ref15_all.select(
            pl.col("ts_open").dt.epoch("ms").alias("open_time_ms"),
            "open",
            "high",
            "low",
            "close",
            pl.col("volume_base").alias("volume"),
            pl.col("volume_quote").alias("quote_volume"),
            pl.col("n_trades").alias("trades"),
            pl.col("taker_buy_base").alias("taker_buy_volume"),
            pl.col("taker_buy_quote").alias("taker_buy_quote_volume"),
        )
        user = (
            csv(f"{sym}_perp_15m_2022-2025.csv")
            .select(
                pl.col("open_time_ms").cast(pl.Int64),
                *[pl.col(c).cast(pl.Float64) for c in BAR_COLS],
            )
            .with_columns(pl.col("trades").cast(pl.Int64))
        )
        j = user.join(ref, on="open_time_ms", how="full", suffix="_ref", coalesce=True)
        mism = {c: int(j.filter(pl.col(c) != pl.col(f"{c}_ref")).height) for c in BAR_COLS}
        res["files"][f"{sym}_perp_15m_2022-2025.csv"].update(
            rows_user=user.height,
            rows_binance=ref.height,
            only_in_user=int(j["open_ref"].null_count()),
            only_in_binance=int(j["open"].null_count()),
            field_mismatches=mism,
            research_rows_outside_sandbox=ref15.height,
        )
        # Funding
        fref = ws.datasets.load(
            DATASETS[f"um_funding_{sym}_PERP_2022_2025"]["dataset_id"],
            purpose="methodology",
            use=UseCase.METHODOLOGY,
        ).select(
            pl.col("ts").dt.epoch("ms").alias("calc_time_ms"),
            "funding_interval_hours",
            "funding_rate",
        )
        fu = csv(f"{sym}_perp_funding_2022-2025.csv").select(
            pl.col("calc_time_ms").cast(pl.Int64),
            pl.col("funding_interval_hours").cast(pl.Int32),
            pl.col("funding_rate").cast(pl.Float64),
        )
        fj = fu.join(fref, on="calc_time_ms", how="full", suffix="_ref", coalesce=True)
        res["files"][f"{sym}_perp_funding_2022-2025.csv"].update(
            rows_user=fu.height,
            rows_binance=fref.height,
            only_in_user=int(fj["funding_rate_ref"].null_count()),
            only_in_binance=int(fj["funding_rate"].null_count()),
            rate_mismatches=int(
                fj.filter(pl.col("funding_rate") != pl.col("funding_rate_ref")).height
            ),
            interval_mismatches=int(
                fj.filter(
                    pl.col("funding_interval_hours") != pl.col("funding_interval_hours_ref")
                ).height
            ),
        )
        # Agregaciones
        base = ref15_all.sort("ts_open")
        for label, every in (("1h", "1h"), ("4h", "4h"), ("8h", "8h"), ("1d", "1d")):
            agg = (
                base.group_by_dynamic("ts_open", every=every, closed="left", label="left")
                .agg(
                    pl.col("open").first(),
                    pl.col("high").max(),
                    pl.col("low").min(),
                    pl.col("close").last(),
                    pl.col("volume_base").sum().alias("volume"),
                    pl.col("volume_quote").sum().alias("quote_volume"),
                    pl.col("n_trades").sum().alias("trades"),
                    pl.col("taker_buy_base").sum().alias("taker_buy_volume"),
                    pl.col("taker_buy_quote").sum().alias("taker_buy_quote_volume"),
                )
                .with_columns(pl.col("ts_open").dt.epoch("ms").alias("open_time_ms"))
                .drop("ts_open")
            )
            u = (
                csv(f"{sym}_perp_{label}_2022-2025.csv")
                .select(
                    pl.col("open_time_ms").cast(pl.Int64),
                    *[pl.col(c).cast(pl.Float64) for c in BAR_COLS],
                )
                .with_columns(pl.col("trades").cast(pl.Int64))
            )
            jj = u.join(agg, on="open_time_ms", how="full", suffix="_agg", coalesce=True)
            exact = {
                c: int(jj.filter(pl.col(c) != pl.col(f"{c}_agg")).height)
                for c in ("open", "high", "low", "close", "trades")
            }
            approx = {
                c: int(
                    jj.filter(
                        (pl.col(c) - pl.col(f"{c}_agg")).abs() > 1e-9 * pl.col(c).abs().clip(1e-12)
                    ).height
                )
                for c in ("volume", "quote_volume", "taker_buy_volume", "taker_buy_quote_volume")
            }
            res["files"][f"{sym}_perp_{label}_2022-2025.csv"].update(
                rows_user=u.height,
                rows_from_15m=agg.height,
                only_in_user=int(jj["open_agg"].null_count()),
                only_in_15m=int(jj["open"].null_count()),
                exact_field_mismatches=exact,
                volume_mismatches_rel1e9=approx,
            )
        print(sym, "ok", flush=True)
    payload = {
        "audit": "AUD-0006",
        "run_at": datetime.now(UTC).isoformat(),
        "code_version": code_version(ROOT),
        "provenance_claim": "LEEME.txt: data.binance.vision USD-M mensual; 576/576 checksums correctos "
        "(afirmación del autor del paquete, no verificada por ORACLE)",
        "results": res,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])

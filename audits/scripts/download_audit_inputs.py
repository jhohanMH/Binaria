"""Descarga a la capa RAW (verificada por SHA-256) los insumos de la auditoría post-Fase 0.

Solo descarga y almacena bytes originales; no normaliza ni analiza. Todas las fechas están en
2022-01 … 2025-12 (fuera de las ventanas protegidas de 2026). Reutiliza lo ya almacenado.

Uso: uv run python audits/scripts/download_audit_inputs.py
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

from oracle.domain import Market
from oracle.ingestion import binance_vision as bv
from oracle.workspace import Workspace

B = bv.BASE_URL


def plan() -> list[tuple[str, str, str]]:
    """(url, asset_id, raw_data_type)."""
    items: list[tuple[str, str, str]] = []
    for d in bv.days(date(2024, 1, 1), date(2024, 1, 7)):
        ds = f"{d:%Y-%m-%d}"
        for sym in ("BTCUSDT", "ETHUSDT"):
            items.append(
                (f"{B}/spot/daily/aggTrades/{sym}/{sym}-aggTrades-{ds}.zip", sym, "spot_aggTrades")
            )
            items.append(
                (
                    f"{B}/futures/um/daily/indexPriceKlines/{sym}/1m/{sym}-1m-{ds}.zip",
                    f"{sym}_PERP_INDEX",
                    "um_daily_indexPriceKlines_1m",
                )
            )
            items.append(
                (
                    f"{B}/futures/um/daily/markPriceKlines/{sym}/1m/{sym}-1m-{ds}.zip",
                    f"{sym}_PERP_MARK",
                    "um_daily_markPriceKlines_1m",
                )
            )
    items.append(
        (
            f"{B}/futures/um/daily/bookTicker/BTCUSDT/BTCUSDT-bookTicker-2024-01-02.zip",
            "BTCUSDT_PERP",
            "um_daily_bookTicker",
        )
    )
    for year in range(2022, 2026):
        for month in range(1, 13):
            ym = f"{year}-{month:02d}"
            for sym in ("BTCUSDT", "ETHUSDT"):
                items.append(
                    (
                        f"{B}/futures/um/monthly/klines/{sym}/15m/{sym}-15m-{ym}.zip",
                        f"{sym}_PERP",
                        "um_monthly_klines_15m",
                    )
                )
                items.append(
                    (
                        f"{B}/futures/um/monthly/fundingRate/{sym}/{sym}-fundingRate-{ym}.zip",
                        f"{sym}_PERP",
                        "um_monthly_fundingRate",
                    )
                )
    return items


def main() -> int:
    ws = Workspace.open(Path(__file__).resolve().parents[2])
    client = bv.HttpClient(ws.cfg.settings.network)
    todo = plan()
    done = reused = 0
    for i, (url, asset, dtype) in enumerate(todo, 1):
        fname = url.rsplit("/", 1)[1]
        if ws.raw.find(
            market=Market.REAL, source=bv.SOURCE, asset=asset, data_type=dtype, filename=fname
        ):
            reused += 1
            continue
        dl = bv.fetch_verified(client, url)
        ws.raw.put_bytes(
            dl.content,
            market=Market.REAL,
            source=bv.SOURCE,
            asset=asset,
            data_type=dtype,
            filename=fname,
            source_url=url,
            upstream_sha256=dl.sha256,
        )
        done += 1
        print(f"[{i}/{len(todo)}] {fname} {len(dl.content)} B", flush=True)
    print(f"FIN: descargados={done} reutilizados={reused} total={len(todo)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

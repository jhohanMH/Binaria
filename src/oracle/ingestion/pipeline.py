"""Flujos de ingesta: fuente -> RAW inmutable -> normalizado versionado + informe de calidad."""

from __future__ import annotations

from datetime import date
from typing import Literal

import polars as pl

from oracle.domain import Market
from oracle.ingestion import binance_vision as bv
from oracle.logging_setup import get_logger
from oracle.quality.validators import QualityParams, assess
from oracle.schemas import REAL_BARS, REAL_TRADES
from oracle.storage.datasets import DatasetManifest
from oracle.workspace import Workspace

log = get_logger("ingestion.pipeline")

BinanceDataType = Literal["klines", "aggTrades"]


def ingest_binance(
    ws: Workspace,
    *,
    symbol: str,
    data_type: BinanceDataType,
    start: date,
    end: date,
    interval: str = "1m",
    client: bv.HttpClient | None = None,
) -> DatasetManifest:
    """Descarga (o reutiliza de RAW) los días [start, end] y crea un dataset normalizado.

    Los días se concatenan en orden de calendario SIN reordenar filas: si la fuente tuviera
    desorden temporal, el validador lo detecta en lugar de ocultarlo.
    """
    asset_cfg = ws.cfg.markets.get(Market.REAL, symbol)
    if asset_cfg.source != bv.SOURCE:
        raise ValueError(f"{symbol} no está configurado con la fuente {bv.SOURCE}")
    http = client or bv.HttpClient(ws.cfg.settings.network)
    raw_type = f"spot_klines_{interval}" if data_type == "klines" else "spot_aggTrades"
    frames: list[pl.DataFrame] = []
    parents: list[str] = []
    for day in bv.days(start, end):
        url = (
            bv.klines_url(symbol, interval, day)
            if data_type == "klines"
            else bv.aggtrades_url(symbol, day)
        )
        filename = url.rsplit("/", 1)[1]
        rec = ws.raw.find(
            market=Market.REAL,
            source=bv.SOURCE,
            asset=symbol,
            data_type=raw_type,
            filename=filename,
        )
        if rec is None:
            dl = bv.fetch_verified(http, url)
            rec = ws.raw.put_bytes(
                dl.content,
                market=Market.REAL,
                source=bv.SOURCE,
                asset=symbol,
                data_type=raw_type,
                filename=filename,
                source_url=url,
                upstream_sha256=dl.sha256,
            )
        content = ws.raw.read_bytes(rec)  # se parsea lo almacenado (verificado), no lo descargado
        frames.append(
            bv.parse_klines(content, symbol, interval)
            if data_type == "klines"
            else bv.parse_aggtrades(content, symbol)
        )
        parents.append(f"raw:{rec.sha256}:{rec.relpath}")
        log.info(
            "day_parsed",
            extra={"symbol": symbol, "day": day.isoformat(), "rows": frames[-1].height},
        )

    df = pl.concat(frames, how="vertical")
    if data_type == "klines":
        schema, params = REAL_BARS, QualityParams()
        transform = (
            f"binance_vision.parse_klines(interval={interval}) v1; "
            "concatenación diaria sin reordenar"
        )
    else:
        schema, params = REAL_TRADES, QualityParams(stale_seconds=60.0)
        transform = "binance_vision.parse_aggtrades v1; concatenación diaria sin reordenar"
    report = assess(df, schema, params)
    return ws.datasets.write(df, schema, parents=parents, transform=transform, quality=report)

"""Flujos de ingesta: fuente -> RAW inmutable -> normalizado versionado + informe de calidad.

Versión 2 (AUD-0001/DEC-015, DEC-016):
* Antes de descargar se comprueba la licencia de la fuente y si el rango toca ventanas
  protegidas. Tocar holdout, exclusión o prueba prospectiva exige autorización explícita y queda
  registrado; en ese caso el informe de calidad se SELLA (sin ejemplos de filas).
* Los días o meses se concatenan en orden de calendario SIN reordenar filas: si la fuente
  tuviera desorden temporal, el validador lo detecta en lugar de ocultarlo.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal

import polars as pl

from oracle.domain import Market, PriceType, UseCase, VolumeType
from oracle.ingestion import binance_vision as bv
from oracle.logging_setup import get_logger
from oracle.quality.validators import QualityParams, assess
from oracle.schemas import (
    REAL_BARS,
    REAL_FUNDING,
    REAL_POSITIONING,
    REAL_PREMIUM,
    REAL_QUOTES,
    REAL_TRADES,
    TableSchema,
)
from oracle.storage.datasets import DatasetManifest
from oracle.workspace import Workspace

log = get_logger("ingestion.pipeline")

BinanceDataType = Literal["klines", "aggTrades"]
UMKind = Literal[
    "klines_monthly",
    "fundingRate_monthly",
    "indexPriceKlines",
    "markPriceKlines",
    "bookTicker",
    "metrics_daily",
    "premiumIndexKlines_monthly",
]


def _guard(
    ws: Workspace,
    *,
    first_day: date,
    last_day: date,
    context: str,
    allow_windows: Sequence[str],
    reason: str | None,
) -> bool:
    """Licencia + ventanas protegidas. Devuelve True si el informe debe sellarse."""
    ws.cfg.licenses.check(bv.SOURCE, UseCase.HISTORICAL_RESEARCH)
    first = datetime.combine(first_day, time(), UTC)
    last = datetime.combine(last_day, time(), UTC) + timedelta(days=1) - timedelta(microseconds=1)
    hits = ws.holdout.check_range(
        Market.REAL, first, last, context=context, reason=reason, allow_windows=allow_windows
    )
    return bool(hits)


def _months(start: date, end: date) -> Iterable[date]:
    d = date(start.year, start.month, 1)
    while d <= end:
        yield d
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)


@dataclass(frozen=True)
class _Plan:
    schema: TableSchema
    raw_type: str
    urls: list[str]
    parse: Callable[[bytes], pl.DataFrame]
    params: QualityParams
    transform: str


def _run(
    ws: Workspace, plan: _Plan, asset: str, sealed: bool, client: bv.HttpClient | None
) -> DatasetManifest:
    http = client or bv.HttpClient(ws.cfg.settings.network)
    frames: list[pl.DataFrame] = []
    parents: list[str] = []
    for url in plan.urls:
        filename = url.rsplit("/", 1)[1]
        rec = ws.raw.find(
            market=Market.REAL,
            source=bv.SOURCE,
            asset=asset,
            data_type=plan.raw_type,
            filename=filename,
        )
        if rec is None:
            dl = bv.fetch_verified(http, url)
            rec = ws.raw.put_bytes(
                dl.content,
                market=Market.REAL,
                source=bv.SOURCE,
                asset=asset,
                data_type=plan.raw_type,
                filename=filename,
                source_url=url,
                upstream_sha256=dl.sha256,
            )
        content = ws.raw.read_bytes(rec)  # se parsea lo almacenado (verificado), no lo descargado
        frames.append(plan.parse(content))
        parents.append(f"raw:{rec.sha256}:{rec.relpath}")
        log.info("file_parsed", extra={"asset": asset, "file": filename, "rows": frames[-1].height})
    df = pl.concat(frames, how="vertical")
    params = plan.params
    if sealed:
        params = replace(params, max_examples=0)
    report = assess(df, plan.schema, params)
    transform = plan.transform + ("; informe SELLADO (ventana protegida)" if sealed else "")
    return ws.datasets.write(df, plan.schema, parents=parents, transform=transform, quality=report)


def ingest_binance(
    ws: Workspace,
    *,
    symbol: str,
    data_type: BinanceDataType,
    start: date,
    end: date,
    interval: str = "1m",
    client: bv.HttpClient | None = None,
    allow_windows: Sequence[str] = (),
    reason: str | None = None,
    monthly: bool = False,
) -> DatasetManifest:
    """Spot: descarga (o reutiliza de RAW) los días [start, end] y crea un dataset normalizado.

    Con ``monthly=True`` (solo velas) usa los archivos MENSUALES de los meses que tocan
    [start, end]; la comprobación de ventanas cubre los meses completos.
    """
    asset_cfg = ws.cfg.markets.get(Market.REAL, symbol)
    if asset_cfg.source != bv.SOURCE:
        raise ValueError(f"{symbol} no está configurado con la fuente {bv.SOURCE}")
    if monthly:
        if data_type != "klines":
            raise ValueError("la ingesta mensual de spot solo admite velas")
        months = list(_months(start, end))
        last_day = date(
            months[-1].year + (months[-1].month == 12), months[-1].month % 12 + 1, 1
        ) - timedelta(days=1)
        sealed = _guard(
            ws,
            first_day=months[0],
            last_day=last_day,
            context=f"ingest_binance {symbol} {data_type} mensual",
            allow_windows=allow_windows,
            reason=reason,
        )
        plan = _Plan(
            REAL_BARS,
            f"spot_monthly_klines_{interval}",
            [bv.klines_month_url(symbol, interval, m) for m in months],
            lambda c: bv.parse_klines(c, symbol, interval),
            QualityParams(),
            f"binance_vision.parse_klines(interval={interval}) v1; concatenación mensual "
            "sin reordenar",
        )
        return _run(ws, plan, symbol, sealed, client)
    sealed = _guard(
        ws,
        first_day=start,
        last_day=end,
        context=f"ingest_binance {symbol} {data_type}",
        allow_windows=allow_windows,
        reason=reason,
    )
    day_list = list(bv.days(start, end))
    if data_type == "klines":
        plan = _Plan(
            REAL_BARS,
            f"spot_klines_{interval}",
            [bv.klines_url(symbol, interval, d) for d in day_list],
            lambda c: bv.parse_klines(c, symbol, interval),
            QualityParams(),
            f"binance_vision.parse_klines(interval={interval}) v1; concatenación diaria "
            "sin reordenar",
        )
    else:
        plan = _Plan(
            REAL_TRADES,
            "spot_aggTrades",
            [bv.aggtrades_url(symbol, d) for d in day_list],
            lambda c: bv.parse_aggtrades(c, symbol),
            QualityParams(stale_seconds=60.0),
            "binance_vision.parse_aggtrades v1; concatenación diaria sin reordenar",
        )
    return _run(ws, plan, symbol, sealed, client)


def ingest_binance_um(
    ws: Workspace,
    *,
    asset: str,
    kind: UMKind,
    start: date,
    end: date,
    interval: str = "15m",
    client: bv.HttpClient | None = None,
    allow_windows: Sequence[str] = (),
    reason: str | None = None,
) -> DatasetManifest:
    """Futuros perpetuos USD-M (instrumento distinto del spot; activos con sufijo ``_PERP``).

    ``asset`` es el identificador de ORACLE: ``BTCUSDT_PERP`` (velas, funding, bookTicker),
    ``BTCUSDT_PERP_INDEX`` (índice) o ``BTCUSDT_PERP_MARK`` (precio de marca).
    """
    asset_cfg = ws.cfg.markets.get(Market.REAL, asset)
    if asset_cfg.source != bv.SOURCE or asset_cfg.venue != bv.VENUE_UM:
        raise ValueError(f"{asset} no está configurado como futuro USD-M de {bv.SOURCE}")
    symbol = asset.split("_", maxsplit=1)[0]
    if kind in ("klines_monthly", "fundingRate_monthly", "premiumIndexKlines_monthly"):
        months = list(_months(start, end))
        last_day = date(
            months[-1].year + (months[-1].month == 12), months[-1].month % 12 + 1, 1
        ) - timedelta(days=1)
        sealed = _guard(
            ws,
            first_day=months[0],
            last_day=last_day,
            context=f"ingest_binance_um {asset} {kind}",
            allow_windows=allow_windows,
            reason=reason,
        )
    else:
        sealed = _guard(
            ws,
            first_day=start,
            last_day=end,
            context=f"ingest_binance_um {asset} {kind}",
            allow_windows=allow_windows,
            reason=reason,
        )
    b = bv.BASE_URL + "/futures/um"
    if kind == "klines_monthly":
        plan = _Plan(
            REAL_BARS,
            f"um_monthly_klines_{interval}",
            [
                f"{b}/monthly/klines/{symbol}/{interval}/{symbol}-{interval}-{m:%Y-%m}.zip"
                for m in months
            ],
            lambda c: bv.parse_klines(c, asset, interval, venue=bv.VENUE_UM),
            QualityParams(),
            f"binance_vision.parse_klines(UM, {interval}) v1; mensual",
        )
    elif kind == "fundingRate_monthly":
        plan = _Plan(
            REAL_FUNDING,
            "um_monthly_fundingRate",
            [
                f"{b}/monthly/fundingRate/{symbol}/{symbol}-fundingRate-{m:%Y-%m}.zip"
                for m in months
            ],
            lambda c: bv.parse_funding(c, asset),
            QualityParams(),
            "binance_vision.parse_funding v1; mensual",
        )
    elif kind == "premiumIndexKlines_monthly":
        plan = _Plan(
            REAL_PREMIUM,
            f"um_monthly_premiumIndexKlines_{interval}",
            [
                f"{b}/monthly/premiumIndexKlines/{symbol}/{interval}/"
                f"{symbol}-{interval}-{m:%Y-%m}.zip"
                for m in months
            ],
            lambda c: bv.parse_premium_klines(c, asset, interval),
            QualityParams(),
            f"binance_vision.parse_premium_klines({interval}) v1; mensual",
        )
    elif kind == "metrics_daily":
        plan = _Plan(
            REAL_POSITIONING,
            "um_daily_metrics",
            [
                f"{b}/daily/metrics/{symbol}/{symbol}-metrics-{d:%Y-%m-%d}.zip"
                for d in bv.days(start, end)
            ],
            lambda c: bv.parse_metrics(c, asset),
            QualityParams(),
            "binance_vision.parse_metrics v2; diaria; ratios vacías como nulos; filas de cada día "
            "ordenadas por ts si el origen no es cronológico y no hay duplicados (DEC-040)",
        )
    elif kind in ("indexPriceKlines", "markPriceKlines"):
        plan = _Plan(
            REAL_BARS,
            f"um_daily_{kind}_1m",
            [
                f"{b}/daily/{kind}/{symbol}/1m/{symbol}-1m-{d:%Y-%m-%d}.zip"
                for d in bv.days(start, end)
            ],
            lambda c: bv.parse_klines(
                c,
                asset,
                "1m",
                venue=bv.VENUE_UM,
                price_type=PriceType.REFERENCE,
                volume_type=VolumeType.NONE,
            ),
            QualityParams(),
            f"binance_vision.parse_klines({kind}, 1m) v1; diaria",
        )
    else:
        plan = _Plan(
            REAL_QUOTES,
            "um_daily_bookTicker",
            [
                f"{b}/daily/bookTicker/{symbol}/{symbol}-bookTicker-{d:%Y-%m-%d}.zip"
                for d in bv.days(start, end)
            ],
            lambda c: bv.parse_book_ticker(c, asset),
            QualityParams(stale_seconds=60.0),
            "binance_vision.parse_book_ticker v1; diaria; reordenado por "
            "(transaction_time, update_id) "
            "si el origen no es cronológico y la secuencia lo confirma (DEC-020)",
        )
    return _run(ws, plan, asset, sealed, client)


def _month_end(m: date) -> date:
    return date(m.year + (m.month == 12), m.month % 12 + 1, 1) - timedelta(days=1)


def ingest_binance_klines_monthly(
    ws: Workspace,
    *,
    symbol: str,
    interval: str,
    start: date,
    end: date,
    client: bv.HttpClient | None = None,
    allow_windows: Sequence[str] = (),
    reason: str | None = None,
) -> list[DatasetManifest]:
    """Spot klines con UN dataset por mes natural (memoria acotada; DEV_DATA_PLAN §5).

    Los meses completos usan el archivo mensual de Binance Vision; los meses parciales del rango
    usan los archivos diarios. Cada mes pasa por la misma guarda de licencia y ventanas: tocar una
    ventana protegida exige nombrarla en ``allow_windows`` y dar un ``reason`` (acceso auditado).
    """
    asset_cfg = ws.cfg.markets.get(Market.REAL, symbol)
    if asset_cfg.source != bv.SOURCE or asset_cfg.venue != bv.VENUE:
        raise ValueError(f"{symbol} no está configurado como spot de {bv.SOURCE}")
    if interval not in bv.INTERVAL_SECONDS:
        raise ValueError(f"intervalo no soportado: {interval}")
    manifests: list[DatasetManifest] = []
    for m in _months(start, end):
        first, last = max(start, m), min(end, _month_end(m))
        sealed = _guard(
            ws,
            first_day=first,
            last_day=last,
            context=f"ingest_binance_klines_monthly {symbol} {interval} {m:%Y-%m}",
            allow_windows=allow_windows,
            reason=reason,
        )
        if first == m and last == _month_end(m):
            urls = [
                f"{bv.BASE_URL}/spot/monthly/klines/{symbol}/{interval}/"
                f"{symbol}-{interval}-{m:%Y-%m}.zip"
            ]
        else:
            urls = [bv.klines_url(symbol, interval, d) for d in bv.days(first, last)]
        plan = _Plan(
            REAL_BARS,
            f"spot_klines_{interval}",
            urls,
            functools.partial(bv.parse_klines, symbol=symbol, interval=interval),
            QualityParams(),
            f"binance_vision.parse_klines(interval={interval}) v1; un dataset por mes "
            f"({first.isoformat()}..{last.isoformat()})",
        )
        manifests.append(_run(ws, plan, symbol, sealed, client))
        log.info(
            "month_ingested",
            extra={"symbol": symbol, "month": f"{m:%Y-%m}", "dataset_id": manifests[-1].dataset_id},
        )
    return manifests

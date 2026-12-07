"""Importador del archivo público de Binance (https://data.binance.vision).

Fuente: repositorio oficial ``binance/binance-public-data``. Términos verificados el 2026-12-05
(``TERMS_AND_CONDITIONS.md``, "Last Updated: August 26, 2026"): licencia CC BY-NC-SA 4.0;
uso permitido para investigación y backtesting personal no productivo (§4.1); PROHIBIDO su uso
para ejecución de trading en vivo o distribución de señales (§4.2) y el scraping que eluda límites
de tasa (§7.2). ORACLE lo usa exclusivamente para investigación histórica.

Formato (README oficial): ZIP con un CSV por día; cada ZIP tiene un ``.CHECKSUM`` SHA-256.
Desde 2025-01-01 los timestamps SPOT están en microsegundos (antes, milisegundos).
Los klines NO contienen bid/ask: son precios de operaciones (LAST_TRADE).
"""

from __future__ import annotations

import http.client
import io
import re
import time
import urllib.error
import urllib.request
import zipfile
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

import polars as pl

from oracle.config import NetworkCfg
from oracle.domain import Market, PriceType, VolumeType
from oracle.logging_setup import get_logger
from oracle.schemas import (
    REAL_BARS,
    REAL_FUNDING,
    REAL_POSITIONING,
    REAL_PREMIUM,
    REAL_QUOTES,
    REAL_TRADES,
    DType,
    validate_frame,
)
from oracle.storage.raw_store import IntegrityError, sha256_bytes

log = get_logger("ingestion.binance_vision")

BASE_URL = "https://data.binance.vision/data"
SOURCE = "binance_vision"
VENUE = "BINANCE_SPOT"
VENUE_UM = "BINANCE_USDM_FUTURES"  # perpetuos USDⓈ-M: instrumento distinto del spot
INTERVAL_SECONDS = {
    "1s": 1,
    "1m": 60,
    "3m": 180,
    "5m": 300,
    "15m": 900,
    "30m": 1800,
    "1h": 3600,
    "2h": 7200,
    "4h": 14400,
    "8h": 28800,
    "1d": 86400,
}
_US_THRESHOLD = 10**14  # epoch en µs (~1.7e15) vs ms (~1.7e12)


class SourceUnavailableError(RuntimeError):
    """El archivo no existe en la fuente (p. ej. día aún no publicado)."""


class RateLimitedError(RuntimeError):
    """La fuente pidió reducir la frecuencia: se detiene la descarga (no se elude)."""


# ------------------------------------------------------------------------------ URLs
def klines_url(symbol: str, interval: str, day: date) -> str:
    _check_symbol(symbol)
    if interval not in INTERVAL_SECONDS:
        raise ValueError(f"intervalo no soportado: {interval}")
    return (
        f"{BASE_URL}/spot/daily/klines/{symbol}/{interval}/{symbol}-{interval}-{day:%Y-%m-%d}.zip"
    )


def klines_month_url(symbol: str, interval: str, month: date) -> str:
    """Archivo mensual de velas spot (``month`` = primer día del mes)."""
    _check_symbol(symbol)
    if interval not in INTERVAL_SECONDS:
        raise ValueError(f"intervalo no soportado: {interval}")
    return (
        f"{BASE_URL}/spot/monthly/klines/{symbol}/{interval}/"
        f"{symbol}-{interval}-{month:%Y-%m}.zip"
    )


def aggtrades_url(symbol: str, day: date) -> str:
    _check_symbol(symbol)
    return f"{BASE_URL}/spot/daily/aggTrades/{symbol}/{symbol}-aggTrades-{day:%Y-%m-%d}.zip"


def _check_symbol(symbol: str) -> None:
    if not re.fullmatch(r"[A-Z0-9]{2,20}", symbol):
        raise ValueError(f"símbolo no válido: {symbol!r}")


# ---------------------------------------------------------------------------- HTTP
class HttpClient:
    """Cliente HTTP mínimo y cortés: intervalo mínimo entre peticiones y reintentos con espera.

    Un 429/418 detiene la operación (``RateLimitedError``): no se reintenta para eludir el límite.
    """

    def __init__(self, cfg: NetworkCfg) -> None:
        self.cfg = cfg
        self._last = 0.0

    def get(self, url: str) -> bytes:
        if not url.startswith(BASE_URL + "/"):
            raise ValueError("este cliente solo accede a data.binance.vision")
        attempt = 0
        while True:
            wait = self.cfg.min_seconds_between_requests - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            req = urllib.request.Request(url, headers={"User-Agent": self.cfg.user_agent})
            try:
                with urllib.request.urlopen(req, timeout=self.cfg.timeout_seconds) as resp:
                    data: bytes = resp.read()
                    return data
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    raise SourceUnavailableError(url) from exc
                if exc.code in (418, 429):
                    raise RateLimitedError(f"{url}: HTTP {exc.code}") from exc
                if exc.code < 500 or attempt >= self.cfg.max_retries:
                    raise
            except (
                urllib.error.URLError,
                TimeoutError,
                ConnectionError,
                http.client.HTTPException,
            ):
                # Cortes de red y respuestas truncadas (p. ej., RemoteDisconnected) se reintentan.
                if attempt >= self.cfg.max_retries:
                    raise
            attempt += 1
            backoff = 2.0**attempt
            log.warning("http_retry", extra={"url": url, "attempt": attempt, "sleep_s": backoff})
            time.sleep(backoff)


def parse_checksum(text: str, expected_filename: str) -> str:
    parts = text.strip().split()
    if len(parts) != 2 or not re.fullmatch(r"[0-9a-f]{64}", parts[0]):
        raise IntegrityError(f"formato de CHECKSUM inesperado: {text[:120]!r}")
    if parts[1].lstrip("*") != expected_filename:
        raise IntegrityError(f"CHECKSUM para otro archivo: {parts[1]} != {expected_filename}")
    return parts[0]


@dataclass(frozen=True)
class VerifiedDownload:
    url: str
    filename: str
    content: bytes
    sha256: str


def fetch_verified(client: HttpClient, url: str) -> VerifiedDownload:
    filename = url.rsplit("/", 1)[1]
    expected = parse_checksum(client.get(url + ".CHECKSUM").decode("ascii"), filename)
    content = client.get(url)
    digest = sha256_bytes(content)
    if digest != expected:
        raise IntegrityError(f"{filename}: SHA-256 {digest} != publicado {expected}")
    return VerifiedDownload(url, filename, content, digest)


# --------------------------------------------------------------------------- parsing
def _single_csv(zip_bytes: bytes) -> bytes:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        names = [n for n in zf.namelist() if not n.endswith("/")]
        if len(names) != 1 or not names[0].lower().endswith(".csv"):
            raise IntegrityError(f"se esperaba un único CSV en el ZIP; contenido: {names}")
        return zf.read(names[0])


def _has_header(csv: bytes) -> bool:
    first = csv.split(b"\n", 1)[0].split(b",", 1)[0].strip()
    return not first.lstrip(b"-").isdigit()


def _epoch_to_us(col: pl.Series) -> tuple[pl.Series, str]:
    lo, hi = col.min(), col.max()
    assert isinstance(lo, int) and isinstance(hi, int)
    if lo >= _US_THRESHOLD:
        return col, "us"
    if hi < _US_THRESHOLD:
        return col * 1000, "ms"
    raise IntegrityError("unidades de timestamp mezcladas (ms y µs) en un mismo archivo")


_KLINE_COLS: dict[str, DType] = {
    "open_time": pl.Int64,
    "open": pl.Float64,
    "high": pl.Float64,
    "low": pl.Float64,
    "close": pl.Float64,
    "volume": pl.Float64,
    "close_time": pl.Int64,
    "quote_volume": pl.Float64,
    "n_trades": pl.Int64,
    "taker_buy_base": pl.Float64,
    "taker_buy_quote": pl.Float64,
    "ignore": pl.String,
}

_AGG_COLS: dict[str, DType] = {
    "agg_id": pl.Int64,
    "price": pl.Float64,
    "qty": pl.Float64,
    "first_id": pl.Int64,
    "last_id": pl.Int64,
    "ts": pl.Int64,
    "is_buyer_maker": pl.String,
    "is_best_match": pl.String,
}


def _read(csv: bytes, cols: dict[str, DType]) -> pl.DataFrame:
    # Algunos archivos incluyen cabecera y otros no: se omite y el esquema se aplica por posición.
    skip = 1 if _has_header(csv) else 0
    return pl.read_csv(io.BytesIO(csv), has_header=False, skip_rows=skip, schema=pl.Schema(cols))


def parse_klines(
    zip_bytes: bytes,
    symbol: str,
    interval: str,
    *,
    venue: str = VENUE,
    price_type: PriceType = PriceType.LAST_TRADE,
    volume_type: VolumeType = VolumeType.EXCHANGE_TRADED_BASE,
) -> pl.DataFrame:
    """Normaliza un ZIP (diario o mensual) de klines al esquema ``real_bars``.

    ``symbol`` es el identificador de activo de ORACLE (p. ej. ``BTCUSDT_PERP``), que puede
    diferir del símbolo de Binance. Para klines de índice o de precio de marca use
    ``price_type=REFERENCE`` y ``volume_type=NONE``.

    ``ts_close`` se normaliza a ``ts_open + intervalo - 1 µs``. Se verifica que el ``close_time``
    original sea coherente con la convención de la fuente (-1 ms en datos en ms, -1 µs en µs).
    """
    secs = INTERVAL_SECONDS[interval]
    raw = _read(_single_csv(zip_bytes), _KLINE_COLS)
    open_us, unit = _epoch_to_us(raw.get_column("open_time"))
    close_us = raw.get_column("close_time") * (1000 if unit == "ms" else 1)
    tick = 1000 if unit == "ms" else 1
    incoherent = close_us != open_us + secs * 1_000_000 - tick
    # DEC-029: se toleran SOLO velas sin operaciones con close_time truncado (observado en
    # interrupciones del exchange, p. ej. BTCUSDT 1s 2023-03-24 12:39:41Z). No contienen ningún
    # precio negociado; su ts_close se normaliza por convención y se registran en el log.
    bad = int((incoherent & (raw.get_column("n_trades") > 0)).sum())
    if bad:
        raise IntegrityError(f"{bad} velas con close_time incoherente con el intervalo {interval}")
    tolerated = int(incoherent.sum())
    if tolerated:
        log.warning(
            "empty_bars_with_truncated_close_time",
            extra={"symbol": symbol, "interval": interval, "count": tolerated},
        )
    df = (
        pl.DataFrame(
            {
                "ts_open": open_us.cast(pl.Datetime("us")).dt.replace_time_zone("UTC"),
                "open": raw["open"],
                "high": raw["high"],
                "low": raw["low"],
                "close": raw["close"],
                "volume_base": raw["volume"],
                "volume_quote": raw["quote_volume"],
                "n_trades": raw["n_trades"],
                "taker_buy_base": raw["taker_buy_base"],
                "taker_buy_quote": raw["taker_buy_quote"],
            }
        )
        .with_columns(
            (pl.col("ts_open") + pl.duration(seconds=secs) - pl.duration(microseconds=1)).alias(
                "ts_close"
            ),
            pl.lit(secs, dtype=pl.Int32).alias("interval_seconds"),
            pl.lit(Market.REAL.value).alias("market"),
            pl.lit(SOURCE).alias("source"),
            pl.lit(venue).alias("venue"),
            pl.lit(symbol).alias("asset"),
            pl.lit(price_type.value).alias("price_type"),
            pl.lit(volume_type.value).alias("volume_type"),
        )
        .select(list(REAL_BARS.columns))
    )
    validate_frame(df, REAL_BARS)
    return df


def _parse_bool(col: pl.Series) -> pl.Series:
    low = col.str.to_lowercase()
    if not low.is_in(["true", "false"]).all():
        raise IntegrityError("valores booleanos inesperados en aggTrades")
    return low == "true"


def parse_aggtrades(zip_bytes: bytes, symbol: str) -> pl.DataFrame:
    """Normaliza un ZIP diario de aggTrades al esquema ``real_trades``."""
    raw = _read(_single_csv(zip_bytes), _AGG_COLS)
    ts_us, _ = _epoch_to_us(raw.get_column("ts"))
    df = (
        pl.DataFrame(
            {
                "ts": ts_us.cast(pl.Datetime("us")).dt.replace_time_zone("UTC"),
                "trade_id": raw["agg_id"],
                "price": raw["price"],
                "qty": raw["qty"],
                "first_trade_id": raw["first_id"],
                "last_trade_id": raw["last_id"],
                "is_buyer_maker": _parse_bool(raw["is_buyer_maker"]),
            }
        )
        .with_columns(
            pl.lit(Market.REAL.value).alias("market"),
            pl.lit(SOURCE).alias("source"),
            pl.lit(VENUE).alias("venue"),
            pl.lit(symbol).alias("asset"),
            pl.lit(PriceType.LAST_TRADE.value).alias("price_type"),
            pl.lit(VolumeType.EXCHANGE_TRADED_BASE.value).alias("volume_type"),
        )
        .select(list(REAL_TRADES.columns))
    )
    validate_frame(df, REAL_TRADES)
    return df


_FUNDING_COLS: dict[str, DType] = {
    "calc_time": pl.Int64,
    "funding_interval_hours": pl.Int32,
    "last_funding_rate": pl.Float64,
}


def parse_funding(zip_bytes: bytes, asset: str) -> pl.DataFrame:
    """Normaliza un ZIP mensual ``fundingRate`` de futuros USD-M al esquema ``real_funding``."""
    raw = _read(_single_csv(zip_bytes), _FUNDING_COLS)
    ts_us, _ = _epoch_to_us(raw.get_column("calc_time"))
    df = (
        pl.DataFrame(
            {
                "ts": ts_us.cast(pl.Datetime("us")).dt.replace_time_zone("UTC"),
                "funding_interval_hours": raw["funding_interval_hours"],
                "funding_rate": raw["last_funding_rate"],
            }
        )
        .with_columns(
            pl.lit(Market.REAL.value).alias("market"),
            pl.lit(SOURCE).alias("source"),
            pl.lit(VENUE_UM).alias("venue"),
            pl.lit(asset).alias("asset"),
        )
        .select(list(REAL_FUNDING.columns))
    )
    validate_frame(df, REAL_FUNDING)
    return df


_BOOK_COLS: dict[str, DType] = {
    "update_id": pl.Int64,
    "best_bid_price": pl.Float64,
    "best_bid_qty": pl.Float64,
    "best_ask_price": pl.Float64,
    "best_ask_qty": pl.Float64,
    "transaction_time": pl.Int64,
    "event_time": pl.Int64,
}


def parse_book_ticker(zip_bytes: bytes, asset: str) -> pl.DataFrame:
    """Normaliza un ZIP diario ``bookTicker`` de futuros USD-M al esquema ``real_quotes``.

    El instante es ``transaction_time`` (momento de la actualización en el motor).
    """
    raw = _read(_single_csv(zip_bytes), _BOOK_COLS)
    # DEC-020: los archivos bookTicker de Binance Vision pueden venir en bloques intercalados
    # (no cronológicos). Se ordena por (transaction_time, update_id) SOLO si, tras ordenar, la
    # secuencia del proveedor queda estrictamente creciente: entonces el orden es único y
    # verificable. Si no, el archivo se rechaza.
    backward = int((raw.get_column("transaction_time").diff().drop_nulls() < 0).sum())
    if backward:
        raw = raw.sort(["transaction_time", "update_id"], maintain_order=True)
        if not (raw.get_column("update_id").diff().drop_nulls() > 0).all():
            raise IntegrityError("bookTicker desordenado sin un orden de secuencia coherente")
        log.warning("book_ticker_reordered", extra={"asset": asset, "backward_steps": backward})
    ts_us, _ = _epoch_to_us(raw.get_column("transaction_time"))
    df = (
        pl.DataFrame(
            {
                "ts": ts_us.cast(pl.Datetime("us")).dt.replace_time_zone("UTC"),
                "seq": raw["update_id"],
                "bid": raw["best_bid_price"],
                "ask": raw["best_ask_price"],
                "bid_size": raw["best_bid_qty"],
                "ask_size": raw["best_ask_qty"],
            }
        )
        .with_columns(
            pl.lit(Market.REAL.value).alias("market"),
            pl.lit(SOURCE).alias("source"),
            pl.lit(VENUE_UM).alias("venue"),
            pl.lit(asset).alias("asset"),
            pl.lit(PriceType.MID.value).alias("price_type"),
            pl.lit(VolumeType.QUOTED_LIQUIDITY.value).alias("volume_type"),
        )
        .select(list(REAL_QUOTES.columns))
    )
    validate_frame(df, REAL_QUOTES)
    return df


def days(start: date, end_inclusive: date) -> Iterable[date]:
    if end_inclusive < start:
        raise ValueError("rango de fechas vacío")
    d = start
    while d <= end_inclusive:
        yield d
        d += timedelta(days=1)


def parse_metrics(zip_bytes: bytes, asset: str) -> pl.DataFrame:
    """Normaliza un ZIP diario ``metrics`` de futuros USD-M al esquema ``real_positioning``.

    El CSV trae cabecera y ``create_time`` como texto UTC («2022-01-01 00:05:00»). Las ratios
    vacías («""») son ausencias del origen y quedan como nulos, nunca como cero.
    """
    raw = pl.read_csv(
        io.BytesIO(_single_csv(zip_bytes)),
        has_header=True,
        infer_schema_length=0,  # todo como texto: se convierte explícitamente
    )
    num = {
        "open_interest": "sum_open_interest",
        "open_interest_value": "sum_open_interest_value",
        "top_trader_ls_accounts": "count_toptrader_long_short_ratio",
        "top_trader_ls_positions": "sum_toptrader_long_short_ratio",
        "global_ls_accounts": "count_long_short_ratio",
        "taker_ls_volume": "sum_taker_long_short_vol_ratio",
    }
    df = (
        raw.select(
            pl.col("create_time")
            .str.strptime(pl.Datetime("us"), "%Y-%m-%d %H:%M:%S", strict=True)
            .dt.replace_time_zone("UTC")
            .alias("ts"),
            *[
                pl.when(pl.col(src).str.strip_chars() == "")
                .then(None)
                .otherwise(pl.col(src))
                .cast(pl.Float64, strict=True)
                .alias(dst)
                for dst, src in num.items()
            ],
        )
        .with_columns(
            pl.lit(Market.REAL.value).alias("market"),
            pl.lit(SOURCE).alias("source"),
            pl.lit(VENUE_UM).alias("venue"),
            pl.lit(asset).alias("asset"),
        )
        .select(list(REAL_POSITIONING.columns))
    )
    # Desde 2024-03-04 el origen escribe las filas de cada día sin orden cronológico (sin duplicados
    # ni solapes entre días). Con marcas de tiempo ÚNICAS, ordenar dentro del archivo no pierde ni
    # inventa nada (DEC-040); si hubiera duplicados se deja tal cual y el validador lo rechaza.
    ts = df.get_column("ts")
    if not ts.is_sorted() and ts.n_unique() == df.height:
        df = df.sort("ts")
    validate_frame(df, REAL_POSITIONING)
    return df


def parse_premium_klines(zip_bytes: bytes, asset: str, interval: str) -> pl.DataFrame:
    """Normaliza un ZIP mensual ``premiumIndexKlines`` al esquema ``real_premium``."""
    raw = _read(_single_csv(zip_bytes), _KLINE_COLS)
    t_open, _ = _epoch_to_us(raw.get_column("open_time"))
    t_close, _ = _epoch_to_us(raw.get_column("close_time"))
    df = (
        pl.DataFrame(
            {
                "ts_open": t_open.cast(pl.Datetime("us")).dt.replace_time_zone("UTC"),
                "ts_close": t_close.cast(pl.Datetime("us")).dt.replace_time_zone("UTC"),
                "open": raw["open"],
                "high": raw["high"],
                "low": raw["low"],
                "close": raw["close"],
            }
        )
        .with_columns(
            pl.lit(interval).alias("interval"),
            pl.lit(Market.REAL.value).alias("market"),
            pl.lit(SOURCE).alias("source"),
            pl.lit(VENUE_UM).alias("venue"),
            pl.lit(asset).alias("asset"),
        )
        .select(list(REAL_PREMIUM.columns))
    )
    validate_frame(df, REAL_PREMIUM)
    return df

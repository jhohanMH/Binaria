"""Pruebas del importador. Los CSV se construyen en memoria (fixtures sintéticos) siguiendo el
formato documentado en el README oficial de binance-public-data; la prueba marcada ``network``
descarga un archivo real y solo se ejecuta con ``pytest -m network``.
"""

from __future__ import annotations

import io
import zipfile
from datetime import date
from pathlib import Path

import polars as pl
import pytest

from oracle.config import NetworkCfg
from oracle.domain import QualityStatus
from oracle.ingestion import binance_vision as bv
from oracle.ingestion.pipeline import ingest_binance, ingest_binance_klines_monthly
from oracle.quality.validators import assess
from oracle.schemas import REAL_BARS, REAL_TRADES
from oracle.storage.holdout import HoldoutAccessError
from oracle.storage.raw_store import IntegrityError, sha256_bytes
from oracle.workspace import Workspace
from tests.conftest import utc

DAY_MS = 1704153600000  # 2024-01-02T00:00:00Z
DAY_US = 1735689600000000  # 2025-01-01T00:00:00Z


def _zip(csv: str, name: str = "X.csv", extra: str | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(name, csv)
        if extra:
            zf.writestr(extra, "x")
    return buf.getvalue()


def _kline_rows(t0: int, unit: int, n: int, header: bool = False) -> str:
    """``unit`` = unidades de timestamp por segundo (1000 en ms, 1_000_000 en µs)."""
    step = 60 * unit
    rows = []
    if header:
        rows.append(
            "open_time,open,high,low,close,volume,close_time,quote_volume,count,"
            "taker_buy_volume,taker_buy_quote_volume,ignore"
        )
    for i in range(n):
        o = t0 + i * step
        rows.append(f"{o},100.0,101.0,99.5,100.5,2.0,{o + step - 1},200.0,15,1.0,100.0,0")
    return "\n".join(rows) + "\n"


def test_parse_klines_ms_without_header() -> None:
    df = bv.parse_klines(_zip(_kline_rows(DAY_MS, 1000, 3)), "BTCUSDT", "1m")
    assert df.height == 3 and df.schema == REAL_BARS.polars_schema
    assert df["ts_open"][0] == utc(2024, 1, 2)
    assert (df["ts_close"][0] - df["ts_open"][0]).total_seconds() == pytest.approx(60 - 1e-6)
    assert set(df["price_type"]) == {"LAST_TRADE"}
    assert assess(df, REAL_BARS).status is QualityStatus.PASS


def test_parse_klines_us_with_header() -> None:
    df = bv.parse_klines(_zip(_kline_rows(DAY_US, 1_000_000, 2, header=True)), "ETHUSDT", "1m")
    assert df["ts_open"][1] == utc(2025, 1, 1, 0, 1)


def test_parse_klines_rejects_inconsistent_close_time() -> None:
    csv = _kline_rows(DAY_MS, 1000, 2).replace(str(DAY_MS + 59999), str(DAY_MS + 30000))
    with pytest.raises(IntegrityError, match="close_time"):
        bv.parse_klines(_zip(csv), "BTCUSDT", "1m")


def test_parse_rejects_mixed_units_and_bad_zip() -> None:
    mixed = _kline_rows(DAY_MS, 1000, 1) + _kline_rows(DAY_US, 1_000_000, 1)
    with pytest.raises(IntegrityError, match="mezcladas"):
        bv.parse_klines(_zip(mixed), "BTCUSDT", "1m")
    with pytest.raises(IntegrityError, match="único CSV"):
        bv.parse_klines(_zip(_kline_rows(DAY_MS, 1000, 1), extra="Y.csv"), "BTCUSDT", "1m")


def test_parse_aggtrades() -> None:
    csv = f"1,100.5,0.1,10,12,{DAY_MS + 5},True,True\n2,100.6,0.2,13,13,{DAY_MS + 9},false,True\n"
    df = bv.parse_aggtrades(_zip(csv), "BTCUSDT")
    assert df.schema == REAL_TRADES.polars_schema
    assert df["is_buyer_maker"].to_list() == [True, False]
    assert df["ts"][0].microsecond == 5000
    with pytest.raises(IntegrityError, match="booleanos"):
        bv.parse_aggtrades(_zip(csv.replace("True,True", "yes,True", 1)), "BTCUSDT")


def test_checksum_parsing() -> None:
    h = "a" * 64
    assert bv.parse_checksum(f"{h}  F.zip\n", "F.zip") == h
    with pytest.raises(IntegrityError):
        bv.parse_checksum(f"{h}  G.zip", "F.zip")
    with pytest.raises(IntegrityError):
        bv.parse_checksum("nope", "F.zip")


def test_urls_and_client_scope() -> None:
    assert bv.klines_url("BTCUSDT", "1m", date(2024, 1, 2)).endswith(
        "/spot/daily/klines/BTCUSDT/1m/BTCUSDT-1m-2024-01-02.zip"
    )
    with pytest.raises(ValueError):
        bv.klines_url("BTC/USDT", "1m", date(2024, 1, 2))
    client = bv.HttpClient(
        NetworkCfg(
            user_agent="t", min_seconds_between_requests=0.5, timeout_seconds=5, max_retries=0
        )
    )
    with pytest.raises(ValueError, match=r"data\.binance\.vision"):
        client.get("https://example.com/x")


class FakeClient(bv.HttpClient):
    """Sirve contenido en memoria en lugar de la red y cuenta peticiones."""

    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = files
        self.calls: list[str] = []

    def get(self, url: str) -> bytes:
        self.calls.append(url)
        if url not in self.files:
            raise bv.SourceUnavailableError(url)
        return self.files[url]


def _serve_kline_day(day: date, t0_ms: int, corrupt: bool = False) -> dict[str, bytes]:
    url = bv.klines_url("BTCUSDT", "1m", day)
    content = _zip(_kline_rows(t0_ms, 1000, 1440))
    fname = url.rsplit("/", 1)[1]
    digest = "0" * 64 if corrupt else sha256_bytes(content)
    return {url: content, url + ".CHECKSUM": f"{digest}  {fname}\n".encode()}


def test_fetch_verified_rejects_checksum_mismatch() -> None:
    files = _serve_kline_day(date(2024, 1, 2), DAY_MS, corrupt=True)
    with pytest.raises(IntegrityError):
        bv.fetch_verified(FakeClient(files), bv.klines_url("BTCUSDT", "1m", date(2024, 1, 2)))


def test_pipeline_end_to_end_and_raw_reuse(project: Path) -> None:
    ws = Workspace.open(project)
    files = {
        **_serve_kline_day(date(2024, 1, 2), DAY_MS),
        **_serve_kline_day(date(2024, 1, 3), DAY_MS + 86_400_000),
    }
    client = FakeClient(files)
    m = ingest_binance(
        ws,
        symbol="BTCUSDT",
        data_type="klines",
        start=date(2024, 1, 2),
        end=date(2024, 1, 3),
        client=client,
    )
    assert m.n_rows == 2880 and m.quality_status == "PASS" and len(m.parents) == 2
    assert len(client.calls) == 4  # CHECKSUM + ZIP por día
    m2 = ingest_binance(
        ws,
        symbol="BTCUSDT",
        data_type="klines",
        start=date(2024, 1, 2),
        end=date(2024, 1, 3),
        client=client,
    )
    assert m2.dataset_id == m.dataset_id and len(client.calls) == 4  # reutiliza RAW verificado
    with pytest.raises(HoldoutAccessError, match="SANDBOX"):
        ws.datasets.load(m.dataset_id)  # 2024-01-02 está en el sandbox metodológico
    df = ws.datasets.load(m.dataset_id, purpose="methodology")
    assert df.get_column("ts_open").is_sorted()
    with pytest.raises(ValueError, match="no está configurado"):
        ingest_binance(
            ws,
            symbol="EURUSD",
            data_type="klines",
            start=date(2024, 1, 2),
            end=date(2024, 1, 2),
            client=client,
        )


@pytest.mark.network
def test_real_download_one_day(project: Path) -> None:
    """Descarga real (verificada por CHECKSUM) de un día de klines BTCUSDT 1m."""
    ws = Workspace.open(project)
    m = ingest_binance(
        ws, symbol="BTCUSDT", data_type="klines", start=date(2024, 1, 2), end=date(2024, 1, 2)
    )
    assert m.n_rows == 1440
    df = ws.datasets.load(m.dataset_id, purpose="methodology")
    assert isinstance(df, pl.DataFrame)


def test_ingestion_inside_protected_window_is_blocked_then_sealed(project: Path) -> None:
    """AUD-0001: descargar/evaluar datos del holdout es un acceso; sin autorización no ocurre."""
    ws = Workspace.open(project)
    day = date(2026, 3, 2)  # dentro de HISTORICAL_BLIND_HOLDOUT
    t0 = 1772409600000  # 2026-03-02T00:00:00Z en ms
    client = FakeClient(_serve_kline_day(day, t0))
    with pytest.raises(HoldoutAccessError, match="autorización"):
        ingest_binance(ws, symbol="BTCUSDT", data_type="klines", start=day, end=day, client=client)
    assert client.calls == []  # ni siquiera se descargó
    m = ingest_binance(
        ws,
        symbol="BTCUSDT",
        data_type="klines",
        start=day,
        end=day,
        client=client,
        allow_windows=["HISTORICAL_BLIND_HOLDOUT"],
        reason="prueba unitaria del sellado de informes",
    )
    assert "SELLADO" in m.transform
    assert all(c["examples"] == [] for c in m.quality["checks"])
    assert ws.holdout.access_count("HISTORICAL_BLIND_HOLDOUT") == 1


def _book_rows(rows: list[tuple[int, int]]) -> str:
    head = (
        "update_id,best_bid_price,best_bid_qty,best_ask_price,best_ask_qty,"
        "transaction_time,event_time\n"
    )
    return head + "".join(f"{u},100.0,1.0,100.1,1.0,{t},{t + 5}\n" for u, t in rows)


def test_book_ticker_interleaved_blocks_are_reordered_only_if_sequence_confirms() -> None:
    """DEC-020: bloques intercalados (como en el archivo real del 2024-01-02) se reordenan."""
    rows = [(3, DAY_MS + 3000), (4, DAY_MS + 4000), (1, DAY_MS + 1000), (2, DAY_MS + 2000)]
    df = bv.parse_book_ticker(_zip(_book_rows(rows)), "BTCUSDT_PERP")
    assert df["seq"].to_list() == [1, 2, 3, 4] and df["ts"].is_sorted()
    incoherent = [(3, DAY_MS + 1000), (1, DAY_MS + 3000), (2, DAY_MS + 2000)]
    with pytest.raises(IntegrityError, match="secuencia"):
        bv.parse_book_ticker(_zip(_book_rows(incoherent)), "BTCUSDT_PERP")


def test_monthly_ingestion_one_dataset_per_month(project: Path) -> None:
    """Mes completo → archivo mensual; mes parcial → archivos diarios; un dataset por mes."""
    t_mar = 1709251200000  # 2024-03-01T00:00Z (ms)
    month_url = f"{bv.BASE_URL}/spot/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-2024-03.zip"
    rows_mar = (
        "\n".join(
            f"{t_mar + i * 3_600_000},100.0,101.0,99.5,100.5,2.0,{t_mar + (i + 1) * 3_600_000 - 1},"
            "200.0,15,1.0,100.0,0"
            for i in range(31 * 24)
        )
        + "\n"
    )
    files = {
        month_url: _zip(rows_mar),
        month_url
        + ".CHECKSUM": f"{sha256_bytes(_zip(rows_mar))}  BTCUSDT-1h-2024-03.zip\n".encode(),
    }
    for k, day in enumerate((date(2024, 4, 1), date(2024, 4, 2))):
        t0 = t_mar + (31 + k) * 86_400_000
        rows = (
            "\n".join(
                f"{t0 + i * 3_600_000},100.0,101.0,99.5,100.5,2.0,"
                f"{t0 + (i + 1) * 3_600_000 - 1},200.0,15,1.0,100.0,0"
                for i in range(24)
            )
            + "\n"
        )
        url = bv.klines_url("BTCUSDT", "1h", day)
        files[url] = _zip(rows)
        files[url + ".CHECKSUM"] = f"{sha256_bytes(_zip(rows))}  {url.rsplit('/', 1)[1]}\n".encode()
    ws = Workspace.open(project)
    ms = ingest_binance_klines_monthly(
        ws,
        symbol="BTCUSDT",
        interval="1h",
        start=date(2024, 3, 1),
        end=date(2024, 4, 2),
        client=FakeClient(files),
    )
    assert [m.n_rows for m in ms] == [744, 48]
    assert ms[0].time_start.startswith("2024-03-01") and ms[1].time_end.startswith("2024-04-02T23")
    with pytest.raises(HoldoutAccessError):  # nunca puede entrar en el holdout
        ingest_binance_klines_monthly(
            ws,
            symbol="BTCUSDT",
            interval="1h",
            start=date(2026, 1, 1),
            end=date(2026, 1, 2),
            client=FakeClient({}),
        )


def test_truncated_close_time_tolerated_only_without_trades() -> None:
    """DEC-029: vela truncada SIN operaciones (interrupción) se tolera; CON operaciones, no."""
    rows = _kline_rows(DAY_MS, 1000, 3).splitlines()
    parts = rows[1].split(",")
    parts[6] = str(int(parts[0]) + 646)  # close_time truncado
    empty = parts.copy()
    empty[8] = "0"  # n_trades = 0
    ok = "\n".join([rows[0], ",".join(empty), rows[2]]) + "\n"
    df = bv.parse_klines(_zip(ok), "BTCUSDT", "1m")
    assert df.height == 3  # la vela se conserva; ts_close por convención
    bad = "\n".join([rows[0], ",".join(parts), rows[2]]) + "\n"
    with pytest.raises(IntegrityError, match="close_time"):
        bv.parse_klines(_zip(bad), "BTCUSDT", "1m")


def test_monthly_ingestion_into_confirmation_reserve_requires_audited_authorization(
    project: Path,
) -> None:
    """La reserva de confirmación (DEC-031) no se descarga sin autorización nominal y motivo."""
    day = date(2025, 3, 3)
    t0 = 1740960000000  # 2025-03-03T00:00Z (ms)
    rows = (
        "\n".join(
            f"{t0 + i * 3_600_000},100.0,101.0,99.5,100.5,2.0,"
            f"{t0 + (i + 1) * 3_600_000 - 1},200.0,15,1.0,100.0,0"
            for i in range(24)
        )
        + "\n"
    )
    url = bv.klines_url("BTCUSDT", "1h", day)
    files = {
        url: _zip(rows),
        url + ".CHECKSUM": f"{sha256_bytes(_zip(rows))}  {url.rsplit('/', 1)[1]}\n".encode(),
    }
    ws = Workspace.open(project)
    with pytest.raises(HoldoutAccessError):
        ingest_binance_klines_monthly(
            ws, symbol="BTCUSDT", interval="1h", start=day, end=day, client=FakeClient(files)
        )
    ms = ingest_binance_klines_monthly(
        ws,
        symbol="BTCUSDT",
        interval="1h",
        start=day,
        end=day,
        client=FakeClient(files),
        allow_windows=("CONFIRMATION_RESERVE_2025",),
        reason="prueba: confirmación prerregistrada",
    )
    assert [m.n_rows for m in ms] == [24]
    acc = ws.holdout.accesses()
    assert acc[-1]["window"] == "CONFIRMATION_RESERVE_2025" and acc[-1]["access_number"] == 1
    assert acc[-1]["blind_status"] == "BLIND_FIRST_ACCESS"

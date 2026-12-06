"""Parsers de posicionamiento (metrics) y prima de Binance Vision, con archivos sintéticos."""

from __future__ import annotations

import http.client
import io
import urllib.request
import zipfile

import polars as pl

from oracle.config import NetworkCfg
from oracle.ingestion import binance_vision as bv
from oracle.ingestion.binance_vision import parse_metrics, parse_premium_klines
from oracle.schemas import REAL_POSITIONING, REAL_PREMIUM, validate_frame


def _zip(name: str, text: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(name, text)
    return buf.getvalue()


def test_parse_metrics_keeps_missing_ratios_as_null() -> None:
    csv = (
        "create_time,symbol,sum_open_interest,sum_open_interest_value,count_toptrader_long_short_ratio,"
        "sum_toptrader_long_short_ratio,count_long_short_ratio,sum_taker_long_short_vol_ratio\n"
        '2022-01-01 00:00:00,ETHUSDT,476574.539,1751411430.825,"","","",""\n'
        "2022-01-01 00:05:00,ETHUSDT,476787.111,1759230478.6,1.74,1.11,1.67,0.78\n"
    )
    df = parse_metrics(_zip("ETHUSDT-metrics-2022-01-01.csv", csv), "ETHUSDT_PERP")
    validate_frame(df, REAL_POSITIONING)
    assert df.height == 2
    assert df["top_trader_ls_accounts"].to_list() == [None, 1.74]
    assert df["open_interest"][0] == 476574.539
    assert str(df["ts"][1]) == "2022-01-01 00:05:00+00:00"
    assert df["asset"].unique().to_list() == ["ETHUSDT_PERP"]


def test_parse_premium_klines_accepts_negative_values() -> None:
    csv = (
        "1640995200000,-0.00012899,0.00105117,-0.00105340,-0.00043155,0,1640998799999,0,720,0,0,0\n"
        "1640998800000,-0.00039806,0.00045782,-0.00137604,-0.00028468,0,1641002399999,0,720,0,0,0\n"
    )
    df = parse_premium_klines(_zip("ETHUSDT-1h-2022-01.csv", csv), "ETHUSDT_PERP", "1h")
    validate_frame(df, REAL_PREMIUM)
    assert df["close"].to_list() == [-0.00043155, -0.00028468]
    assert df.schema["ts_open"] == pl.Datetime("us", "UTC")


def test_http_client_retries_dropped_connections(monkeypatch: object) -> None:

    calls = {"n": 0}

    class Resp:
        def __enter__(self) -> Resp:
            return self

        def __exit__(self, *a: object) -> None:
            return None

        def read(self) -> bytes:
            return b"ok"

    def fake_urlopen(req: object, timeout: float) -> Resp:
        calls["n"] += 1
        if calls["n"] == 1:
            raise http.client.RemoteDisconnected("Remote end closed connection without response")
        return Resp()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)  # type: ignore[attr-defined]
    monkeypatch.setattr(bv.time, "sleep", lambda s: None)  # type: ignore[attr-defined]
    cfg = NetworkCfg(
        user_agent="t", min_seconds_between_requests=0.5, timeout_seconds=1, max_retries=3
    )
    assert bv.HttpClient(cfg).get(bv.BASE_URL + "/x.zip") == b"ok" and calls["n"] == 2


def test_parse_metrics_sorts_unique_unordered_rows_but_keeps_duplicates() -> None:
    head = (
        "create_time,symbol,sum_open_interest,sum_open_interest_value,count_toptrader_long_short_ratio,"
        "sum_toptrader_long_short_ratio,count_long_short_ratio,sum_taker_long_short_vol_ratio\n"
    )
    rows = [
        "2024-03-04 00:10:00,ETHUSDT,3,3,1,1,1,1",
        "2024-03-04 00:00:00,ETHUSDT,1,1,1,1,1,1",
        "2024-03-04 00:05:00,ETHUSDT,2,2,1,1,1,1",
    ]
    df = parse_metrics(_zip("d.csv", head + "\n".join(rows) + "\n"), "ETHUSDT_PERP")
    assert df["open_interest"].to_list() == [1.0, 2.0, 3.0]
    dup = parse_metrics(
        _zip("d.csv", head + "\n".join([rows[0], rows[0], rows[1]]) + "\n"), "ETHUSDT_PERP"
    )
    assert not dup["ts"].is_sorted()  # con duplicados no se reordena: el validador lo rechazará

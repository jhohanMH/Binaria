from __future__ import annotations

import polars as pl

from oracle.audit.integrity import bars_from_trades, crosscheck_bars_vs_trades
from tests.conftest import make_bars, make_trades, utc


def test_bars_from_trades_matches_binance_definition() -> None:
    trades = make_trades([0.5, 10, 59.9, 60.0, 61], [100.0, 101.0, 99.0, 98.0, 99.5])
    bars = bars_from_trades(trades)
    assert bars["open"].to_list() == [100.0, 98.0]  # primera operación >= inicio de la vela
    assert bars["close"].to_list() == [99.0, 99.5]
    assert bars["high"].to_list() == [101.0, 99.5]
    assert bars["n_trades"].to_list() == [3, 2]


def test_crosscheck_detects_mismatch() -> None:
    trades = make_trades([float(i) for i in range(120)], [100.0 + (i % 3) for i in range(120)])
    rec = bars_from_trades(trades)
    bars = make_bars(2, start=utc(2024, 1, 2)).with_columns(
        rec["open"].alias("open"),
        rec["high"].alias("high"),
        rec["low"].alias("low"),
        rec["close"].alias("close"),
        rec["volume_base"].alias("volume_base"),
        rec["n_trades"].alias("n_trades"),
        rec["taker_buy_base"].alias("taker_buy_base"),
    )
    ok = crosscheck_bars_vs_trades(bars, trades)
    assert (
        ok["bars_compared"] == 2 and ok["open_mismatches"] == 0 and ok["n_trades_mismatches"] == 0
    )
    bad = crosscheck_bars_vs_trades(bars.with_columns(pl.col("close") + 1), trades)
    assert bad["close_mismatches"] == 2

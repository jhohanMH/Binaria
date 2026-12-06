"""Estado en vivo desde datos con formato de la API: misma señal que el backtest."""

from __future__ import annotations

from typing import Any

import numpy as np
import polars as pl

from oracle.futures.hypotheses import funding_crowd
from oracle.futures.lab import HOUR, Costs, Panel, build_panel
from oracle.futures.live_state import live_state, open_position, panel_from_api
from oracle.live.fake import default_exchange_info
from tests.test_futures_lab import synth


def _api_rows(n: int = 3000) -> tuple[list[list[Any]], list[dict[str, Any]], Panel]:
    p = synth(n, with_extras=False)
    kl = [
        [
            int(t) * 1000,
            f"{o}",
            f"{h}",
            f"{lo}",
            f"{c}",
            f"{v}",
            int(t + HOUR) * 1000 - 1,
            "0",
            int(nn),
            f"{tb}",
            "0",
            "0",
        ]
        for t, o, h, lo, c, v, nn, tb in zip(p.t, p.o, p.h, p.l, p.c, p.v, p.n, p.tb, strict=True)
    ]
    fu = [
        {"fundingTime": int(p.t[i]) * 1000 + 3, "fundingRate": f"{r}"}
        for i, r in sorted(p.fund_at.items())
    ]
    return kl, fu, p


def test_api_panel_matches_backtest_panel_signal() -> None:
    kl, fu, p = _api_rows()
    now_s = int(p.t[-1]) + HOUR + 30  # 30 s después del cierre de la última vela
    q = panel_from_api("ETHUSDT_PERP", kl, fu, now_s=now_s, hours=p.size)
    assert q.t[0] == p.t[0] and q.t[-1] == p.t[-1]
    dt = (
        pl.Series([int(t) * 1_000_000 for t in p.t])
        .cast(pl.Datetime("us"))
        .dt.replace_time_zone("UTC")
    )
    bars = pl.DataFrame(
        {
            "ts_open": dt,
            "open": p.o,
            "high": p.h,
            "low": p.l,
            "close": p.c,
            "volume_base": p.v,
            "taker_buy_base": p.tb,
            "n_trades": p.n.astype(int),
        }
    )
    fts = (
        pl.Series([int(f["fundingTime"]) * 1000 for f in fu])
        .cast(pl.Datetime("us"))
        .dt.replace_time_zone("UTC")
    )
    fund = pl.DataFrame({"ts": fts, "funding_rate": [float(f["fundingRate"]) for f in fu]})
    b = build_panel("ETHUSDT_PERP", bars, fund)
    for z in (1.5, 2.0):
        np.testing.assert_array_equal(funding_crowd(q, {"z": z}), funding_crowd(b, {"z": z}))


def test_live_state_reports_signal_position_and_sizing() -> None:
    kl, fu, p = _api_rows()
    now_s = int(p.t[-1]) + HOUR + 30
    spec = {
        "asset": "ETHUSDT_PERP",
        "family": "H018_FUNDING_CROWD",
        "params": {"z": 1.0, "h": 24.0},
        "stop_k": 8.0,
    }
    st = live_state(spec, kl[-300:], fu, default_exchange_info("ETHUSDT"), now_s=now_s)
    assert st["signal_now"] in ("LARGO", "CORTO", "FUERA")
    assert st["funding_z"] is not None and st["data_source"].startswith("API oficial")
    if st["position"] is not None:
        pos = st["position"]
        assert pos["exit_time_s"] - pos["decision_bar_open_s"] == 25 * HOUR
        assert "sizing_50usdt" in st
    q = panel_from_api("ETHUSDT_PERP", kl, fu, now_s=now_s, hours=p.size)
    s = funding_crowd(q, {"z": 1.0})
    op = open_position(q, s, 24, 8.0, Costs())
    assert op is None or op["side"] in (1, -1)

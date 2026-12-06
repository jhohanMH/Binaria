"""El núcleo JavaScript del panel móvil (dashboard/m006/index.html) reproduce exactamente la regla
de Python: señal H-023, operaciones simuladas (``simulate``), posición abierta (``open_position``) y
tamaño para 50 USDT (``size_position`` con los filtros de producción de ETHUSDT).

Velas sintéticas con formato de la API de Binance: tendencias, ruido, una vela que falta y un
desplome que dispara el stop. Se omite si no hay Node.js.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from oracle.futures.hypotheses import families
from oracle.futures.lab import HOUR, Costs, simulate
from oracle.futures.live_state import open_position, panel_from_api
from oracle.live.filters import SymbolFilters
from oracle.live.sizing import SizingRules, size_position

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "dashboard" / "m006" / "index.html"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="Node.js no disponible")

HARNESS = r"""
const fs=require("fs");
const html=fs.readFileSync(process.argv[process.argv.length-1],"utf8");
const m=html.match(/<script id="core">([\s\S]*?)<\/script>/);
const C=new Function(m[1]+"\nreturn ORACLE_H023;")();
const inp=JSON.parse(fs.readFileSync(0,"utf8"));
const s=C.state(inp.rows,inp.nowMs);
process.stdout.write(JSON.stringify(s,(k,v)=>typeof v==="number"&&!Number.isFinite(v)?null:v));
"""

SPEC = {"asset": "ETHUSDT_PERP", "family": "H023_EFFICIENT_TREND"}
PARAMS = {"L": 24.0, "er": 0.4}
H, STOP_K = 48, 15.0
T0 = 1_790_000_000 // HOUR * HOUR


def exchange_filters() -> SymbolFilters:
    spec = json.loads((ROOT / "experiments/results/M006_binance_production_specs.json").read_text())
    f = spec["ETHUSDT"]
    info = {
        "symbols": [
            {
                "symbol": "ETHUSDT",
                "status": "TRADING",
                "filters": [
                    {
                        "filterType": "PRICE_FILTER",
                        "tickSize": f["tickSize"],
                        "minPrice": "0.01",
                        "maxPrice": "1000000",
                    },
                    {
                        "filterType": "LOT_SIZE",
                        "stepSize": f["stepSize"],
                        "minQty": f["minQty"],
                        "maxQty": "10000",
                    },
                    {
                        "filterType": "MARKET_LOT_SIZE",
                        "stepSize": f["stepSize"],
                        "minQty": f["minQty"],
                        "maxQty": f["marketMaxQty"],
                    },
                    {"filterType": "MIN_NOTIONAL", "notional": f["minNotional"]},
                    {
                        "filterType": "PERCENT_PRICE",
                        "multiplierUp": f["percentPrice"][1],
                        "multiplierDown": f["percentPrice"][0],
                        "multiplierDecimal": "4",
                    },
                ],
            }
        ]
    }
    return SymbolFilters.from_exchange_info(info, "ETHUSDT")


def synth(
    seed: int, n: int = 600, gap: int | None = None, crash: int | None = None
) -> list[list[Any]]:
    rng = np.random.default_rng(seed)
    drift = np.zeros(n)
    i = 0
    while i < n:
        k = int(rng.integers(30, 120))
        drift[i : i + k] = rng.choice([-0.004, 0.0, 0.004])
        i += k
    r = drift + 0.006 * rng.standard_normal(n)
    if crash is not None:
        r[crash] = -0.35
    c = 1500.0 * np.exp(np.cumsum(r))
    o = np.concatenate([[1500.0], c[:-1]]) * (1 + 0.0003 * rng.standard_normal(n))
    hi = np.maximum(o, c) * (1 + np.abs(rng.standard_normal(n)) * 0.002)
    lo = np.minimum(o, c) * (1 - np.abs(rng.standard_normal(n)) * 0.002)
    rows = []
    for j in range(n):
        t = (T0 + j * HOUR) * 1000
        vol = float(1000 + 100 * abs(rng.standard_normal()))
        rows.append(
            [
                t,
                f"{o[j]:.2f}",
                f"{hi[j]:.2f}",
                f"{lo[j]:.2f}",
                f"{c[j]:.2f}",
                f"{vol:.3f}",
                t + HOUR * 1000 - 1,
                f"{vol * c[j]:.5f}",
                int(rng.integers(1000, 5000)),
                f"{vol / 2:.3f}",
                f"{vol * c[j] / 2:.5f}",
                "0",
            ]
        )
    if gap is not None:
        del rows[gap]
    return rows


def run_js(rows: list[list[Any]], now_s: int) -> dict[str, Any]:
    assert NODE is not None
    out = subprocess.run(
        [NODE, "-e", HARNESS, str(PAGE)],
        input=json.dumps({"rows": rows, "nowMs": now_s * 1000}),
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    data: dict[str, Any] = json.loads(out.stdout)
    return data


def python_ref(rows: list[list[Any]], now_s: int) -> dict[str, Any]:
    funding = [
        {"fundingTime": (T0 + k * 8 * HOUR) * 1000, "fundingRate": "0"} for k in range(0, 80)
    ]
    p = panel_from_api("ETHUSDT_PERP", rows, funding, now_s=now_s)
    fam = next(f for f in families() if f.name == SPEC["family"])
    side = fam.fn(p, PARAMS)
    tr = simulate(p, side, H, Costs(), stop_k=STOP_K)
    pos = open_position(p, side, H, STOP_K, Costs())
    trades = [
        {
            "entryTimeS": int(p.t[e]),
            "exitTimeS": int(p.t[x] + HOUR),
            "side": int(s),
            "netBps": float(nv * 1e4),
            "stopped": bool(st),
        }
        for e, x, s, nv, st in zip(tr.entry_i, tr.exit_i, tr.side, tr.net, tr.stopped, strict=True)
    ]
    from oracle.futures.lab import atr_rel  # noqa: PLC0415

    price, dist = (
        (pos["entry_price"], pos["stop_dist"])
        if pos
        else (float(p.c[-1]), STOP_K * float(atr_rel(p, 24)[-1]))
    )
    sz = size_position(50.0, price, dist, exchange_filters(), SizingRules())
    return {"trades": trades, "pos": pos, "signal": int(side[-1]), "sizing": sz}


NOW_S = T0 + 599 * HOUR + 1800  # la última vela (599) sigue abierta y se excluye


def crash_inside_long(seed: int) -> int:
    """Vela 5 h después de la entrada de la primera operación LARGA (fuerza el stop)."""
    py = python_ref(synth(seed), NOW_S)
    first = next(t for t in py["trades"] if t["side"] > 0)
    return int((first["entryTimeS"] - T0) // HOUR + 5)


@pytest.mark.parametrize(
    ("seed", "gap", "crash"),
    [(1, None, None), (2, None, None), (3, 300, None), (4, None, -1), (5, None, -1), (6, 90, None)],
)
def test_js_core_matches_python(seed: int, gap: int | None, crash: int | None) -> None:
    if crash == -1:
        crash = crash_inside_long(seed)
    rows = synth(seed, gap=gap, crash=crash)
    now_s = NOW_S
    js, py = run_js(rows, now_s), python_ref(rows, now_s)
    assert len(py["trades"]) >= 3, "el escenario sintético debe generar operaciones"
    assert [(t["entryTimeS"], t["exitTimeS"], t["side"], t["stopped"]) for t in js["trades"]] == [
        (t["entryTimeS"], t["exitTimeS"], t["side"], t["stopped"]) for t in py["trades"]
    ]
    np.testing.assert_allclose(
        [t["netBps"] for t in js["trades"]], [t["netBps"] for t in py["trades"]], atol=1e-7
    )
    assert js["signalNow"] == py["signal"]
    pp, jp = py["pos"], js["pos"]
    assert (pp is None) == (jp is None)
    if pp is not None:
        assert jp["side"] == pp["side"]
        assert jp["entryTimeS"] == pp["entry_time_s"]
        assert jp["exitTimeS"] == pp["exit_time_s"]
        assert jp["pending"] == pp["entry_is_estimate"]
        assert jp["stopped"] == pp["stopped_since_entry"]
        np.testing.assert_allclose(
            [jp["entryPrice"], jp["stopPrice"], jp["stopDist"], jp["unrealized"]],
            [pp["entry_price"], pp["stop_price"], pp["stop_dist"], pp["unrealized_frac"]],
            atol=1e-9,
        )
    sz, js_sz = py["sizing"], js["sizing"]
    assert Decimal(js_sz["qtyMilli"]) / 1000 == sz.qty
    assert js_sz["ok"] == sz.ok
    np.testing.assert_allclose([js_sz["risk"], js_sz["notional"]], [sz.risk_usdt, sz.notional])


def test_crash_scenario_exercises_the_stop() -> None:
    rows = synth(4, crash=crash_inside_long(4))
    py = python_ref(rows, NOW_S)
    assert any(t["stopped"] for t in py["trades"])
    js = run_js(rows, NOW_S)
    assert [t["stopped"] for t in js["trades"]] == [t["stopped"] for t in py["trades"]]


def test_page_embeds_published_validation() -> None:
    html = PAGE.read_text(encoding="utf-8")
    m = re.search(r'<script type="application/json" id="validation">(.*?)</script>', html, re.S)
    assert m
    data = json.loads(m.group(1))
    summary = json.loads((ROOT / "experiments/results/M006_validation_summary.json").read_text())
    assert [r["name"] for r in data["rows"]] == [r["name"] for r in summary["rows"]]
    assert data["variant"] == summary["variant"]
    frozen = json.loads((ROOT / "config/strategies/m006_frozen.json").read_text())
    assert data["rule_text"] == frozen["rule_text"]
    assert "futures_usds_newOrder" not in html  # la página no tiene herramientas de órdenes


SIZING_HARNESS = r"""
const fs=require("fs");
const html=fs.readFileSync(process.argv[process.argv.length-1],"utf8");
const m=html.match(/<script id="core">([\s\S]*?)<\/script>/);
const C=new Function(m[1]+"\nreturn ORACLE_H023;")();
const cases=JSON.parse(fs.readFileSync(0,"utf8"));
process.stdout.write(JSON.stringify(cases.map(([p,d])=>C.sizing(p,d))));
"""


def test_js_sizing_matches_python_across_cases() -> None:
    assert NODE is not None
    cases = [
        (p, d)
        for p in (1388.21, 2500.0, 4000.55, 20000.0, 60000.0)
        for d in (0.004, 0.01, 0.03, 0.14, 0.3)
    ]
    out = subprocess.run(
        [NODE, "-e", SIZING_HARNESS, str(PAGE)],
        input=json.dumps(cases),
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    js = json.loads(out.stdout)
    f, rules = exchange_filters(), SizingRules()
    reasons = set()
    for (price, dist), j in zip(cases, js, strict=True):
        py = size_position(50.0, price, dist, f, rules)
        assert j["ok"] == py.ok, (price, dist, py.reason)
        assert Decimal(j["qtyMilli"]) / 1000 == py.qty, (price, dist)
        np.testing.assert_allclose(j["risk"], py.risk_usdt, rtol=1e-12)
        reasons.add(j["reason"])
    assert {"OK", "riesgo", "minimo_supera_nocional"} <= reasons

"""M009 — Reproducción y auditoría independiente del linaje ETH TREND
(docs/research/PROTOCOL_M009_ETH_TREND_AUDIT.md). No selecciona nada: todo es auditoría o
descubrimiento sobre datos ya usados.

Datos: velas de 1 h de Binance Vision (solo investigación).
- Perpetuo ETH/BTC 2020-01…2026-11, con funding real.
- Spot ETH/BTC 2022-01…2026-11.
- La semana METHODOLOGY_SANDBOX_2024W01 queda excluida (hueco de 7 días), como manda el protocolo.

Escribe experiments/results/M009_eth_trend_audit.json.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from oracle.futures.ethtrend import V8, V81, V83, V83_K125, TrendSpec, metrics, simulate, to_8h
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "experiments" / "results"
OUT = RES / "M009_eth_trend_audit.json"
WINDOWS = ("CONFIRMATION_RESERVE_2025", "HISTORICAL_BLIND_HOLDOUT")
REASON = "M009: auditoría/reproducción ETH TREND (PROTOCOL_M009_ETH_TREND_AUDIT); ETH/BTC ya usados"
P0, P1 = "2020-02-01", "2026-11-01"
S0 = "2022-01-01"
ETH_MIN_NOTIONAL, ETH_STEP = 20.0, 0.001


def ts(s: str) -> int:
    return int(datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp())


def _ids(kind: str, sym: str) -> list[str]:
    out: list[str] = []
    e8 = json.loads((RES / "EXP-0008_inputs.json").read_text())["datasets"]
    k8 = {"klines": f"{sym}_PERP|klines_monthly", "funding": f"{sym}_PERP|fundingRate_monthly"}
    if kind in k8:
        out.append(e8[k8[kind]]["dataset_id"])
    m9 = json.loads((RES / "M009_eth_inputs.json").read_text())
    m8 = json.loads((RES / "M008_inputs.json").read_text())
    for reg in (m9, m8):
        for k, v in sorted(reg.items()):
            s, knd = k.split("|")[:2]
            want = (s == f"{sym}_PERP" and knd == kind) or (
                kind == "spot" and s == sym and knd == "spot_klines"
            )
            if want and v.get("dataset_id"):
                out.append(v["dataset_id"])
    return out


def _load(ws: Workspace, ids: list[str], col: str) -> pl.DataFrame:
    frames = [
        ws.datasets.load(
            i, holdout="allow_only", allow_windows=WINDOWS, reason=REASON, purpose="research"
        )
        for i in ids
    ]
    return pl.concat(frames, how="vertical").unique(subset=[col]).sort(col)


def bars1h(ws: Workspace, sym: str, kind: str) -> dict[str, np.ndarray]:
    df = _load(ws, _ids(kind, sym), "ts_open")
    return {
        "t": df.get_column("ts_open").dt.epoch("s").to_numpy(),
        **{
            k: df.get_column(c).to_numpy().astype(float)
            for k, c in (("o", "open"), ("h", "high"), ("l", "low"), ("c", "close"))
        },
    }


def funding(ws: Workspace, sym: str) -> dict[int, float]:
    df = _load(ws, _ids("funding", sym), "ts")
    t = (df.get_column("ts").dt.epoch("s").to_numpy() // 3600) * 3600
    return dict(
        zip(
            t.tolist(), df.get_column("funding_rate").to_numpy().astype(float).tolist(), strict=True
        )
    )


def run(
    spec: TrendSpec,
    e1: dict[str, np.ndarray],
    b1: dict[str, np.ndarray],
    f: dict[int, float] | None,
    a: str,
    b: str,
) -> dict[str, Any]:
    b8 = to_8h(b1["t"], b1["o"], b1["h"], b1["l"], b1["c"])
    res = simulate(spec, e1, b8, f, ts(a), ts(b))
    return {"metrics": metrics(res), "res": res}


def buy_hold(e1: dict[str, np.ndarray], a: str, b: str, frac: float = 1.0) -> dict[str, float]:
    m = (e1["t"] >= ts(a)) & (e1["t"] < ts(b))
    c = e1["c"][m]
    eq = 1 + frac * (c / c[0] - 1)
    days = (e1["t"][m][-1] - e1["t"][m][0]) / 86400
    return {
        "cagr": float(eq[-1] ** (365 / days) - 1),
        "max_dd": float(np.max(1 - eq / np.maximum.accumulate(eq))),
        "frac": frac,
    }


def capital_check(res: dict[str, Any], capital: float) -> dict[str, Any]:
    rows = []
    for t in res["trades"]:
        scale = capital / 100.0
        q = np.floor(t["qty"] * scale / ETH_STEP) * ETH_STEP
        notional = q * t["entry_px"]
        risk = q * (t["entry_px"] - t["stop0"]) / max(t["equity_at_entry"] * scale, 1e-9)
        rows.append((notional >= ETH_MIN_NOTIONAL and q > 0, risk))
    ok = [r for r in rows if r[0]]
    risks = np.array([r[1] for r in ok]) if ok else np.array([])
    return {
        "capital": capital,
        "trades": len(rows),
        "feasible": len(ok),
        "infeasible_min_notional": len(rows) - len(ok),
        "risk_to_stop_median": float(np.median(risks)) if risks.size else None,
        "over_1_5pct": int((risks > 0.015).sum()) if risks.size else 0,
    }


def main() -> None:
    ws = Workspace.open(ROOT)
    ep, bp, es, bs = (
        bars1h(ws, "ETHUSDT", "klines"),
        bars1h(ws, "BTCUSDT", "klines"),
        bars1h(ws, "ETHUSDT", "spot"),
        bars1h(ws, "BTCUSDT", "spot"),
    )
    fe = funding(ws, "ETHUSDT")
    out: dict[str, Any] = {"windows": {"perp": [P0, P1], "spot": [S0, P1]}, "runs": {}}
    base = {}
    for spec in (
        V8,
        V81,
        V83,
        V83_K125,
        replace(V8, name="v8_stop_8h", intrabar=False),
        replace(V81, name="v8.1_costes_x2", fee=0.001, slip=0.0004),
    ):
        r = run(spec, ep, bp, fe, P0, P1)
        base[spec.name] = r
        out["runs"][f"perp|{spec.name}"] = r["metrics"]
    for spec in (V8, V81):
        sp = replace(spec, name=spec.name + "_spot", fee=0.001, funding=False)
        out["runs"][f"spot|{sp.name}"] = run(sp, es, bs, None, S0, P1)["metrics"]
        out["runs"][f"perp_misma_ventana|{spec.name}"] = run(spec, ep, bp, fe, S0, P1)["metrics"]
    ema_simple = TrendSpec("ema90_simple", btc_filter=False, stop_k=1e9, vol_target=1e9)
    out["runs"]["perp|ema90_simple"] = run(ema_simple, ep, bp, fe, P0, P1)["metrics"]
    out["runs"]["perp|btc_trend_v8"] = run(V8, bp, bp, None, P0, P1)["metrics"]
    v8 = base["v8"]["res"]
    out["benchmarks"] = {
        "buy_hold_eth_perp_price": buy_hold(ep, P0, P1),
        "buy_hold_eth_spot_2022": buy_hold(es, S0, P1),
        "buy_hold_eth_20_7pct_sin_reequilibrar": buy_hold(ep, P0, P1, frac=0.207),
    }
    nets = sorted(v8["trades"], key=lambda t: t["net"], reverse=True)
    conc = {}
    for k in (1, 3, 5, 10):
        blk = frozenset(int(t["signal_bar"]) for t in nets[:k])
        for mode in (False, True):
            spec = replace(V8, name=f"v8_sin_top{k}", blocked_entries=blk, block_episode=mode)
            key = f"{k}|{'episodio' if mode else 'vela'}"
            conc[key] = run(spec, ep, bp, fe, P0, P1)["metrics"]
    out["concentration_resim"] = conc
    sens = {}
    for name, kw in (
        ("ema60", {"ema_n": 60}),
        ("ema75", {"ema_n": 75}),
        ("ema105", {"ema_n": 105}),
        ("ema120", {"ema_n": 120}),
        ("banda0", {"band_in": 0.0, "band_out": 0.0}),
        ("banda0.25", {"band_in": 0.25, "band_out": 0.25}),
        ("banda0.75", {"band_in": 0.75, "band_out": 0.75}),
        ("banda1.0", {"band_in": 1.0, "band_out": 1.0}),
        ("atr10", {"atr_n": 10}),
        ("atr20", {"atr_n": 20}),
        ("vol0.30", {"vol_target": 0.30}),
        ("vol0.50", {"vol_target": 0.50}),
        ("stop2", {"stop_k": 2.0}),
        ("stop4", {"stop_k": 4.0}),
    ):
        sens[name] = run(replace(V81, name="v8.1_" + name, **kw), ep, bp, fe, P0, P1)["metrics"]
    out["sensitivity_v8_1"] = sens
    out["capital"] = {str(c): capital_check(base["v8.3"]["res"], c) for c in (50, 100)}
    out["capital_k1.25"] = {str(c): capital_check(base["v8.3_k1.25"]["res"], c) for c in (50, 100)}
    out["trades_v8"] = [
        {k: (float(v) if isinstance(v, (float, np.floating)) else v) for k, v in t.items()}
        for t in v8["trades"]
    ]
    out |= {"code_version": code_version(ROOT), "written_at": datetime.now(UTC).isoformat()}
    OUT.write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
    for k, m in out["runs"].items():
        print(
            k,
            {
                x: (round(m[x], 3) if isinstance(m.get(x), float) else m.get(x))
                for x in ("cagr", "sharpe", "max_dd_intrabar", "trades", "funding")
            },
        )


if __name__ == "__main__":
    main()

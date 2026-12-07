"""M007 — Instantánea SIMULADA (paper) de la candidata en observación M7_XS_CARRY [H=72, q=1/3, R=72].

Entrada: data/live/m007/snapshot_input.json con el funding liquidado de los últimos días y los
precios actuales, leídos con el conector Binance en solo lectura. Calcula la cartera objetivo de
la última decisión de la rejilla de 72 h con la MISMA función que el backtest (xs_weights) y la
dimensiona con capital.py y los filtros de producción para 300 y 500 USDT. Escribe
experiments/results/M007_paper_snapshot.json y añade una línea a M007_paper_ledger.jsonl
(registro prospectivo). Es simulación: no envía órdenes.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from oracle.futures import capital as cap
from oracle.futures.multi_families import xs_weights
from oracle.live.sizing import SizingRules

ROOT = Path(__file__).resolve().parents[1]
INP = ROOT / "data" / "live" / "m007" / "snapshot_input.json"
OUT = ROOT / "experiments" / "results" / "M007_paper_snapshot.json"
LEDGER = ROOT / "experiments" / "results" / "M007_paper_ledger.jsonl"
H, Q, R = 72, 1 / 3, 72
STOP_INDICATIVE = 0.15  # solo para mostrar el riesgo; la estrategia probada no lleva stop


def decision_close(now_s: int) -> int:
    """Último cierre de la rejilla de 72 h (múltiplos de 72 h desde el epoch, como decision_grid)."""
    return (now_s // (R * 3600)) * (R * 3600)


def main() -> None:
    data = json.loads(INP.read_text())
    syms = sorted(data["prices"])
    now = int(datetime.fromisoformat(data["fetched_at_utc"].replace("Z", "+00:00")).timestamp())
    t_dec = decision_close(now)
    lo, hi = t_dec - H * 3600, t_dec - 3600  # aperturas de las velas d−71 … d
    fsum = np.full(len(syms), np.nan)
    last_age = {}
    for j, s in enumerate(syms):
        ev = [
            (int(x["fundingTime"]) // 1000 // 3600 * 3600, float(x["fundingRate"]))
            for x in data["funding"].get(s, [])
        ]
        inwin = [r for t, r in ev if lo <= t <= hi]
        before = [t for t, _ in ev if t <= hi]
        if inwin and before:
            last_age[s] = (t_dec - max(before)) / 3600
            if last_age[s] <= 9:  # funding conocido (≤ 9 h), como en el backtest
                fsum[j] = sum(inwin)
    w = xs_weights(fsum[None, :], Q, -1)[0]
    prices = {s: float(data["prices"][s]["price"]) for s in syms}
    specs = json.loads((ROOT / "experiments/results/M007_production_specs.json").read_text())
    filters = cap.filters_from_specs(specs, syms)
    target = {s: float(w[j]) for j, s in enumerate(syms) if w[j] != 0}
    stops = {s: STOP_INDICATIVE for s in target}
    plans = {}
    for c in (300.0, 500.0):
        plan = cap.plan_portfolio(
            capital=c,
            weights=target,
            prices=prices,
            stops=stops,
            filters=filters,
            rules=SizingRules(),
        )
        plans[str(int(c))] = {
            p.symbol: {
                "qty": str(p.qty),
                "notional": p.notional,
                "side": p.side,
                "outcome": str(p.outcome),
                "risk_usdt_at_15pct": p.risk_usdt,
            }
            for p in plan.positions
        } | {"_summary": asdict(plan.summary())}
    snap: dict[str, Any] = {
        "strategy": "M7_XS_CARRY[H=72,q=1/3,R=72]",
        "status": "SIMULADO — candidata en observación; NO CONFIRMADA (p 0,162); sin dinero real",
        "decision_close_utc": datetime.fromtimestamp(t_dec, UTC).isoformat(),
        "next_decision_utc": datetime.fromtimestamp(t_dec + R * 3600, UTC).isoformat(),
        "data_fetched_utc": data["fetched_at_utc"],
        "source": data.get("source", "Binance MCP (lectura)"),
        "positions": [
            {
                "symbol": s,
                "side": "LARGO" if w[j] > 0 else "CORTO",
                "weight": float(w[j]),
                "funding_72h": float(fsum[j]),
                "ref_price": prices[s],
            }
            for j, s in enumerate(syms)
            if w[j] != 0
        ],
        "abstain": [
            {"symbol": s, "funding_72h": None if not np.isfinite(fsum[j]) else float(fsum[j])}
            for j, s in enumerate(syms)
            if w[j] == 0
        ],
        "sizing": plans,
        "stop_note": "Sin stop en la estrategia probada (pérdida máxima = nocional, 1×, aislado). "
        "Riesgo mostrado con un stop indicativo del 15 %; con stop 15×ATR el resultado "
        "histórico se anula (M007_capital.json).",
    }
    OUT.write_text(json.dumps(snap, indent=1, ensure_ascii=False, default=float) + "\n")
    with LEDGER.open("a", encoding="utf-8") as fh:
        fh.write(
            json.dumps(
                {"decision_close_utc": snap["decision_close_utc"], "positions": snap["positions"]},
                ensure_ascii=False,
            )
            + "\n"
        )
    print(json.dumps({k: snap[k] for k in ("decision_close_utc", "next_decision_utc")}))
    for p in snap["positions"]:
        print(
            p["symbol"], p["side"], round(p["weight"], 4), f"{p['funding_72h']:.6f}", p["ref_price"]
        )


if __name__ == "__main__":
    main()

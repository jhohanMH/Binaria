"""M007 — Capital necesario para la candidata en observación (M7_XS_CARRY congelada), con los filtros
de PRODUCCIÓN de Binance (M007_production_specs.json) y la regla de riesgo de ORACLE (1 % objetivo,
1,5 % de techo hasta el stop, a 1×, nocional ≤ 50 % por posición; abstención si no cabe).

1. Stop de protección por posición, misma regla que M006: el menor k de {4, 6, 8, 10, 15} con el
   que salta en ≤ 5 % de las posiciones abiertas en DEV. Se informa el efecto del stop en
   desarrollo y en confirmación (descriptivo: la confirmación ya se usó).
2. Para los últimos 20 reequilibrios de la confirmación (las carteras objetivo reales más recientes),
   con precios de marca de producción (2026-12-06): capital mínimo técnico, mínimo por riesgo
   (1 % y 1,5 %) y tabla 50…1000 USDT (posiciones abiertas, abstenciones, error de seguimiento,
   riesgo máximo, margen y coste de ida y vuelta).
Escribe experiments/results/M007_capital.json. No abre ventanas nuevas: la confirmación ya se
ejecutó; la carga es descriptiva y queda auditada con su motivo.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m007_common as cm
import m007_confirm as cf

from oracle.futures import capital as cap
from oracle.futures.multi import (
    PortfolioCosts,
    atr_rel_matrix,
    daily,
    decision_grid,
    simulate_portfolio,
    summary,
)
from oracle.live.sizing import SizingRules
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

OUT = cm.RES / "M007_capital.json"
STOP_GRID = (4.0, 6.0, 8.0, 10.0, 15.0)
CAPITALS = (50, 100, 150, 200, 250, 300, 500, 750, 1000, 1500, 2000)
REASON_CAP = (
    "M007: análisis de capital POSTERIOR a la confirmación única (descriptivo; nada se ajusta)"
)


def frozen() -> tuple[Any, dict[str, float], int]:
    fr = json.loads(cf.FROZEN.read_text())
    st = fr["strategies"][0]
    return (
        cf.family(st["family"]),
        {k: float(v) for k, v in st["params"].items()},
        int(st["rebalance_h"]),
    )


def stop_rule(mp: Any, fam: Any, kw: dict[str, float], r: int) -> dict[str, Any]:
    dec = decision_grid(mp, r)
    w = fam.fn(mp, dec, kw)
    opened = int((np.abs(np.diff(np.vstack([np.zeros(mp.N), w]), axis=0)) > 0).sum())
    atr = atr_rel_matrix(mp)
    res = {}
    chosen = None
    tick = cm.tick_array(mp.symbols)
    for k in STOP_GRID:
        run = simulate_portfolio(mp, dec, w, PortfolioCosts(), stop_k=k, atr=atr, tick=tick)
        rate = run.stops / max(opened, 1)
        x, _ = daily(run, cm.ts(cm.DEV_START), cm.ts(cm.DEV_END), from_active=True)
        res[str(k)] = {
            "stops": run.stops,
            "rate": rate,
            "dev_mean_bps_day": summary(x)["mean_bps_day"],
        }
        if chosen is None and rate <= 0.05:
            chosen = k
    base = simulate_portfolio(mp, dec, w, PortfolioCosts(), tick=tick)
    xb, _ = daily(base, cm.ts(cm.DEV_START), cm.ts(cm.DEV_END), from_active=True)
    return {
        "grid": res,
        "chosen_k": chosen,
        "dev_no_stop_mean_bps_day": summary(xb)["mean_bps_day"],
        "positions_opened_dev": opened,
    }


def main() -> None:
    fam, kw, r = frozen()
    dev = cm.load_panel(end=cm.DEV_END)
    sr = stop_rule(dev, fam, kw, r)
    k = float(sr["chosen_k"] or 15.0)
    ws = Workspace.open(ROOT := cm.ROOT)
    fr = json.loads(cf.FROZEN.read_text())
    cf.REASON = REASON_CAP  # la carga queda auditada con su propio motivo
    mp = cf.load_confirmation_panel(ws, fr["confirmation_universe"])
    dec = decision_grid(mp, r, start=cm.ts(cf.C_START))
    w = fam.fn(mp, dec, kw)
    atr = atr_rel_matrix(mp)
    tick = cm.tick_array(mp.symbols)
    with_stop = simulate_portfolio(mp, dec, w, PortfolioCosts(), stop_k=k, atr=atr, tick=tick)
    xs, _ = daily(with_stop, cm.ts(cf.C_START), cm.ts(cf.C_END))
    specs = json.loads((cm.RES / "M007_production_specs.json").read_text())
    live = {s for s, e in specs["symbols"].items() if e.get("status") == "TRADING"}
    filters = cap.filters_from_specs(specs, [s for s in mp.symbols if s in live])
    marks = {s: float(specs["symbols"][s]["markPrice"]) for s in filters}
    rules = SizingRules()
    snaps = []
    for i in range(max(0, dec.size - 20), dec.size):
        wt = {s: float(w[i, j]) for j, s in enumerate(mp.symbols) if s in filters and w[i, j] != 0}
        tot = sum(abs(v) for v in wt.values())
        if not wt or tot == 0:
            continue
        wt = {s: v / tot for s, v in wt.items()}  # sin los retirados: se renormaliza a bruto 1
        stops = {s: float(np.clip(k * atr[dec[i], mp.symbols.index(s)], 0.01, 0.49)) for s in wt}
        tech = cap.min_technical_capital(weights=wt, prices=marks, filters=filters)
        risk1 = cap.min_risk_capital(
            weights=wt, prices=marks, stops=stops, filters=filters, rules=rules, level=0.01
        )
        risk15 = cap.min_risk_capital(
            weights=wt, prices=marks, stops=stops, filters=filters, rules=rules, level=0.015
        )
        table = cap.capital_table(
            weights=wt, prices=marks, stops=stops, filters=filters, rules=rules, capitals=CAPITALS
        )
        snaps.append(
            {
                "decision_t": int(mp.t[dec[i]]),
                "n_positions": len(wt),
                "min_technical": tech.capital,
                "binding_technical": tech.binding_symbol,
                "min_risk_1pct": risk1.capital,
                "min_risk_1_5pct": risk15.capital,
                "median_stop": float(np.median(list(stops.values()))),
                "table": [asdict(row) for row in table],
            }
        )
    agg: dict[str, Any] = {}
    for key in ("min_technical", "min_risk_1pct", "min_risk_1_5pct"):
        v = np.array([s[key] for s in snaps], dtype=float)
        agg[key] = {
            "median": float(np.median(v)),
            "p90": float(np.quantile(v, 0.9)),
            "max": float(v.max()),
        }
    by_cap: dict[str, Any] = {}
    for ci, c in enumerate(CAPITALS):
        rows = [s["table"][ci] for s in snaps]
        by_cap[str(c)] = {
            "share_full_portfolio": float(np.mean([r_["n_open"] == r_["n_target"] for r_ in rows])),
            "avg_open": float(np.mean([r_["n_open"] for r_ in rows])),
            "avg_target": float(np.mean([r_["n_target"] for r_ in rows])),
            "avg_round_trip_cost_bps": float(np.mean([r_["round_trip_cost_bps"] for r_ in rows])),
            "max_risk_frac": float(np.max([r_["max_risk_frac"] for r_ in rows])),
        }
    out = {
        "strategy": fr["strategies"][0]["variant"],
        "status": "NO CONFIRMADA — candidata en observación; sin dinero real",
        "rules": asdict(rules),
        "stop_rule": sr,
        "confirmation_with_stop": summary(xs),
        "stops_in_confirmation": with_stop.stops,
        "live_symbols_used": sorted(filters),
        "marks_source": "markPrice de M007_production_specs.json (conector, 2026-12-06)",
        "aggregate_last20": agg,
        "by_capital": by_cap,
        "snapshots": snaps,
        "code_version": code_version(ROOT),
        "written_at": datetime.now(UTC).isoformat(),
    }
    OUT.write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "stop_rule": {k_: v for k_, v in sr.items() if k_ != "grid"},
                "confirmation_with_stop_mean": out["confirmation_with_stop"]["mean_bps_day"],
                "aggregate": agg,
                "by_capital": by_cap,
            },
            indent=1,
            default=float,
        )
    )


if __name__ == "__main__":
    main()

"""Misión 006 — Capital de 50 USDT frente a la candidata congelada (H-023 ETHUSDT) con los filtros de
PRODUCCIÓN de Binance (experiments/results/M006_binance_production_specs.json, leídos con el conector
del usuario) y la regla de riesgo del motor (riesgo objetivo 1 %, máximo 1,5 %, 1×, nocional ≤ 50 %).

Para cada operación de la candidata (DEV 2022-2023, selección 2024-2025 y holdout 2026, este último
ya usado por EXP-0012; uso descriptivo):
- distancia del stop (15 × ATR relativo de 24 h) y orden mínima del símbolo al precio de entrada;
- riesgo hasta el stop de la orden mínima, en USDT y en % de 50 USDT, y el capital con el que esa
  orden cumpliría el 1,5 % y el 1 %;
- pérdidas realizadas con la orden mínima (cuantiles, peor operación y racha), en USDT.
Escribe experiments/results/M006_capital.json.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import exp_0010_selection as sel  # noqa: E402
import exp_0012_diagnostics as diag  # noqa: E402
from m006_update_state import exchange_info_from_specs  # noqa: E402

from oracle.futures.hypotheses import families  # noqa: E402
from oracle.futures.lab import Costs, Panel, atr_rel, simulate  # noqa: E402
from oracle.live.filters import SymbolFilters  # noqa: E402
from oracle.live.sizing import SizingRules, size_position  # noqa: E402
from oracle.storage.datasets import code_version  # noqa: E402
from oracle.workspace import Workspace  # noqa: E402

CAPITAL = 50.0
OUT = ROOT / "experiments" / "results" / "M006_capital.json"
Q = (0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99)


def qs(x: np.ndarray, nd: int = 4) -> dict[str, float]:
    return {f"p{int(q * 100):02d}": round(float(np.quantile(x, q)), nd) for q in Q}


def period_report(
    p: Panel, frozen: dict[str, Any], f: SymbolFilters, a: str, b: str
) -> dict[str, Any]:
    params = {k: float(v) for k, v in frozen["params"].items()}
    h, k = int(params.pop("h")), float(frozen["stop_k"])
    fam = next(x for x in families() if x.name == frozen["family"])
    tr = simulate(p, fam.fn(p, params), h, Costs(), stop_k=k)
    m = diag.in_period(p, tr.entry_i, a, b)
    ei, net = tr.entry_i[m], tr.net[m]
    if ei.size == 0:
        return {"trades": 0}
    dist = k * atr_rel(p, 24)[ei]
    price = p.o[ei + 1]
    rules = SizingRules()
    rows = []
    for px, d in zip(price, dist, strict=True):
        qty = max(f.ceil_qty_for_notional(f.min_notional, Decimal(str(px))), f.market_min_qty)
        n = float(qty * Decimal(str(px)))
        risk = n * d + 2 * n * rules.taker_fee
        dec = size_position(CAPITAL, float(px), float(d), f, rules)
        rows.append((n, risk, dec.ok))
    notional = np.array([r[0] for r in rows])
    risk = np.array([r[1] for r in rows])
    pnl = net * notional  # USDT con la orden mínima
    eq = np.concatenate([[0.0], np.cumsum(pnl)])
    dd = float(np.max(np.maximum.accumulate(eq) - eq))
    losing = (pnl < 0).astype(int)
    streak = run = 0
    for x in losing:
        run = run + 1 if x else 0
        streak = max(streak, run)
    return {
        "trades": int(ei.size),
        "stop_distance": qs(dist),
        "entry_price": qs(price, 2),
        "min_order_notional_usdt": qs(notional, 2),
        "risk_to_stop_usdt": qs(risk, 3),
        "risk_to_stop_pct_of_50": qs(risk / CAPITAL, 4),
        "capital_needed_for_1_5pct": qs(risk / rules.max_risk_frac, 1),
        "capital_needed_for_1pct": qs(risk / rules.risk_frac, 1),
        "share_trades_allowed_at_50usdt": float(np.mean([r[2] for r in rows])),
        "realized_pnl_min_order_usdt": qs(pnl, 3),
        "worst_trade_usdt": round(float(pnl.min()), 3),
        "sum_pnl_min_order_usdt": round(float(pnl.sum()), 2),
        "max_drawdown_min_order_usdt": round(dd, 2),
        "max_losing_streak": int(streak),
    }


def main() -> None:
    conf = json.loads(diag.CONF.read_text())
    frozen = conf["frozen"]
    asset = frozen["asset"]
    f = SymbolFilters.from_exchange_info(exchange_info_from_specs(asset), asset.split("_")[0])
    ws = Workspace.open(ROOT)
    pdev = sel.panels(ws)[asset]
    ph = diag.holdout_panel(ws, asset, conf["new_datasets"])
    out: dict[str, Any] = {
        "code_version": code_version(ROOT),
        "capital_usdt": CAPITAL,
        "rules": {
            "risk_frac": SizingRules().risk_frac,
            "max_risk_frac": SizingRules().max_risk_frac,
            "leverage": SizingRules().leverage,
            "max_notional_frac": SizingRules().max_notional_frac,
            "taker_fee": SizingRules().taker_fee,
        },
        "filters_source": "experiments/results/M006_binance_production_specs.json",
        "variant": frozen["variant"],
        "stop_k": frozen["stop_k"],
        "periods": {},
    }
    for name, (a, b) in diag.PERIODS.items():
        p = ph if name == "HOLDOUT_2026" else pdev
        out["periods"][name] = period_report(p, frozen, f, a, b)
    out["written_at"] = datetime.now(UTC).isoformat()
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(out["periods"], indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

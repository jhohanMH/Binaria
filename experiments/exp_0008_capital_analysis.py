"""EXP-0008 — Compatibilidad del capital (50 USDT) con los filtros de Binance USDⓈ-M y la regla de
riesgo del 1 % por operación, a 1×, para la distancia de stop de la estrategia (3 × ATR de 24 h).

Filtros: los de Binance Futures **Testnet** leídos el 2026-12-06 con ``oracle-live check`` (la API de
producción responde 451 desde el entorno de desarrollo). El motor vuelve a leer los de PRODUCCIÓN al
arrancar y aplica estas mismas reglas; si difieren, manda lo que diga Binance en ese momento.
Comisión de referencia: taker 0,05 % (VIP 0; el motor usa la tarifa real de la cuenta).
"""

import json
from decimal import Decimal
from pathlib import Path

from oracle.live.filters import SymbolFilters
from oracle.live.sizing import SizingRules, minimum_capital, size_position

ROOT = Path(__file__).resolve().parent.parent
TESTNET_FILTERS_2026_12_06 = {
    "ETHUSDT": {"tick": "0.01", "step": "0.001", "min_qty": "0.001", "min_notional": "20"},
    "BTCUSDT": {"tick": "0.10", "step": "0.0001", "min_qty": "0.0001", "min_notional": "50"},
}
# Distancias de stop observadas (media de 3 × ATR24 relativo, EXP-0008): ETH ≈ 2,7 % (DEV y 2024),
# 3,1 % (ene-feb 2025); BTC ≈ 2,2-2,5 %. Se barre un rango que cubre la variación habitual.
STOPS = (0.015, 0.02, 0.025, 0.027, 0.031, 0.035, 0.04, 0.05, 0.06)
PRICES = {"ETHUSDT": (1400.0, 2500.0, 4000.0), "BTCUSDT": (45000.0, 90000.0)}


def filters(sym: str) -> SymbolFilters:
    f = TESTNET_FILTERS_2026_12_06[sym]
    info = {
        "symbols": [
            {
                "symbol": sym,
                "status": "TRADING",
                "filters": [
                    {
                        "filterType": "PRICE_FILTER",
                        "tickSize": f["tick"],
                        "minPrice": "0.01",
                        "maxPrice": "1000000",
                    },
                    {
                        "filterType": "LOT_SIZE",
                        "stepSize": f["step"],
                        "minQty": f["min_qty"],
                        "maxQty": "10000",
                    },
                    {
                        "filterType": "MARKET_LOT_SIZE",
                        "stepSize": f["step"],
                        "minQty": f["min_qty"],
                        "maxQty": "10000",
                    },
                    {"filterType": "MIN_NOTIONAL", "notional": f["min_notional"]},
                    {
                        "filterType": "PERCENT_PRICE",
                        "multiplierUp": "1.05",
                        "multiplierDown": "0.95",
                    },
                ],
            }
        ]
    }
    return SymbolFilters.from_exchange_info(info, sym)


rules = SizingRules()
out: dict[str, object] = {
    "capital_usdt": 50.0,
    "rules": rules.__dict__,
    "filters_source": "Binance Futures Testnet 2026-12-06",
    "rows": [],
}
rows: list[dict[str, object]] = []
for sym, prices in PRICES.items():
    f = filters(sym)
    for px in prices:
        for d in STOPS:
            sz = size_position(50.0, px, d, f, rules)
            exact = SizingRules(max_risk_frac=rules.risk_frac)
            rows.append(
                {
                    "symbol": sym,
                    "price": px,
                    "stop_dist": d,
                    "ok": sz.ok,
                    "qty": str(sz.qty),
                    "notional_usdt": round(sz.notional, 2),
                    "risk_usdt": round(sz.risk_usdt, 3),
                    "risk_pct_of_50": round(100 * sz.risk_frac, 2),
                    "reason": sz.reason,
                    "min_capital_exact_1pct": round(minimum_capital(px, d, f, exact), 1),
                }
            )
            print(
                sym,
                px,
                f"{d:.1%}",
                "OK" if sz.ok else "ABSTIENE",
                sz.qty,
                round(sz.notional, 2),
                f"riesgo {sz.risk_frac:.2%}",
                f"capital 1 % exacto ≥ {minimum_capital(px, d, f, exact):.0f}",
            )
out["rows"] = rows
(ROOT / "experiments/results/EXP-0008_capital_50usdt.json").write_text(
    json.dumps(out, indent=1, default=str) + "\n", encoding="utf-8"
)
_ = Decimal  # tipos exactos en filtros

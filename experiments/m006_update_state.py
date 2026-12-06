"""Misión 006 — Estado del panel móvil a partir de datos de la API OFICIAL de Binance.

Entrada (archivos JSON tal como los devuelve el conector Binance del usuario, solo lectura):
- ``--klines``: velas de 1 h de ETHUSDT (``futures_usds_klineCandlestickData``), ≥ 240 velas;
- ``--funding``: historial de funding (``futures_usds.getFundingRateHistory``), ≥ 300 liquidaciones.
Con la estrategia de ``--spec`` (por defecto, la congelada) calcula la señal, la posición simulada
abierta, las operaciones simuladas recientes y el tamaño para 50 USDT con los filtros de producción
verificados, y añade la validación publicada. Escribe ``--out`` (documento ``state/current`` del
panel). No envía órdenes ni usa datos de Binance Vision.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from oracle.futures.live_state import live_state

ROOT = Path(__file__).resolve().parents[1]


def exchange_info_from_specs(asset: str) -> dict[str, Any]:
    spec = json.loads((ROOT / "experiments/results/M006_binance_production_specs.json").read_text())
    sym = asset.split("_", maxsplit=1)[0]
    f = spec[sym]
    return {
        "symbols": [
            {
                "symbol": sym,
                "status": f["status"],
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
                    },
                ],
            }
        ]
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--klines", type=Path, required=True)
    ap.add_argument("--funding", type=Path, required=True)
    ap.add_argument("--spec", type=Path, default=ROOT / "config/strategies/m006_frozen.json")
    ap.add_argument(
        "--validation", type=Path, default=ROOT / "experiments/results/M006_validation_summary.json"
    )
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--now", type=int, default=None, help="epoch s (por defecto, ahora)")
    a = ap.parse_args()
    spec = json.loads(a.spec.read_text())
    kl = json.loads(a.klines.read_text())
    fu = json.loads(a.funding.read_text())
    now = a.now or int(time.time())
    live = live_state(spec, kl, fu, exchange_info_from_specs(spec["asset"]), now_s=now)
    val = json.loads(a.validation.read_text()) if a.validation.exists() else {}
    doc = {
        "version": 1,
        "strategy": spec,
        "live": live,
        "validation": val.get("rows", []),
        "validation_note": val.get("note", ""),
        "rule": spec.get("rule_text", ""),
        "updated_at_s": now,
    }
    a.out.write_text(json.dumps(doc, ensure_ascii=False, default=float) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "signal_now": live["signal_now"],
                "position": live["position"],
                "funding_z": live["funding_z"],
            },
            default=float,
        )
    )


if __name__ == "__main__":
    main()

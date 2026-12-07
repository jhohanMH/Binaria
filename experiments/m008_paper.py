"""M008 — Libro SIMULADO (paper) del carry cubierto congelado M8_ALWAYS_HEDGED[,R=8].

Entrada: data/live/m008/snapshot_input.json, con los precios spot, la marca y el último funding de
los 20 pares de confirmación, leídos con el conector de Binance en solo lectura.

Aplica la regla congelada: todas las coberturas elegibles a la vez con pesos iguales. Elegible =
- precio spot y del perpetuo;
- |marca/spot − 1| ≤ 5 %;
- perpetuo en TRADING desde hace ≥ 30 días;
- funding conocido.

La dimensiona por nivel de capital con los filtros de producción: cantidad igual en las dos patas,
redondeada al paso más grueso, y ≥ 1,2 × el mínimo del exchange.

Escribe experiments/results/M008_paper_snapshot.json y añade una línea a
M008_paper_ledger.jsonl (registro prospectivo). Es simulación: no envía órdenes ni transfiere
fondos.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m008_capital as c8

from oracle.futures.carry import MAX_BASIS, PERP_FEE, SPOT_FEE

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "experiments" / "results"
INP = ROOT / "data" / "live" / "m008" / "snapshot_input.json"
OUT = RES / "M008_paper_snapshot.json"
LEDGER = RES / "M008_paper_ledger.jsonl"
CAPITALS = (100, 250, 500, 1000)
MIN_AGE_DAYS = 30


def _floor_step(x: float, step: float) -> float:
    return math.floor(x / step + 1e-9) * step if step > 0 else x


def eligibility(
    sym: str, data: dict[str, Any], perp: dict[str, Any], now: datetime
) -> tuple[bool, str]:
    p, sp = data["perp"].get(sym), data["spot_price"].get(sym)
    spec = perp.get(sym) or {}
    if not p or not sp:
        return False, "sin precio spot o del perpetuo"
    if spec.get("status") != "TRADING":
        return False, "el perpetuo no está en TRADING"
    onboard = spec.get("onboardDate")
    if onboard and (now - datetime.fromisoformat(onboard).replace(tzinfo=UTC)).days < MIN_AGE_DAYS:
        return False, "cotiza hace menos de 30 días"
    if p.get("lastFundingRate") in (None, ""):
        return False, "funding desconocido"
    basis = float(p["markPrice"]) / float(sp) - 1.0
    if abs(basis) > MAX_BASIS:
        return False, f"base {basis:+.2%} fuera de ±5 %"
    return True, "cubrir"


def book(
    capital: int, syms: list[str], data: dict[str, Any], specs: dict[str, Any]
) -> dict[str, Any]:
    perp, spot = specs["perp"], specs["spot"]
    mins = {s: c8.leg_minimum(s, perp, spot) or math.inf for s in syms}
    order = sorted(syms, key=lambda s: (mins[s], syms.index(s)))
    n, leg = 0, 0.0
    for k in range(1, len(order) + 1):
        lk = capital / (2 * k * c8.BUFFER)
        if lk >= c8.ROUND_PAD * max(mins[s] for s in order[:k]):
            n, leg = k, lk
    rows, cost, carry8h, held = [], 0.0, 0.0, order[:n]
    for s in held:
        px_s, px_p = float(data["spot_price"][s]), float(data["perp"][s]["markPrice"])
        step = max(float(perp[s].get("stepSize") or 0), float(spot[s].get("stepSize") or 0))
        qty = _floor_step(leg / max(px_s, px_p), step)
        ns, np_ = qty * px_s, qty * px_p
        fr = float(data["perp"][s]["lastFundingRate"])
        c_in = ns * (SPOT_FEE + c8.SLIP) + np_ * (PERP_FEE + c8.SLIP)
        cost += c_in
        carry8h += np_ * fr
        rows.append(
            {
                "symbol": s,
                "action": "LARGO spot + CORTO perpetuo 1× (cobertura)",
                "qty": qty,
                "spot_entry": px_s,
                "perp_entry": px_p,
                "spot_notional": round(ns, 4),
                "perp_notional": round(np_, 4),
                "perp_margin_1x": round(np_, 4),
                "last_funding_rate": fr,
                "funding_per_settlement_usdt": round(np_ * fr, 5),
                "entry_cost_usdt": round(c_in, 4),
                "liq_price_approx": round(px_p * 2 / 1.005, 8),
                "topup_alert_price": round(px_p * 1.25, 8),
            }
        )
    return {
        "capital": capital,
        "pairs": n,
        "notional_per_leg_target": round(leg, 2),
        "positions": rows,
        "entry_cost_usdt": round(cost, 4),
        "funding_next_settlement_usdt": round(carry8h, 5),
        "funding_annualized_on_capital": (carry8h * 3 * 365 / capital) if capital else None,
        "not_held_for_capital": [s for s in order if s not in held],
    }


def main() -> None:
    data = json.loads(INP.read_text())
    frozen = json.loads((ROOT / "config/strategies/m008_frozen.json").read_text())
    universe = frozen["confirmation_universe"]
    perp = json.loads((RES / "M007_production_specs.json").read_text())["symbols"]
    spot = dict(json.loads((RES / "M008_spot_specs.json").read_text())["symbols"])
    spot |= json.loads((RES / "M008_unew_spot_specs.json").read_text())["symbols"]
    now = datetime.fromisoformat(data["fetched_utc"].replace("Z", "+00:00"))
    status = {s: eligibility(s, data, perp, now) for s in universe}
    elig = [s for s in universe if status[s][0]]
    snap = {
        "strategy": frozen["strategy"]["variant"],
        "status": "SIMULADO — paper; sin dinero real; la página no envía órdenes ni transfiere",
        "data_fetched_utc": data["fetched_utc"],
        "source": data["source"],
        "eligible": elig,
        "abstain": [{"symbol": s, "reason": status[s][1]} for s in universe if not status[s][0]],
        "signals": {
            s: {
                "basis": float(data["perp"][s]["markPrice"]) / float(data["spot_price"][s]) - 1,
                "last_funding_rate": float(data["perp"][s]["lastFundingRate"]),
                "next_funding_utc": datetime.fromtimestamp(
                    data["perp"][s]["nextFundingTime"] / 1000, UTC
                ).isoformat(),
                "decision": status[s][1],
            }
            for s in universe
            if s in data["perp"] and s in data["spot_price"]
        },
        "books": {str(c): book(c, elig, data, {"perp": perp, "spot": spot}) for c in CAPITALS},
        "rule": "Todas las coberturas elegibles a la vez, pesos iguales; reequilibrio cada 8 h con "
        "banda del 25 %; sin stop (cobertura). Reponer margen del corto si el precio sube ≥ 25 % "
        "desde la última reposición (transferencia interna Spot → Futuros que hace el usuario, no "
        "el sistema).",
        "written_at": datetime.now(UTC).isoformat(),
    }
    OUT.write_text(json.dumps(snap, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    with LEDGER.open("a", encoding="utf-8") as fh:
        fh.write(
            json.dumps(
                {
                    "ts": data["fetched_utc"],
                    "eligible": len(elig),
                    "mean_last_funding": sum(snap["signals"][s]["last_funding_rate"] for s in elig)
                    / max(len(elig), 1),
                    "book_500": {
                        p["symbol"]: [p["qty"], p["spot_entry"], p["perp_entry"]]
                        for p in snap["books"]["500"]["positions"]
                    },
                },
                ensure_ascii=False,
            )
            + "\n"
        )
    for c, b in snap["books"].items():
        print(c, b["pairs"], b["entry_cost_usdt"], b["funding_next_settlement_usdt"])
    print("elegibles", len(elig), "abstención", snap["abstain"])


if __name__ == "__main__":
    main()

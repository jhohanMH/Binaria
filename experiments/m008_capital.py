"""M008 — Capital del carry cubierto congelado (M8_ALWAYS_HEDGED) por niveles de capital.

1. Dimensionado con los filtros de producción (solo lectura): cuántas coberturas caben con
   pesos iguales, nocional por pata, margen 1×, costes y riesgo de cola por par.
2. Sensibilidad DESCRIPTIVA en desarrollo (2022-07…2025-02, datos ya usados; no decide nada):
   rendimiento de carteras de k pares al azar (lo que puede sostener un capital pequeño).
3. Carga operativa en desarrollo: cuántas veces por año el precio de un par sube un 25 % desde la
   última reposición de margen (cada vez exige una transferencia interna Spot → Futuros, que el
   sistema NO hace: la haría el usuario).
Escribe experiments/results/M008_capital.json.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m007_common as cm
import m008_screen as s8

from oracle.futures.carry import PERP_FEE, SPOT_FEE, _eligible, _pairs
from oracle.futures.multi import MultiPanel, daily, decision_grid, simulate_portfolio, summary
from oracle.storage.datasets import code_version

RES = cm.RES
OUT = RES / "M008_capital.json"
LEVELS = (50, 100, 150, 200, 250, 300, 500, 1000, 2000)
BUFFER = 1.10  # 10 % de colchón: redondeos, comisiones y reposición de margen
ROUND_PAD = 1.2  # nocional por pata ≥ 1,2 × mínimo del exchange (redondeo del paso)
SLIP = 0.0001
OOS = ("2022-07-01", cm.SEL_END)
SUBSET_K = (1, 2, 3, 5, 8, 12)
SUBSET_REPS = 100


def leg_minimum(sym: str, perp: dict[str, Any], spot: dict[str, Any]) -> float | None:
    """Nocional mínimo por pata (USDT): el mayor de los mínimos spot y perpetuo, incluida la
    cantidad mínima al precio de marca."""
    p, s = perp.get(sym), spot.get(sym)
    if not p or not s or p.get("status") != "TRADING":
        return None
    mark = float(p.get("markPrice") or 0)
    need = [float(p.get("minNotional") or 5), float(s.get("minNotional") or 5)]
    if mark > 0:
        need += [float(p.get("minQty") or 0) * mark, float(s.get("minQty") or 0) * mark]
    return max(need)


def sizing(universe: list[str]) -> dict[str, Any]:
    perp = json.loads((RES / "M007_production_specs.json").read_text())["symbols"]
    spot = dict(json.loads((RES / "M008_spot_specs.json").read_text())["symbols"])
    spot |= json.loads((RES / "M008_unew_spot_specs.json").read_text())["symbols"]
    mins = {s: leg_minimum(s, perp, spot) for s in universe}
    tradable = sorted((m, i, s) for i, s in enumerate(universe) if (m := mins[s]) is not None)
    rows = {}
    for c in LEVELS:
        best: tuple[int, float, list[str]] = (0, 0.0, [])
        for n in range(1, len(tradable) + 1):
            # los n pares de menor mínimo (a igualdad, el de más volumen en 2024-12)
            chosen = tradable[:n]
            leg = c / (2 * n * BUFFER)
            if leg >= ROUND_PAD * max(m for m, _i, _s in chosen):
                best = (n, leg, [s for _m, _i, s in chosen])
        n, leg, syms = best
        cost_rt = 2 * (SPOT_FEE + SLIP) + 2 * (PERP_FEE + SLIP)  # por par, sobre N
        rows[str(c)] = {
            "pairs": n,
            "symbols": syms,
            "notional_per_leg": round(leg, 2),
            "spot_cash": round(n * leg, 2),
            "perp_margin_1x": round(n * leg, 2),
            "buffer": round(c - 2 * n * leg, 2),
            "entry_cost_usdt": round(n * leg * (SPOT_FEE + PERP_FEE + 2 * SLIP), 4),
            "round_trip_cost_usdt": round(n * leg * cost_rt, 4),
            "gross_exposure": round(2 * n * leg / c, 3) if c else None,
            "full_universe": n == len(tradable),
        }
    full_min = 2 * len(tradable) * BUFFER * ROUND_PAD * max(m for m, _i, _s in tradable)
    return {
        "leg_minimum_usdt": mins,
        "levels": rows,
        "min_capital_full_universe": math.ceil(full_min),
        "assumptions": {
            "buffer": BUFFER,
            "round_pad": ROUND_PAD,
            "spot_fee": SPOT_FEE,
            "perp_fee": PERP_FEE,
            "slippage": SLIP,
            "leverage": "1× aislado; margen = nocional",
        },
    }


def subset_weights(mp: MultiPanel, dec: np.ndarray, keep: np.ndarray) -> np.ndarray:
    """La regla congelada (todas las coberturas elegibles, pesos iguales) sobre un subconjunto."""
    elig = _eligible(mp, dec)[:, keep]
    w = np.zeros((dec.size, mp.N))
    pairs = [_pairs(mp)[k] for k in keep]
    for i in range(dec.size):
        n = int(elig[i].sum())
        for p in np.flatnonzero(elig[i]):
            i_s, i_p, _s = pairs[p]
            w[i, i_s], w[i, i_p] = 0.5 / n, -0.5 / n
    return w


def subsets(mp: MultiPanel) -> dict[str, Any]:
    rng = np.random.default_rng(20261207)
    core = s8.core_pairs(mp, *OOS)
    dec = decision_grid(mp, 8, start=cm.ts(OOS[0]))
    tick = s8.ticks(mp)
    out: dict[str, Any] = {"core_pairs": len(core)}
    for k in SUBSET_K:
        means = []
        for _ in range(SUBSET_REPS):
            keep = rng.choice(core, size=k, replace=False)
            w = subset_weights(mp, dec, keep)
            res = simulate_portfolio(
                mp, dec, w, s8.COSTS, band=s8.BAND, tick=tick, fee=mp.meta["fee"]
            )
            x, _ = daily(res, cm.ts(OOS[0]), cm.ts(OOS[1]), from_active=True)
            means.append(float(x.mean() * 1e4) if x.size else np.nan)
        a = np.array(means)
        out[str(k)] = {
            "mean_bps_day": float(np.nanmean(a)),
            "median_bps_day": float(np.nanmedian(a)),
            "p10_bps_day": float(np.nanquantile(a, 0.10)),
            "p90_bps_day": float(np.nanquantile(a, 0.90)),
            "share_negative": float(np.mean(a < 0)),
            "reps": SUBSET_REPS,
        }
    w = subset_weights(mp, dec, core)
    res = simulate_portfolio(mp, dec, w, s8.COSTS, band=s8.BAND, tick=tick, fee=mp.meta["fee"])
    x, _ = daily(res, cm.ts(OOS[0]), cm.ts(OOS[1]), from_active=True)
    out["all_core"] = summary(x)
    return out


def topups(mp: MultiPanel, threshold: float = 0.25) -> dict[str, Any]:
    """Subidas del +25 % desde la última reposición, por par y año, en el periodo OOS."""
    m = (mp.t >= cm.ts(OOS[0])) & (mp.t < cm.ts(OOS[1]))
    per_year = []
    for _i_s, i_p, _s in _pairs(mp):
        c = mp.c[m, i_p]
        c = c[np.isfinite(c)]
        if c.size < 24 * 90:
            continue
        ref, n = c[0], 0
        for v in c:
            if v >= ref * (1 + threshold):
                n += 1
                ref = v
            elif v <= ref / (1 + threshold):
                ref = v  # el margen sobra: no hace falta transferir
        per_year.append(n / (c.size / 8760))
    a = np.array(per_year)
    return {
        "threshold": threshold,
        "pairs": int(a.size),
        "median_per_pair_year": float(np.median(a)),
        "p90_per_pair_year": float(np.quantile(a, 0.9)),
        "max_per_pair_year": float(a.max()),
    }


def main() -> None:
    universe = json.loads((RES / "M008_universe.json").read_text())["universe"]
    out: dict[str, Any] = {"strategy": "M8_ALWAYS_HEDGED[,R=8]", "sizing_unew": sizing(universe)}
    syms = [s for s in cm.universe() if not s.startswith("1000")]
    mp = s8.load_hedged(syms, cm.DEV_START, cm.SEL_END)
    out["dev_subsets"] = subsets(mp)
    out["dev_margin_topups"] = topups(mp)
    out |= {"code_version": code_version(cm.ROOT), "written_at": datetime.now(UTC).isoformat()}
    OUT.write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
    for c, r in out["sizing_unew"]["levels"].items():
        print(c, r["pairs"], r["notional_per_leg"], r["round_trip_cost_usdt"])
    for k, r in out["dev_subsets"].items():
        if isinstance(r, dict) and "share_negative" in r:
            print(
                "k", k, round(r["mean_bps_day"], 3), round(r["p10_bps_day"], 3), r["share_negative"]
            )
    print(out["dev_margin_topups"], out["sizing_unew"]["min_capital_full_universe"])


if __name__ == "__main__":
    main()

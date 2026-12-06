"""Misión 006 — Resumen de validación de la candidata congelada (H-023 ETHUSDT) para el panel y el informe.

Solo lee resultados ya publicados: EXP-0009 (DEV), EXP-0010 (selección y robustez), EXP-0012
(confirmación única en el holdout 2026 y su diagnóstico post hoc) y M006_capital. No calcula nada nuevo.
Escribe experiments/results/M006_validation_summary.json (``rows`` alimenta la tabla del panel).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "experiments" / "results"
OUT = RES / "M006_validation_summary.json"
ASSET, FAMILY = "ETHUSDT_PERP", "H023_EFFICIENT_TREND"


def read(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((RES / name).read_text())
    return data


def row(name: str, s: dict[str, Any], verdict: str, **extra: Any) -> dict[str, Any]:
    return {
        "name": name,
        "trades": s["trades"],
        "mean_net_bps": s["mean_net_bps"],
        "hit_rate": s["hit_rate"],
        "p": s["p_mean_le_0"],
        "verdict": verdict,
    } | extra


def main() -> None:
    dev = read("EXP-0009_dev_screen.json")["assets"][ASSET]["families"][FAMILY]["oof"]
    sel = read("EXP-0010_selection.json")["results"][f"{ASSET}|{FAMILY}"]["oof"]
    conf = read("EXP-0012_confirmation.json")
    diag = read("EXP-0012_diagnostics.json")
    rob = read("EXP-0010_robustness.json")
    cap = read("M006_capital.json")
    ho = diag["strategy"]["HOLDOUT_2026"]
    calibration = {
        "source": "holdout 2026 (fuera de muestra, estrategia congelada)",
        "hit_rate": conf["periods"]["2026_FULL"]["hit_rate"],
        "mean_net_bps": conf["periods"]["2026_FULL"]["mean_net_bps"],
        "by_side": {k: ho[k] for k in ("LARGO", "CORTO")},
    }
    rows = [
        row(
            "DEV 2022-2023 · walk-forward de la familia",
            dev,
            "No pasó el cribado (p ≥ 0,10)",
        ),
        row(
            "Selección 2024-2025 · walk-forward",
            sel,
            "No elegible; positiva pero no significativa",
        ),
        row(
            "Holdout 2026 · congelada, prueba única",
            conf["periods"]["2026_FULL"],
            "NO CONFIRMADA",
            calibration=calibration,
        ),
        row("2026 enero-junio", conf["periods"]["2026_H1"], "—"),
        row("2026 julio-noviembre", conf["periods"]["2026_H2"], "—"),
        row(
            "Referencia: siempre largo 48 h (2026)",
            conf["benchmark_always_long_same_h"],
            "Referencia",
        ),
    ]
    cap_sel = cap["periods"]["SELECCION"]
    out = {
        "asset": ASSET,
        "family": FAMILY,
        "variant": conf["frozen"]["variant"],
        "status": "NO CONFIRMADA — candidata en observación prospectiva (simulada); sin dinero real",
        "rows": rows,
        "note": (
            "DEV y selección: walk-forward por familia (la variante se elige con datos anteriores a "
            "cada pliegue). Holdout 2026: la única prueba limpia, una sola vez, con la estrategia "
            "congelada y publicada antes: NO CONFIRMADA (media neta −42,8 pb por operación). "
            "Sin ventaja demostrada: no deposite dinero para esta estrategia."
        ),
        "robustness_in_sample_variant": {
            "note": "Variante congelada en DEV y selección (dentro de muestra para la elección).",
            "placebo_percentile": {k: v["strategy_percentile"] for k, v in rob["placebo"].items()},
            "costs_fee2x_slip5bp_mean_net_bps": {
                k: v["mean_net_bps"] for k, v in rob["costs"]["fee×2|slip5bp"].items()
            },
            "always_long_same_h_mean_net_bps": {
                k: v["mean_net_bps"] for k, v in rob["benchmarks"]["always_long_same_h"].items()
            },
        },
        "holdout_diagnostics": {
            "mean_gross_bps": ho["mean_gross_bps"],
            "mean_costs_bps": ho["mean_costs_bps"],
            "mean_funding_bps": ho["mean_funding_bps"],
            "by_side": calibration["by_side"],
            "family_2026": diag["family_2026_summary"],
            "eth_return_2026": diag["market"]["HOLDOUT_2026"]["eth_return"],
        },
        "capital_50usdt": {
            "min_order_notional_usdt_median": cap_sel["min_order_notional_usdt"]["p50"],
            "stop_distance_median": cap_sel["stop_distance"]["p50"],
            "risk_to_stop_pct_of_50_median": cap_sel["risk_to_stop_pct_of_50"]["p50"],
            "capital_needed_1_5pct_median": cap_sel["capital_needed_for_1_5pct"]["p50"],
            "capital_needed_1pct_median": cap_sel["capital_needed_for_1pct"]["p50"],
            "share_trades_allowed_at_50usdt": {
                k: v["share_trades_allowed_at_50usdt"] for k, v in cap["periods"].items()
            },
        },
        "sources": [
            "EXP-0009_dev_screen.json",
            "EXP-0010_selection.json",
            "EXP-0010_robustness.json",
            "EXP-0012_freeze.json",
            "EXP-0012_confirmation.json",
            "EXP-0012_diagnostics.json",
            "M006_capital.json",
        ],
        "written_at": datetime.now(UTC).isoformat(),
    }
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(rows, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

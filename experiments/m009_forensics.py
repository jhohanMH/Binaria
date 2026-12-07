"""M009 — Base forense v1: importa las 153 operaciones de v8 (OBSERVADAS en el motor del autor) y las de
la reproducción independiente (RECONSTRUIDAS), aplica la autopsia generalizada y evalúa filtros
frente a controles aleatorios equiparados. Descriptivo sobre datos ya usados: nada se confirma aquí.

Escribe experiments/results/M009_forensics.json.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from oracle.forensics.trades import assert_pre_entry, concentration, evaluate_filter

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "knowledge" / "eth_lineage" / "operaciones_v8_eth_diagnostico.csv"
OUT = ROOT / "experiments" / "results" / "M009_forensics.json"
PRE = [
    "x_dist_ema_atr",
    "x_btc_dist_ema_atr",
    "x_er_45",
    "x_n_cross_45",
    "x_vol_30d",
    "x_fund_last",
]
POST = [
    "res_R",
    "mfe_R",
    "mae_R",
    "fomc_en_op",
    "ipc_en_op",
    "stop_tras_evento_8h",
    "evento_registro_en_op",
]


def autopsy(r: dict[str, Any]) -> str:
    """Clasificación de una operación con diagnósticos retrospectivos (no predictivos)."""
    if r["net"] > 0:
        return "GANADORA"
    if r["why"] == "senal_btc":
        return "GIRO_BTC (cambio de régimen del filtro)"
    if r["mfe_R"] >= 1.0:
        return "DEVOLVIÓ GANANCIA (salida tardía o stop holgado)"
    if r["mfe_R"] < 0.25:
        return "DIRECCIÓN INCORRECTA (nunca fue a favor)"
    if abs(r["res_R"]) < 0.1:
        return "MOVIMIENTO INSUFICIENTE PARA COSTES"
    return "PÉRDIDA ORDINARIA (ruido dentro del stop)"


def main() -> None:
    df = pl.read_csv(SRC)
    assert_pre_entry(PRE)
    rows = df.to_dicts()
    net = df.get_column("net").to_numpy()
    cats: dict[str, dict[str, float]] = {}
    for r in rows:
        c = autopsy(r)
        d = cats.setdefault(c, {"n": 0, "net": 0.0})
        d["n"] += 1
        d["net"] += float(r["net"])
    agree = {}
    for r in rows:
        key = f"{r['tipo']} → {autopsy(r)}"
        agree[key] = agree.get(key, 0) + 1
    dist = df.get_column("x_dist_ema_atr").to_numpy()
    block = df.get_column("bloque").to_numpy()
    filters = {
        "evitar entradas a ≤ 0,25 ATR de la EMA (afirmación g)": dist > 0.25,
        "evitar entradas a ≤ 0,5 ATR de la EMA (aprox. de la banda de v8.1)": dist > 0.5,
        "evitar entradas con vol 30 d en el tercio alto": df.get_column("x_vol_30d").to_numpy()
        <= np.quantile(df.get_column("x_vol_30d").to_numpy(), 2 / 3),
        "evitar entradas con ≥ 3 cruces de EMA en 45 velas": df.get_column(
            "x_n_cross_45"
        ).to_numpy()
        < 3,
    }
    rep = {
        k: {
            "sin_estratos": evaluate_filter(net, m, reps=3000, seed=1).as_dict(),
            "por_bloque": evaluate_filter(net, m, strata=block, reps=3000, seed=2).as_dict(),
        }
        for k, m in filters.items()
    }
    audit = json.loads((ROOT / "experiments/results/M009_eth_trend_audit.json").read_text())
    rec = np.array([t["net"] for t in audit["trades_v8"]])
    out = {
        "source_observed": str(SRC.relative_to(ROOT)),
        "n_observed": len(rows),
        "n_reconstructed": int(rec.size),
        "pre_entry_features": PRE,
        "post_hoc_diagnostics": POST,
        "concentration_observed": concentration(net, 10),
        "concentration_reconstructed": concentration(rec, 10),
        "autopsy_categories": cats,
        "author_vs_oracle_labels": agree,
        "filters": rep,
        "note": "Descriptivo sobre datos ya usados; los filtros son hipótesis, no mejoras demostradas. "
        "La evaluación por operación ignora la dependencia de trayectoria (reentradas): la banda real de "
        "v8.1 se mide por reejecución completa en M009_eth_trend_audit.json.",
        "written_at": datetime.now(UTC).isoformat(),
    }
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float) + "\n")
    print(json.dumps(out["concentration_observed"]), json.dumps(out["concentration_reconstructed"]))
    for c, d in cats.items():
        print(c, d)
    for k, v in rep.items():
        s = v["sin_estratos"]
        print(
            k,
            "| quitadas",
            s["removed"],
            "perdedoras evitadas",
            s["losers_avoided"],
            "ganadoras sacrificadas",
            s["winners_sacrificed"],
            "neto quitado",
            round(s["net_removed"], 1),
            "pct azar",
            round(s["random_pct_net"], 3),
            "| por bloque",
            round(v["por_bloque"]["random_pct_net"], 3),
        )


if __name__ == "__main__":
    main()

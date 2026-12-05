"""EXP-0002 — Potencia estadística y tamaño muestral formales (corrige y amplía FASE_0 §D).

TIPO: analítico + verificación empírica de dependencia MECÁNICA en el sandbox metodológico.
No evalúa hipótesis predictivas.

DISEÑO (fijado y confirmado en git ANTES de ejecutar):
* H0: p ≤ p0 = 1/(1+r) sobre operaciones no empatadas (empate reembolsado) — EV ≤ 0.
  H1: p = p0 + δ. Prueba binomial EXACTA unilateral, α = 0,05 familiar con Bonferroni (α/m),
  potencia 0,80. Se informa n por aproximación normal, primer n exacto que alcanza la potencia y
  n estable (desde el cual la potencia no vuelve a caer: diente de sierra de la binomial).
* Rejilla: pago neto r ∈ {0.70, 0.75, 0.80, 0.85, 0.90, 0.95}; δ ∈ {0.01, 0.02, 0.03, 0.05};
  m ∈ {1, 10, 100, 1000}.
* Dependencia: DEFF por solapamiento (paseo aleatorio, signos: (2/π)·asin(f)) para horizontes
  60/300/900 s y separaciones 60/300/900/3600/86400 s; DEFF AR(1) para ρ ∈ {0, .05, .1, .2, .3}.
* Empates: p_tie ∈ {0, 0.003, 0.05, 0.20}.
* Frecuencia: operaciones/día ∈ {1, 5, 20, 100, 1440} → días de calendario, incluyendo el DEFF de
  solapamiento correspondiente a la separación 86400/frecuencia.
* Segmentación: m = activos × horizontes × hipótesis para (2, 3, 15) y (5, 3, 15).
* Verificación empírica (sandbox 2024-01-01..07, BTCUSDT y ETHUSDT spot, LAST@1s): correlación
  del indicador CALL_WIN entre decisiones separadas k·60 s SOLO para retardos solapados
  (k < h/60), comparada con (2/π)·asin(1 − k·60/h). Los retardos NO solapados no se calculan a
  propósito: su autocorrelación es información predictiva (hipótesis tipo H-009) y no debe
  examinarse fuera del protocolo de hipótesis.

Uso: uv run python experiments/exp_0002_power_analysis.py
"""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from oracle.domain import UseCase
from oracle.labels.contract import outcomes_from_prices
from oracle.stats.power import (
    ar1_design_effect,
    breakeven,
    exact_n,
    overlap_design_effect,
    required_total_trades,
)
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "EXP-0002.json"
DATASETS = json.loads((ROOT / "audits/evidence/AUD-0002_datasets.json").read_text(encoding="utf-8"))
ALPHA, POWER = 0.05, 0.80
US = 1_000_000


def analytic() -> dict[str, Any]:
    grid = []
    for r in (0.70, 0.75, 0.80, 0.85, 0.90, 0.95):
        p0 = breakeven(r)
        for delta in (0.01, 0.02, 0.03, 0.05):
            for m in (1, 10, 100, 1000):
                e = exact_n(p0, delta, ALPHA / m, POWER)
                grid.append(
                    {
                        "payout_net": r,
                        "p0": round(p0, 6),
                        "delta": delta,
                        "m_tests": m,
                        "alpha_per_test": ALPHA / m,
                        "n_normal": e.normal_approx,
                        "n_exact_first": e.first_reaching,
                        "n_exact_stable": e.stable_from,
                        "exact_power_at_normal_n": round(e.power_at_normal_approx, 4),
                    }
                )
    deff_overlap = {
        f"h{h}_s{s}": overlap_design_effect(h, s)
        for h in (60, 300, 900)
        for s in (60, 300, 900, 3600, 86400)
    }
    deff_ar1 = {str(rho): ar1_design_effect(rho) for rho in (0.0, 0.05, 0.1, 0.2, 0.3)}
    base = exact_n(breakeven(0.80), 0.02, ALPHA, POWER).stable_from
    base100 = exact_n(breakeven(0.80), 0.02, ALPHA / 100, POWER).stable_from
    ties = {
        str(pt): {
            "m1": required_total_trades(base, p_tie=pt),
            "m100": required_total_trades(base100, p_tie=pt),
        }
        for pt in (0.0, 0.003, 0.05, 0.20)
    }
    freq = {}
    for tpd in (1, 5, 20, 100, 1440):
        spacing = 86_400 / tpd
        row = {}
        for h in (60, 300, 900):
            d = overlap_design_effect(h, spacing)
            total = required_total_trades(base100, deff=d)
            row[f"h{h}"] = {
                "deff": round(d, 3),
                "trades_needed": total,
                "calendar_days": round(total / tpd, 1),
            }
        freq[str(tpd)] = row
    seg = {}
    for assets, horizons, hyps in ((2, 3, 15), (5, 3, 15)):
        m = assets * horizons * hyps
        n = exact_n(breakeven(0.80), 0.02, ALPHA / m, POWER).stable_from
        seg[f"{assets}x{horizons}x{hyps}"] = {
            "m_tests": m,
            "n_per_segment": n,
            "n_total_all_segments": n * m,
        }
    return {
        "grid": grid,
        "deff_overlap": deff_overlap,
        "deff_ar1": deff_ar1,
        "ties_total_trades_payout080_delta002": ties,
        "frequency_payout080_delta002_m100": freq,
        "segmentation_payout080_delta002": seg,
    }


def empirical_overlap(ws: Workspace) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for sym in ("BTCUSDT", "ETHUSDT"):
        df = ws.datasets.load(
            DATASETS[f"spot_aggTrades_{sym}_2024W01"]["dataset_id"],
            purpose="methodology",
            use=UseCase.METHODOLOGY,
        ).sort(["ts", "trade_id"])
        t = df["ts"].dt.epoch("us").to_numpy()
        p = df["price"].to_numpy()
        start = int(datetime(2024, 1, 1, 0, 1, tzinfo=UTC).timestamp()) * US
        end = int(datetime(2024, 1, 8, tzinfo=UTC).timestamp()) * US
        out[sym] = {}
        for h, stale in ((300, 10), (900, 20)):
            dec = np.arange(start, end - (h + 60) * US + 1, 60 * US, dtype=np.int64)

            def last(T: np.ndarray, stale: int = stale) -> np.ndarray:
                i = np.searchsorted(t, T, "right") - 1
                ok = (i >= 0) & (T - t[np.clip(i, 0, None)] <= stale * US)
                return np.where(ok, p[np.clip(i, 0, None)], np.nan)

            o, _ = outcomes_from_prices(last(dec + US), last(dec + US + h * US), 2)
            y = np.where(o == "CALL_WIN", 1.0, np.where(o == "PUT_WIN", 0.0, np.nan))
            lags = {}
            for k in range(1, h // 60):  # solo retardos solapados
                a, b = y[:-k], y[k:]
                ok = ~np.isnan(a) & ~np.isnan(b)
                emp = float(np.corrcoef(a[ok], b[ok])[0, 1])
                theo = (2 / math.pi) * math.asin(1 - k * 60 / h)
                lags[str(k)] = {"empirical": round(emp, 4), "theoretical": round(theo, 4)}
            emp_deff_overlap_only = 1 + 2 * sum(v["empirical"] for v in lags.values())
            out[sym][f"h{h}"] = {
                "n_decisions": int(dec.size),
                "lags": lags,
                "deff_overlap_only_empirical": round(emp_deff_overlap_only, 3),
                "deff_overlap_theoretical": round(overlap_design_effect(h, 60), 3),
            }
    return out


def main() -> None:
    ws = Workspace.open(ROOT)
    payload = {
        "experiment": "EXP-0002",
        "type": "statistical power (analytic) + mechanical dependence check",
        "run_at": datetime.now(UTC).isoformat(),
        "code_version": code_version(ROOT),
        "assumptions": {
            "test": "binomial exacta unilateral sobre operaciones no empatadas",
            "H0": "p <= 1/(1+r)  (EV <= 0, empate reembolsado, sin costes)",
            "H1": "p = 1/(1+r) + delta",
            "alpha_familywise": ALPHA,
            "power": POWER,
            "multiple_testing": "Bonferroni alpha/m (Holm exige lo mismo a la menor p)",
            "independence": "n se refiere a operaciones INDEPENDIENTES; con dependencia multiplíquese por DEFF",
        },
        "analytic": analytic(),
        "empirical_overlap_sandbox": empirical_overlap(ws),
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print("ok", flush=True)


if __name__ == "__main__":
    main()

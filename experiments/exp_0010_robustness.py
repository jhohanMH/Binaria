"""EXP-0010b (Misión 006) — Robustez de la estrategia principal seleccionada (no cambia la selección).

Para la familia y la variante congeladas (config/strategies/m006_frozen.json), con su stop de
protección (stop_k; la referencia «siempre largo» va sin stop, como en EXP-0011), en el tramo de
SELECCIÓN (2024-01-08 … 2025-12-31, con el mismo acceso auditado que EXP-0010) y en DEV:
1. Costes: comisión × {1; 1,5; 2} y deslizamiento {1; 3; 5} pb por lado.
2. Vecindad de parámetros: todas las variantes de la familia (¿la elegida es un pico aislado?).
3. Referencias: siempre largo con el mismo horizonte, y placebo de entradas aleatorias con la
   misma frecuencia, lado y horizonte (1.000 repeticiones): percentil de la estrategia.
4. Calibración: acierto y media neta por lado y por cuartil de la intensidad de la señal cuando
   la familia la tiene (descriptivo).
Escribe experiments/results/EXP-0010_robustness.json.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from oracle.futures.hypotheses import families
from oracle.futures.lab import Costs, Panel, simulate, summarize
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
FROZEN = ROOT / "config" / "strategies" / "m006_frozen.json"
OUT = ROOT / "experiments" / "results" / "EXP-0010_robustness.json"
PERIODS = {"DEV": ("2022-01-01", "2024-01-01"), "SELECCION": ("2024-01-08", "2026-01-01")}


def ts(s: str) -> int:
    return int(datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp())


def window(p: Panel, tr: Any, a: str, b: str) -> dict[str, Any]:
    m = (p.t[tr.entry_i] >= ts(a)) & (p.t[tr.entry_i] < ts(b))
    lo, hi = int(np.searchsorted(p.t, ts(a))), int(np.searchsorted(p.t, ts(b)))
    return summarize(p, tr.select(m), lo, hi)


def placebo(
    p: Panel,
    side: np.ndarray,
    h: int,
    costs: Costs,
    a: str,
    b: str,
    reps: int = 1000,
    stop_k: float | None = None,
) -> dict[str, Any]:
    """Entradas aleatorias con la misma frecuencia y proporción de lados dentro del periodo."""
    lo, hi = int(np.searchsorted(p.t, ts(a))), int(np.searchsorted(p.t, ts(b)))
    real = simulate(p, side, h, costs, stop_k=stop_k)
    m = (p.t[real.entry_i] >= ts(a)) & (p.t[real.entry_i] < ts(b))
    n, longs = int(m.sum()), float((real.side[m] > 0).mean()) if m.any() else 0.5
    real_mean = float(real.net[m].mean()) if n else float("nan")
    rng = np.random.default_rng(20261206)
    means = []
    for _ in range(reps):
        s = np.zeros(p.size)
        idx = rng.choice(np.arange(lo, hi - h - 2), size=min(n * 3, hi - lo - h - 3), replace=False)
        s[idx] = np.where(rng.random(idx.size) < longs, 1.0, -1.0)
        tr = simulate(p, s, h, costs, stop_k=stop_k)
        mm = (p.t[tr.entry_i] >= ts(a)) & (p.t[tr.entry_i] < ts(b))
        net = tr.net[mm][:n]
        if net.size:
            means.append(float(net.mean()))
    arr = np.array(means)
    return {
        "strategy_mean_net_bps": real_mean * 1e4,
        "placebo_mean_net_bps_median": float(np.median(arr) * 1e4),
        "placebo_p95_bps": float(np.quantile(arr, 0.95) * 1e4),
        "strategy_percentile": float((arr < real_mean).mean()),
        "reps": int(arr.size),
    }


def main() -> None:
    import sys  # noqa: PLC0415

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import exp_0010_selection as sel  # noqa: PLC0415

    frozen = json.loads(FROZEN.read_text())
    asset, fam_name, params = frozen["asset"], frozen["family"], dict(frozen["params"])
    h = int(params.pop("h"))
    stop_k = float(frozen["stop_k"]) if frozen.get("stop_k") else None
    fam = next(f for f in families() if f.name == fam_name)
    ws = Workspace.open(ROOT)
    p = sel.panels(ws)[asset]
    side = fam.fn(p, params)
    out: dict[str, Any] = {
        "code_version": code_version(ROOT),
        "frozen": frozen,
        "costs": {},
        "neighbours": {},
        "benchmarks": {},
        "placebo": {},
    }
    for fee_mult in (1.0, 1.5, 2.0):
        for slip in (0.0001, 0.0003, 0.0005):
            c = Costs(fee=0.0005 * fee_mult, slippage=slip)
            tr = simulate(p, side, h, c, stop_k=stop_k)
            out["costs"][f"fee×{fee_mult:g}|slip{slip * 1e4:g}bp"] = {
                k: window(p, tr, *v) for k, v in PERIODS.items()
            }
    for v, hz in fam.variants():
        tr = simulate(p, fam.fn(p, v.kw()), hz, Costs(), stop_k=stop_k)
        out["neighbours"][v.key] = {
            k: window(p, tr, *pr)["mean_net_bps"] for k, pr in PERIODS.items()
        }
    long_tr = simulate(p, np.ones(p.size), h, Costs())
    out["benchmarks"]["always_long_same_h"] = {
        k: window(p, long_tr, *v) for k, v in PERIODS.items()
    }
    for k, (a, b) in PERIODS.items():
        out["placebo"][k] = placebo(p, side, h, Costs(), a, b, stop_k=stop_k)
    tr = simulate(p, side, h, Costs(), stop_k=stop_k)
    cal = {}
    for k, (a, b) in PERIODS.items():
        m = (p.t[tr.entry_i] >= ts(a)) & (p.t[tr.entry_i] < ts(b))
        for sd in (1, -1):
            mm = m & (tr.side == sd)
            if mm.any():
                cal[f"{k}|{'LARGO' if sd > 0 else 'CORTO'}"] = {
                    "trades": int(mm.sum()),
                    "hit_rate": float((tr.net[mm] > 0).mean()),
                    "mean_net_bps": float(tr.net[mm].mean() * 1e4),
                }
    out["calibration"] = cal
    out["written_at"] = datetime.now(UTC).isoformat()
    OUT.write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
    print(json.dumps({"placebo": out["placebo"], "calibration": cal}, indent=1, default=float))


if __name__ == "__main__":
    main()

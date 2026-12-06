"""M007 · Agente 2 — Paso 4c: control de las celdas de cola (modelos combinados, mitad de
EVALUACIÓN) cuyo movimiento bruto medio es ≥ 5 pb: ¿es ventaja o deriva/agrupamiento?

Para cada celda: n de segundos en compra/venta, medias por lado, versión equilibrada
((compra − venta)/2, neutral a la tendencia del periodo), episodios distintos (bloques de longitud
h con alguna señal) y días distintos, y el bruto sin el mejor día.
Salida: data/derived/m007_microstructure/tail_check.json
Ejecutar: cd /home/user/ORACLE && uv run --no-sync python research/m007_microstructure/s4c_tail_check.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DERIVED  # noqa: E402

HORIZONS = [10, 60, 300, 900, 3600]


def main() -> None:
    out: dict[str, object] = {}
    for sym in ("ETHUSDT", "SOLUSDT"):
        pr = pl.read_parquet(DERIVED / f"preds_{sym}.parquet")
        ev = json.loads((DERIVED / f"hf_eval_{sym}.json").read_text())
        sec = pr["sec"].to_numpy()
        lm = np.log((pr["bid"].to_numpy() + pr["ask"].to_numpy()) / 2)
        cells = {}
        for mdl in ("OLS", "LGBM"):
            for h in HORIZONS:
                y = np.full(sec.size, np.nan)
                y[:-h] = (lm[h:] - lm[:-h]) * 1e4
                p = pr[f"{mdl.lower()}_{h}"].to_numpy()
                for tail in ("d10", "p1", "p01"):
                    lo, hi = ev["fit_prediction_quantiles"][f"{mdl}_{h}"][tail]
                    ok = np.isfinite(p) & np.isfinite(y)
                    top, bot = ok & (p >= hi), ok & (p <= lo)
                    g = np.where(top, y, np.where(bot, -y, np.nan))
                    if np.sum(np.isfinite(g)) < 20 or np.nanmean(g) < 5:
                        continue
                    day = sec // 86400
                    days = np.unique(day[np.isfinite(g)])
                    per_day = {int(d): float(np.nanmean(g[day == d])) for d in days}
                    cnt_day = {int(d): int(np.sum(np.isfinite(g[day == d]))) for d in days}
                    best = max(cnt_day, key=lambda d: per_day[d] * cnt_day[d])
                    keep = np.isfinite(g) & (day != best)
                    cells[f"{mdl}_h{h}_{tail}"] = {
                        "gross_bps": float(np.nanmean(g)),
                        "n_long_s": int(top.sum()), "n_short_s": int(bot.sum()),
                        "mean_long_bps": float(y[top].mean()) if top.any() else None,
                        "mean_short_gain_bps": float(-y[bot].mean()) if bot.any() else None,
                        "balanced_bps": (float(y[top].mean() - y[bot].mean()) / 2
                                         if top.any() and bot.any() else None),
                        "episodes_h_blocks": int(np.unique(sec[np.isfinite(g)] // h).size),
                        "distinct_days": int(days.size),
                        "gross_without_best_day_bps": float(np.nanmean(g[keep])) if keep.any() else None,
                        "eval_unconditional_mean_bps": float(np.nanmean(y)),
                    }
        out[sym] = cells
        for k, v in cells.items():
            print(sym, k, {a: (round(b, 2) if isinstance(b, float) else b) for a, b in v.items()})
    (DERIVED / "tail_check.json").write_text(json.dumps(out, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    main()

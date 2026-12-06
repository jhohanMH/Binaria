"""A2 — Sesgo del placebo de m007_screen.placebo(): con datos SIN señal, el percentil de la
estrategia frente al placebo debería ser ~Uniforme(0,1). La permutación independiente en cada
reequilibrio dispara la rotación del placebo (más comisiones) y empuja el percentil hacia 1."""

from __future__ import annotations

import numpy as np
from common import synth, ts

import m007_screen as scr
from oracle.futures.multi import PortfolioCosts, decision_grid, simulate_portfolio
from oracle.futures.multi_families import family

N_T = (ts("2025-02-01") - ts("2023-10-01")) // 3600
fam = family("M7_XS_MOM")
kw, r = {"L": 672.0, "q": 0.2}, 24
rows = []
for seed in range(6):
    mp = synth(N_T, 30, seed=100 + seed, start="2023-10-01")
    scr.COSTS = PortfolioCosts()
    pc = scr.placebo(mp, fam, kw, r, "2023-10-01", "2025-02-01", reps=40)
    scr.COSTS = PortfolioCosts(fee=0.0, slippage=0.0, stop_slippage=0.0)
    p0 = scr.placebo(mp, fam, kw, r, "2023-10-01", "2025-02-01", reps=40)
    rows.append((pc["percentile"], p0["percentile"], pc["strategy_mean_bps_day"],
                 pc["placebo_median_bps_day"]))
# rotación real frente a placebo (una permutación)
dec = decision_grid(mp, r, start=ts("2023-10-01"))
w = fam.fn(mp, dec, kw)
rng = np.random.default_rng(0)
wp = np.zeros_like(w)
for i in range(w.shape[0]):
    ok = np.flatnonzero(np.isfinite(mp.c[dec[i]]))
    wp[i, ok] = w[i, rng.permutation(ok)]
tr = simulate_portfolio(mp, dec, w).turnover.mean()
tp = simulate_portfolio(mp, dec, wp).turnover.mean()
a = np.array(rows)
print("A2 percentil con costes   :", np.round(a[:, 0], 2), "media", round(a[:, 0].mean(), 2))
print("A2 percentil sin costes   :", np.round(a[:, 1], 2), "media", round(a[:, 1].mean(), 2))
print("A2 media estrategia pb/día:", np.round(a[:, 2], 2), " mediana placebo:", np.round(a[:, 3], 2))
print(f"A2 rotación por reequilibrio: estrategia {tr:.3f} vs placebo {tp:.3f} (×{tp / tr:.1f})")

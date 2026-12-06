"""A4 — Hueco común de datos (semana sandbox recortada en modo 'exclude'), banda y bruto real,
días de calentamiento en el entrenamiento y coste del cambio de variante entre pliegues."""

from __future__ import annotations

import numpy as np
from common import blank, synth, ts

from oracle.futures.multi import DAY, daily, decision_grid, simulate_portfolio
from oracle.futures.multi_families import family

start = "2023-09-01"
n_t = (ts("2024-04-01") - ts(start)) // 3600
mp = synth(n_t, 30, seed=5, start=start, vol=0.006)
g0 = (ts("2024-01-01") - ts(start)) // 3600
g1 = (ts("2024-01-08") - ts(start)) // 3600
week = mp.o[g1] / mp.o[g0 - 1] - 1  # movimiento real de la semana excluida (apertura a apertura)
blank(mp, slice(g0, g1))
dec = decision_grid(mp, 24, start=ts(start))
fam = family("M7_XS_MOM")
w = fam.fn(mp, dec, {"L": 336.0, "q": 0.2})
run = simulate_portfolio(mp, dec, w)
x, days = daily(run, ts(start), ts("2024-04-01"))
dd = {int(d): v for d, v in zip(days, x, strict=True)}
gd = [ts(f"2024-01-0{i}") // DAY for i in range(1, 9)]
k_in = int(np.searchsorted(dec, g0 - 1))
q_gap = w[k_in - 1]  # pesos vigentes al entrar en el hueco (decididos antes)
print("A4.1 PnL diario 2024-01-01…08 (pb):", [round(dd[d] * 1e4, 1) for d in gd])
print(f"A4.1 PnL de la semana excluida con los pesos vigentes ≈ {float(q_gap @ week) * 1e4:.1f} pb;"
      f" sd diaria fuera del hueco = {np.std([v for d, v in dd.items() if d not in gd]) * 1e4:.1f} pb")
print(f"A4.1 funding cobrado/pagado dentro del hueco: {run.funding[g0:g1].sum():.2e} (0 = semana sin funding)")
kk = [k for k, d in enumerate(dec) if g0 <= d + 1 <= g1 + 24]
print("A4.1 nº posiciones tras cada reequilibrio alrededor del hueco:", [int(run.npos[k]) for k in kk])
# familias con ventanas de 720 h: días planos tras el hueco
for name, kw in (("M7_TS_TREND", {"L": 168.0, "neutral": 0.0}), ("M7_XS_RESREV", {"H": 24.0, "q": 0.2}),
                 ("M7_XS_LOWVOL", {"H": 720.0, "q": 0.2, "rp": 0.0})):
    ww = family(name).fn(mp, dec, kw)
    flat = [(dec[k] + 1 - g1) / 24 for k in range(len(dec)) if dec[k] >= g1 and not np.any(ww[k])]
    print(f"A4.2 {name}: días sin posiciones después del hueco = {len(flat)} (hasta el día {max(flat, default=0):.0f})")
# banda: bruto real tras reequilibrar (sin hueco)
mp2 = synth(n_t, 30, seed=6, start=start, vol=0.006)
dec2 = decision_grid(mp2, 24, start=ts(start))
w2 = fam.fn(mp2, dec2, {"L": 336.0, "q": 0.2})
r2 = simulate_portfolio(mp2, dec2, w2)
g = r2.gross[r2.gross > 0]
print(f"A4.3 bruto objetivo máx {np.abs(w2).sum(1).max():.3f}; bruto real tras reequilibrio: media {g.mean():.3f},"
      f" p95 {np.quantile(g, 0.95):.3f}, máx {g.max():.3f}")
# 168 h: deriva entre reequilibrios (cantidades constantes)
dec3 = decision_grid(mp2, 168, start=ts(start))
w3 = fam.fn(mp2, dec3, {"L": 336.0, "q": 0.2})
r3 = simulate_portfolio(mp2, dec3, w3)
print(f"A4.3 R=168: bruto real tras reequilibrio máx {r3.gross.max():.3f}")
# calentamiento: días sin posiciones en el primer entrenamiento DEV (2022-01-01…2022-06-28)
mp4 = synth((ts("2022-07-01") - ts("2022-01-01")) // 3600, 30, seed=8, start="2022-01-01")
for name, kw in (("M7_TS_TREND", {"L": 1344.0, "neutral": 0.0}), ("M7_XS_REV", {"L": 24.0, "q": 0.2})):
    d4 = decision_grid(mp4, 24, start=ts("2022-01-01"))
    x4, _ = daily(simulate_portfolio(mp4, d4, family(name).fn(mp4, d4, kw)), ts("2022-01-01"), ts("2022-06-29"))
    print(f"A4.4 {name}{kw}: {int((x4 == 0).sum())} de {x4.size} días de entrenamiento con PnL 0 (calentamiento)")
# coste de cambiar de variante en un borde de pliegue (no se cobra en el OOF concatenado)
wa = fam.fn(mp2, dec2, {"L": 72.0, "q": 0.2})
wb = fam.fn(mp2, dec2, {"L": 672.0, "q": 1 / 3})
k = len(dec2) - 5
print(f"A4.5 rotación al cambiar de variante en un pliegue: {np.abs(wa[k] - wb[k]).sum():.2f}× capital"
      f" → coste {np.abs(wa[k] - wb[k]).sum() * 0.0006 * 1e4:.1f} pb no cobrados por cambio")

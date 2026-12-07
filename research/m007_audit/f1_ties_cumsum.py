"""F1 (auditoría final) — ¿Detecta el backtest los empates de funding? funding_sum usa roll_sum
(diferencia de sumas acumuladas): dos activos con el MISMO funding en la ventana pero distinta
historia dan sumas que difieren en el último bit, y _slots (v == b) no ve el empate.
El paper (m007_paper.py) suma la ventana directamente y sí lo ve."""

from __future__ import annotations

import numpy as np
from common import synth

from oracle.futures.multi import decision_grid
from oracle.futures.multi_families import funding_sum, xs_weights

mp = synth(24 * 400, 12, seed=4, fund_mu=1e-4, fund_sd=2e-4)  # historias distintas
settle = (mp.t % (8 * 3600)) == 0
last = 24 * 30
mp.fund_at[-last:][settle[-last:]] = 1e-4  # últimos 30 días: TODOS a 0,0100 % exacto
mp.fund_rate[-last:] = 1e-4
dec = decision_grid(mp, 72)[-5:]
fs = funding_sum(mp, 72)[dec]
exact = np.array([[mp.fund_at[d - 71 : d + 1, j].sum() for j in range(mp.N)] for d in dec])
print("F1 valores distintos por decisión (backtest):", [len(set(r)) for r in fs],
      "| suma exacta:", [len(set(np.round(r, 15))) for r in exact])
print("F1 diferencia máx. entre activos 'empatados':", float(np.ptp(fs, axis=1).max()))
wb = xs_weights(fs, 1 / 3, -1)
wp = xs_weights(exact, 1 / 3, -1)
print("F1 pesos backtest (última decisión):", np.round(wb[-1], 3))
print("F1 pesos paper    (última decisión):", np.round(wp[-1], 3))

# Historias acumuladas en binadas distintas (p. ej. funding acumulado 0,3 frente a 0,7 desde 2022)
from oracle.futures.lab import roll_sum  # noqa: E402

pat = np.zeros(72)
pat[::8] = 1e-4
out = []
for base in (0.03, 0.1, 0.3, 0.7, 1.5, -0.2):
    h = np.zeros(26000)
    h[0] = base
    out.append(roll_sum(np.r_[h, pat], 72)[-1])
print("F1 suma de la MISMA ventana (9 × 0,0100 %) según el funding acumulado previo:")
for base, v in zip((0.03, 0.1, 0.3, 0.7, 1.5, -0.2), out, strict=True):
    print(f"    acumulado {base:+.2f} → {v!r}")
print("F1 valores distintos:", len(set(out)), "(un empate real se trata como 6 valores distintos)")

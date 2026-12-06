"""A1 — Causalidad de las 10 familias: perturbar TODO lo posterior a la vela de corte (precios,
volúmenes, funding liquidado en la apertura siguiente, prima, NaN de retirada) no debe cambiar
ningún peso decidido en velas ≤ corte. También comprueba funding_sum en el borde d+1."""

from __future__ import annotations

import copy

import numpy as np
from common import synth

from oracle.futures.multi import decision_grid
from oracle.futures.multi_families import FAMILIES, funding_sum

mp = synth(3600, 12, seed=1)
dec = decision_grid(mp, 24)
cut = int(dec[len(dec) * 3 // 4])
mp2 = copy.deepcopy(mp)
rng = np.random.default_rng(9)
for a in (mp2.o, mp2.h, mp2.l, mp2.c, mp2.v, mp2.qv, mp2.tb, mp2.fund_rate, mp2.premium):
    a[cut + 1 :] *= rng.uniform(0.5, 2.0, a[cut + 1 :].shape)
mp2.fund_at[cut + 1 :] = rng.normal(0, 0.01, mp2.fund_at[cut + 1 :].shape)
for a in (mp2.o, mp2.h, mp2.l, mp2.c):  # retirada de un activo justo después del corte
    a[cut + 1 :, 3] = np.nan
bad = []
n = 0
for fam in FAMILIES:
    seen = set()
    for _key, kw, _r in fam.variants():
        tag = tuple(sorted(kw.items()))
        if tag in seen:
            continue
        seen.add(tag)
        w1, w2 = fam.fn(mp, dec, kw), fam.fn(mp2, dec, kw)
        past = dec <= cut
        n += 1
        if not np.allclose(w1[past], w2[past], equal_nan=True):
            bad.append((fam.name, kw))
print(f"A1 combinaciones de parámetros comprobadas: {n}; con fuga de futuro: {bad or 'ninguna'}")
# borde exacto: liquidación en la apertura de d+1 no entra en funding_sum(d)
d = int(dec[10])
mp3 = copy.deepcopy(mp)
mp3.fund_at[d + 1] += 0.05
same = np.allclose(funding_sum(mp, 24)[d], funding_sum(mp3, 24)[d])
mp3.fund_at[d] += 0.05
moved = not np.allclose(funding_sum(mp, 24)[d], funding_sum(mp3, 24)[d])
print(f"A1 funding_sum(d) ignora la liquidación de la apertura d+1: {same}; usa la de d: {moved}")

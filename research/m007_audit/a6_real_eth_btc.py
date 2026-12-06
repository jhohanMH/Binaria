"""A6 — Hechos de datos reales SOLO DEV (2022-01-01…2023-12-31) y SOLO ETH/BTC, sin escribir la
caché de m007_common: empates exactos de funding, horas ausentes, marcas de tiempo del funding."""

from __future__ import annotations

import numpy as np
from common import ts

import m007_common as cm
from oracle.futures.lab import build_panel
from oracle.futures.multi import decision_grid, from_panels
from oracle.futures.multi_families import funding_sum
from oracle.workspace import Workspace

ws = Workspace.open(cm.ROOT)
lo, hi = ts(cm.DEV_START), ts(cm.DEV_END)
panels, raw = {}, {}
for s in ("BTCUSDT", "ETHUSDT"):
    ids = cm.dataset_ids(s)
    kl = cm._load(ws, ids["klines"], "ts_open", lo, hi)
    fu = cm._load(ws, ids["funding"], "ts", lo, hi)
    pr = cm._load(ws, ids["premium"], "ts_open", lo, hi)
    raw[s] = fu
    panels[s] = build_panel(f"{s}_PERP", kl, fu, premium=pr)
mp = from_panels(panels, start=lo, end=hi)
for j, s in enumerate(mp.symbols):
    fu = raw[s]
    sec = fu.get_column("ts").dt.epoch("ms").to_numpy() % 3_600_000
    r = fu.get_column("funding_rate").to_numpy()
    print(f"A6 {s}: horas sin vela {int(np.isnan(mp.c[:, j]).sum())}/{mp.T}; liquidaciones {r.size}"
          f" (esperadas {730 * 3}); desfase máx. sobre la hora {sec.max() / 1000:.1f} s;"
          f" tasa exactamente 0,0100 % en {np.mean(np.isclose(r, 1e-4, rtol=0, atol=1e-12)):.1%}")
for h in (24, 72, 168):
    fs = funding_sum(mp, h)[decision_grid(mp, 24, start=lo)]
    ok = np.isfinite(fs).all(axis=1)
    print(f"A6 funding_sum({h} h) idéntico BTC=ETH en {np.mean(fs[ok, 0] == fs[ok, 1]):.1%} de las decisiones diarias")

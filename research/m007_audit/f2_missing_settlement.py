"""F2 (auditoría final) — Una sola liquidación ausente dentro de la ventana de 72 h: ¿se abstiene
el activo (como dice M007_REPORT §6) o se suma la ventana incompleta? Ruta real build_panel →
from_panels → funding_sum; y la misma regla que aplica m007_paper.py."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
import polars as pl
from common import ts

from oracle.futures.lab import HOUR, build_panel
from oracle.futures.multi import from_panels
from oracle.futures.multi_families import funding_sum

lo, hi = ts("2022-01-01"), ts("2022-03-01")
tt = np.arange(lo, hi, HOUR)
dt = [datetime.fromtimestamp(int(t), UTC) for t in tt]
bars = pl.DataFrame({"ts_open": dt, "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0,
                     "volume_base": 1.0, "taker_buy_base": 0.5, "n_trades": 1.0})
st = tt[tt % (8 * HOUR) == 0]
gone = ts("2022-02-10")  # se pierde UNA liquidación (00:00 del 10-feb)
for drop in (False, True):
    keep = st != gone if drop else np.ones(st.size, bool)
    fu = pl.DataFrame({"ts": [datetime.fromtimestamp(int(s), UTC) for s in st[keep]],
                       "funding_rate": np.full(int(keep.sum()), 1e-4)})
    mp = from_panels({"A": build_panel("A", bars, fu)}, start=lo, end=hi)
    d = (ts("2022-02-11") - lo) // HOUR - 1  # decisión con cierre 2022-02-11 00:00
    fs = funding_sum(mp, 72)[d, 0]
    # regla del paper: suma de la ventana si la última liquidación tiene ≤ 9 h al cierre T
    T = ts("2022-02-11")
    win = [s for s in st[keep] if T - 72 * HOUR <= s <= T - HOUR]
    paper = sum(1e-4 for _ in win) if (T - max(s for s in st[keep] if s <= T - HOUR)) / HOUR <= 9 else None
    print(f"F2 liquidación ausente={drop}: backtest funding_sum(72 h) = {fs!r}; paper = {paper!r}"
          f" (ventana completa = 9 × 0,0001)")

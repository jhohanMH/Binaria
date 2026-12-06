"""A5 — Funding ausente tratado como 0 (no NaN) en build_panel/from_panels → funding_sum y motor;
empates exactos de funding resueltos por orden alfabético en xs_weights (carry)."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
import polars as pl
from common import ts

from oracle.futures.lab import HOUR, build_panel
from oracle.futures.multi import decision_grid, from_panels, simulate_portfolio
from oracle.futures.multi_families import family, funding_sum

lo, hi = ts("2022-01-01"), ts("2022-05-01")
rng = np.random.default_rng(3)
tt = np.arange(lo, hi, HOUR)
dt = [datetime.fromtimestamp(int(t), UTC) for t in tt]
miss = (tt >= ts("2022-03-01")) & (tt < ts("2022-04-01"))  # marzo sin archivo de funding en S00
panels = {}
for j in range(10):
    c = 100 * np.exp(np.cumsum(0.004 * rng.standard_normal(tt.size)))
    o = np.r_[c[0], c[:-1]]
    bars = pl.DataFrame({"ts_open": dt, "open": o, "high": np.maximum(o, c) * 1.001,
                         "low": np.minimum(o, c) * 0.999, "close": c, "volume_base": 100.0,
                         "taker_buy_base": 50.0, "n_trades": 10.0})
    st = tt[tt % (8 * HOUR) == 0]
    keep = ~((st >= ts("2022-03-01")) & (st < ts("2022-04-01"))) if j == 0 else np.ones(st.size, bool)
    # funding real típico: todos los activos a 0,01 % salvo S08 y S09 (más alto)
    rate = np.where(j >= 8, 3e-4, 1e-4)
    fund = pl.DataFrame({"ts": [datetime.fromtimestamp(int(s), UTC) for s in st[keep]],
                         "funding_rate": np.full(int(keep.sum()), rate)})
    panels[f"S{j:02d}USDT"] = build_panel(f"S{j:02d}USDT_PERP", bars, fund)
mp = from_panels(panels, start=lo, end=hi)
fs = funding_sum(mp, 24)
i_mar, i_feb = (ts("2022-03-15") - lo) // HOUR, (ts("2022-02-15") - lo) // HOUR
print(f"A5.1 funding_sum(24 h) de S00 en marzo (sin datos) = {fs[i_mar, 0]} (esperado NaN);"
      f" en febrero = {fs[i_feb, 0]:.4f}; fund_rate de S00 en marzo = {mp.fund_rate[i_mar, 0]}")
dec = decision_grid(mp, 24, start=lo)
w = family("M7_XS_CARRY").fn(mp, dec, {"H": 24.0, "q": 0.2})
mar = (mp.t[dec] >= ts("2022-03-02")) & (mp.t[dec] < ts("2022-04-01"))
feb = (mp.t[dec] >= ts("2022-02-02")) & (mp.t[dec] < ts("2022-03-01"))
print(f"A5.1 peso medio de S00 en carry: febrero {w[feb, 0].mean():+.3f}, marzo (hueco) {w[mar, 0].mean():+.3f}")
run = simulate_portfolio(mp, dec, w)
f_mar = run.funding[(mp.t >= ts("2022-03-02")) & (mp.t < ts("2022-04-01"))].sum()
print(f"A5.1 funding neto de la cartera en marzo = {f_mar * 1e4:+.1f} pb (S00 largo sin pagar funding)")
# empates: largos elegidos por orden de símbolo
longs = {tuple(np.flatnonzero(r > 0)) for r in w[feb]}
shorts = {tuple(np.flatnonzero(r < 0)) for r in w[feb]}
print(f"A5.2 febrero (8 activos empatados a 0,03 %/24 h): conjuntos largos distintos = {longs},"
      f" cortos = {shorts} → largos = últimos símbolos en orden alfabético, siempre los mismos")

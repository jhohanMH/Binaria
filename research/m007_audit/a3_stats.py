"""A3 — Estadística: p = 0 tratado como 1; Holm, PBO (CSCV) y DSR frente a implementaciones
independientes; calibración del bootstrap de bloques y del criterio DEV bajo la hipótesis nula."""

from __future__ import annotations

from itertools import combinations
from math import log

import numpy as np
from common import ts
from scipy.stats import norm

from oracle.futures.lab import block_bootstrap_p
from oracle.futures.multi import (
    DAY, _phi_inv, deflated_sharpe, holm, pbo_cscv, quarterly_folds, summary, walk_forward,
)

rng = np.random.default_rng(7)
# 1) p exactamente 0 → la expresión del script lo convierte en 1,0
x = rng.normal(0.004, 0.01, 550)
p = summary(x)["p_mean_le_0"]
print(f"A3.1 t={x.mean() / x.std(ddof=1) * np.sqrt(x.size):.1f} p={p} → (p or 1.0)={p or 1.0}"
      f" → pasa DEV: {(p or 1.0) < 0.10}; Holm sel/confirm: {holm({'F': p or 1.0})}")
# 2) Holm
for _ in range(200):
    pv = dict(zip("abcdef", rng.uniform(0, 0.2, 6), strict=True))
    srt = sorted(pv.items(), key=lambda kv: kv[1])
    ref, run = {}, 0.0
    for i, (k, v) in enumerate(srt):
        run = max(run, min(1.0, (len(srt) - i) * v))
        ref[k] = run
    assert all(abs(holm(pv)[k] - ref[k]) < 1e-12 for k in pv)
print("A3.2 Holm = implementación independiente (200 casos): OK")
# 3) PBO: CSCV de Bailey et al. reimplementado (S=8) con datos con y sin señal
def pbo_ref(m: np.ndarray, s: int) -> float:
    b = np.linspace(0, m.shape[0], s + 1).astype(int)
    blocks = [m[b[i]:b[i + 1]] for i in range(s)]
    lam = []
    for ins in combinations(range(s), s // 2):
        a = np.vstack([blocks[i] for i in ins])
        o = np.vstack([blocks[i] for i in range(s) if i not in ins])
        sr_i = a.mean(0) / a.std(0)
        sr_o = o.mean(0) / o.std(0)
        n = int(np.argmax(sr_i))
        w = (np.sum(sr_o < sr_o[n]) + 1) / (m.shape[1] + 1)
        lam.append(log(w / (1 - w)))
    return float(np.mean(np.asarray(lam) <= 0))
for k, m in enumerate((rng.normal(0, 0.01, (400, 12)), rng.normal(0, 0.01, (400, 12)) + np.r_[0.003, [0] * 11])):
    print(f"A3.3 PBO motor={pbo_cscv(m, 8)['pbo']:.4f} referencia={pbo_ref(m, 8):.4f} ({'señal' if k else 'ruido'})")
# 4) DSR: inversa normal y fórmula
assert max(abs(_phi_inv(q) - norm.ppf(q)) for q in (1e-6, 0.01, 0.3, 0.5, 0.9, 0.999999)) < 1e-8
y = rng.standard_t(5, 600) * 0.01 + 0.001
n_tr, v = 102, 0.002
sr = y.mean() / y.std(ddof=1)
z = (y - y.mean()) / y.std(ddof=1)
g3, g4 = (z**3).mean(), (z**4).mean()
e = 0.5772156649015329
sr0 = np.sqrt(v) * ((1 - e) * norm.ppf(1 - 1 / n_tr) + e * norm.ppf(1 - 1 / (n_tr * np.e)))
ref = norm.cdf((sr - sr0) * np.sqrt(y.size - 1) / np.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr**2))
print(f"A3.4 DSR motor={deflated_sharpe(y, n_tr, v)['dsr']:.6f} referencia={ref:.6f}")
# 5) calibración del bootstrap de bloques (H0: media 0)
for phi in (0.0, 0.3):
    rej10 = rej05 = 0
    for _ in range(400):
        e_ = rng.normal(0, 0.01, 560)
        s_ = np.empty_like(e_)
        s_[0] = e_[0]
        for i in range(1, e_.size):
            s_[i] = phi * s_[i - 1] + e_[i]
        pp = block_bootstrap_p(s_)[2]
        rej10 += pp < 0.10
        rej05 += pp < 0.05
    print(f"A3.5 H0, AR(1) φ={phi}: P(p<0,10)={rej10 / 400:.3f}  P(p<0,05)={rej05 / 400:.3f}")
# 6) criterio DEV completo (walk-forward de 12 variantes de ruido, 6 pliegues) bajo H0
folds = quarterly_folds("2022-07-01", "2024-01-01")
d0 = ts("2022-01-01") // DAY
days = d0 + np.arange(730)
passes = 0
R = 300
for _ in range(R):
    base = rng.normal(0, 0.008, 730)
    ser = {f"v{j}": (0.6 * base + 0.8 * rng.normal(0, 0.008, 730), days) for j in range(12)}
    wf = walk_forward(ser, folds, ts("2022-01-01"))
    s = summary(wf["oof"])
    passes += (s["mean_bps_day"] > 0) and (s["p_mean_le_0"] < 0.10) and wf["positive_folds"] >= 4
print(f"A3.6 H0: tasa de falsos 'pasa DEV' = {passes / R:.3f} (nominal ≤ 0,10)")

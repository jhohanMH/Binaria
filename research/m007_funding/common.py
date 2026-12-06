"""M007 — Especialista 3 (funding y posicionamiento): utilidades comunes.

Solo DEV [2022-01-01, 2024-01-01). Nunca se cargan datos posteriores ni ventanas protegidas.
Convenciones (las del motor ``oracle.futures.multi``):
- decisión al cierre de la vela ``d`` (cierre a las 00:00 UTC para las regresiones diarias);
- entrada en ``o[d+1]`` (vela ``e = d+1``) y salida en la apertura de ``e + h``;
- valoración con las marcas del motor (``_marks``: relleno hacia delante y cierre al último precio
  antes de un hueco o una retirada), así que no hay sesgo de supervivencia (LUNA entra con su caída);
- funding que paga un largo entre ``e`` y ``e + h``: liquidaciones en las aperturas ``e+1 … e+h``,
  valoradas a la marca de cada liquidación (igual que el motor). Funding ausente = NaN, nunca 0.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments"))
import m007_common as cm  # noqa: E402

from oracle.futures.multi import HOUR, MultiPanel, _marks, decision_grid  # noqa: E402
from oracle.futures.multi_families import (  # noqa: E402
    age_ok,
    funding_sum,
    premium_mean,
    ret,
    vol,
)

YEAR_H = 8760.0
HORIZONS = (24, 72, 168)


def load() -> MultiPanel:
    mp = cm.load_panel(end=cm.DEV_END)  # SOLO DEV
    assert int(mp.t[-1]) < cm.ts(cm.DEV_END), "el panel no puede pasar de DEV"
    return mp


def daily_dec(mp: MultiPanel) -> np.ndarray:
    """Decisiones diarias: velas cuyo cierre es 00:00 UTC, dentro de DEV."""
    return decision_grid(mp, 24, start=cm.ts(cm.DEV_START), end=cm.ts(cm.DEV_END))


def forward(mp: MultiPanel, dec: np.ndarray, h: int) -> dict[str, np.ndarray]:
    """Rendimiento de precio simple y funding pagado por un largo de ``o[d+1]`` a ``o[d+1+h]``.

    Devuelve (K × N): ``price``, ``fund`` (funding pagado por el largo, fracción del nocional de
    entrada) y ``total`` = price − fund (lo que gana un largo). NaN si no hay precio de entrada,
    si la salida cae fuera del panel o si falta el funding de la ventana.
    """
    marks, last = _marks(mp)
    k, n = dec.size, mp.N
    price = np.full((k, n), np.nan)
    fund = np.full((k, n), np.nan)
    fval = np.nan_to_num(marks) * mp.fund_at
    cs = np.vstack([np.zeros((1, n)), np.cumsum(fval, axis=0)])  # cs[i] = Σ_{<i}
    known = np.isfinite(mp.fund_rate) | ~np.isfinite(mp.c)  # tras retirada no hay funding
    ckn = np.vstack([np.zeros((1, n)), np.cumsum(~known, axis=0)])
    for i, d in enumerate(dec):
        e = int(d) + 1
        x = e + h
        if x > mp.T - 1:
            continue
        ok = np.isfinite(mp.o[e]) & (last >= e)
        pe = mp.o[e]
        with np.errstate(invalid="ignore", divide="ignore"):
            price[i] = np.where(ok, marks[x] / pe - 1.0, np.nan)
            f = (cs[x + 1] - cs[e + 1]) / pe
        miss = (ckn[x + 1] - ckn[e + 1]) > 0
        fund[i] = np.where(ok & ~miss, f, np.nan)
    return {"price": price, "fund": fund, "total": price - fund}


def characteristics(mp: MultiPanel, dec: np.ndarray) -> dict[str, np.ndarray]:
    """Variables conocidas al cierre de ``d`` (K × N). Funding anualizado (fracción por año)."""
    out: dict[str, np.ndarray] = {}
    fs = {h: funding_sum(mp, h) for h in (24, 72, 168)}
    for h, x in fs.items():
        out[f"F{h}"] = x[dec] * YEAR_H / h
    prev = np.maximum(dec - 72, 0)
    out["dF72"] = (fs[72][dec] - fs[72][prev]) * YEAR_H / 72
    for L in (24, 168, 672):
        out[f"ret{L}"] = ret(mp, L)[dec]
    out["vol720"] = vol(mp, 720)[dec]
    out["prem24"] = premium_mean(mp, 24)[dec]
    elig = age_ok(mp)[dec] & np.isfinite(mp.c[dec]) & np.isfinite(mp.o[dec + 1])
    out["_elig"] = elig.astype(float)
    return out


def zs(x: np.ndarray, m: np.ndarray, clip: float = 3.0) -> np.ndarray:
    """z transversal (por fila) sobre los activos de ``m``, recortado a ±clip."""
    out = np.full(x.shape, np.nan)
    for i in range(x.shape[0]):
        v = x[i, m[i]]
        if v.size < 3:
            continue
        sd = v.std(ddof=1)
        if not np.isfinite(sd) or sd <= 0:
            continue
        out[i, m[i]] = np.clip((v - v.mean()) / sd, -clip, clip)
    return out


def winsor_rows(y: np.ndarray, m: np.ndarray, p: float = 0.05) -> np.ndarray:
    out = y.copy()
    for i in range(y.shape[0]):
        v = y[i, m[i]]
        if v.size < 5:
            continue
        lo, hi = np.quantile(v, [p, 1 - p])
        out[i, m[i]] = np.clip(v, lo, hi)
    return out


def nw_t(x: np.ndarray, lags: int) -> float:
    """t de Newey-West (Bartlett) de la media de una serie."""
    x = np.asarray(x, dtype=float)
    n = x.size
    if n < 10:
        return float("nan")
    u = x - x.mean()
    s = float(u @ u) / n
    for lag in range(1, min(lags, n - 1) + 1):
        s += 2 * (1 - lag / (lags + 1)) * float(u[lag:] @ u[:-lag]) / n
    return float(x.mean() / np.sqrt(s / n)) if s > 0 else float("nan")


def bb_se(x: np.ndarray, block: int, reps: int = 2000, seed: int = 20261206) -> float:
    """Error estándar de la media por bootstrap circular de bloques."""
    x = np.asarray(x, dtype=float)
    n = x.size
    if n < 2 * block:
        return float("nan")
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block))
    st = rng.integers(0, n, size=(reps, nb))
    idx = ((st[:, :, None] + np.arange(block)[None, None, :]) % n).reshape(reps, -1)[:, :n]
    return float(x[idx].mean(axis=1).std(ddof=1))


def lags_for(h: int) -> int:
    return max(7, 2 * h // 24)


def fama_macbeth(
    y: np.ndarray, xs: dict[str, np.ndarray], m: np.ndarray, h: int, min_n: int = 10
) -> dict[str, Any]:
    """Regresiones transversales diarias de ``y`` sobre las ``xs`` ya tipificadas (z por fila).
    Devuelve la media de cada coeficiente (pb por 1 DE), t de Newey-West y t por bootstrap de
    bloques, R² medio y N medio."""
    names = list(xs)
    coefs, r2s, ns, days = [], [], [], []
    for i in range(y.shape[0]):
        ok = m[i] & np.isfinite(y[i])
        for nm in names:
            ok &= np.isfinite(xs[nm][i])
        nobs = int(ok.sum())
        if nobs < max(min_n, len(names) + 3):
            continue
        X = np.column_stack([np.ones(nobs)] + [xs[nm][i, ok] for nm in names])
        yy = y[i, ok]
        b, *_ = np.linalg.lstsq(X, yy, rcond=None)
        res = yy - X @ b
        sst = float(((yy - yy.mean()) ** 2).sum())
        r2 = 1 - float(res @ res) / sst if sst > 0 else np.nan
        coefs.append(b[1:])
        r2s.append(r2)
        ns.append(nobs)
        days.append(i)
    if not coefs:
        return {"days": 0}
    c = np.asarray(coefs)
    lg = lags_for(h)
    blk = lg
    out: dict[str, Any] = {
        "days": int(c.shape[0]),
        "avg_n": float(np.mean(ns)),
        "avg_r2": float(np.nanmean(r2s)),
        "coef_bps": {},
        "t_nw": {},
        "t_bb": {},
    }
    for j, nm in enumerate(names):
        s = c[:, j]
        se = bb_se(s, blk)
        out["coef_bps"][nm] = float(s.mean() * 1e4)
        out["t_nw"][nm] = nw_t(s, lg)
        out["t_bb"][nm] = float(s.mean() / se) if se and np.isfinite(se) and se > 0 else None
    out["_series"] = c
    out["_days"] = np.asarray(days)
    return out


def strip(d: Any) -> Any:
    """Quita las claves privadas (series) y redondea para el JSON."""
    if isinstance(d, dict):
        return {k: strip(v) for k, v in d.items() if not str(k).startswith("_")}
    if isinstance(d, list | tuple):
        return [strip(v) for v in d]
    if isinstance(d, float | np.floating):
        v = float(d)
        return round(v, 6) if np.isfinite(v) else None
    if isinstance(d, np.integer):
        return int(d)
    if isinstance(d, np.ndarray):
        return strip(d.tolist())
    return d


def year_of(mp: MultiPanel, idx: np.ndarray) -> np.ndarray:
    """Año UTC de la vela ``idx`` (para separar 2022 y 2023)."""
    sec = (mp.t[idx] + HOUR).astype("datetime64[s]")
    return np.asarray(sec.astype("datetime64[Y]").astype(int) + 1970, dtype=int)

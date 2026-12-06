"""Familias añadidas por la adenda del prerregistro M007 (propuestas de los especialistas e
integradas por el director). Se llenan ANTES del cribado oficial y no se cambian después.

- M7_TS_BREAKOUT_ENS, M7_XS_MOM_VOLMAN y M7_MKT_CARRY_GATE: especialista de literatura
  (docs/research/M007_LITERATURE.md, M007_HYPOTHESES_AGENT1.json).
Todas usan solo datos hasta el cierre de la vela de decisión.
"""

from __future__ import annotations

import numpy as np

from oracle.futures.lab import HOUR
from oracle.futures.multi import MultiPanel, decision_grid
from oracle.futures.multi_families import (
    MFamily,
    _elig,
    age_ok,
    funding_sum,
    ret,
    vol,
    xs_weights,
)

DAY_H = 24


def daily_closes(mp: MultiPanel) -> tuple[np.ndarray, np.ndarray]:
    """Cierres diarios a las 00:00 UTC (cierre de la vela 23:00) y su índice horario."""
    idx = np.flatnonzero(((mp.t + HOUR) % (DAY_H * HOUR)) == 0)
    return mp.c[idx], idx


def _day_of(mp: MultiPanel, dec: np.ndarray, idx: np.ndarray) -> np.ndarray:
    """Para cada decisión, el último cierre diario ≤ su cierre."""
    return np.searchsorted(idx, dec, side="right") - 1


# ----------------------------------------------------------------------------------- A1
SETS = {1: (5, 10, 20, 40), 2: (20, 40, 80, 160), 3: (5, 10, 20, 40, 80, 160)}


def breakout_state(p: np.ndarray, n: int) -> np.ndarray:
    """Estado 0/1 de ruptura Donchian de ``n`` días con stop en el punto medio que solo sube.

    Entra cuando el cierre supera el máximo de los ``n`` cierres anteriores; sale cuando cae por
    debajo del stop de ayer. NaN mientras no hay historia suficiente.
    """
    t_d = p.size
    s = np.full(t_d, np.nan)
    state, stop = 0.0, np.nan
    for tau in range(n, t_d):
        win_prev = p[tau - n : tau]
        win_now = p[tau - n + 1 : tau + 1]
        if not (np.isfinite(p[tau]) and np.isfinite(win_prev).all()):
            s[tau] = np.nan
            state, stop = 0.0, np.nan
            continue
        hi = float(win_prev.max())
        mid = float((win_now.max() + win_now.min()) / 2)
        if state == 0.0:
            if p[tau] > hi:
                state, stop = 1.0, mid
        elif p[tau] < stop:
            state, stop = 0.0, np.nan
        else:
            stop = max(stop, mid)
        s[tau] = state
    return s


def ts_breakout_ens(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    pd_, idx = daily_closes(mp)
    ns = SETS[int(k["set"])]
    ens = np.full(pd_.shape, np.nan)
    for j in range(mp.N):
        st = np.vstack([breakout_state(pd_[:, j], n) for n in ns])
        cnt = np.isfinite(st).sum(axis=0)
        with np.errstate(invalid="ignore"):
            ens[:, j] = np.where(cnt > 0, np.nansum(st, axis=0) / np.maximum(cnt, 1), np.nan)
    di = _day_of(mp, dec, idx)
    e = np.where(di[:, None] >= 0, ens[np.maximum(di, 0)], np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        iv = 1.0 / vol(mp, 720)[dec]
    ok = age_ok(mp)[dec] & np.isfinite(mp.c[dec]) & np.isfinite(e) & np.isfinite(iv)
    ivm = np.where(ok, iv, 0.0)
    tot = ivm.sum(axis=1, keepdims=True)
    w = np.where(tot > 0, np.where(ok, e, 0.0) * ivm / np.where(tot > 0, tot, 1.0), 0.0)
    return np.asarray(w)


# ----------------------------------------------------------------------------------- A2
def xs_mom_volman(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    """Momentum transversal (q = 1/3) escalado por su volatilidad reciente o filtrado por
    dispersión; todo calculado con decisiones y rendimientos pasados."""
    L = int(k["L"])  # noqa: N806
    full = decision_grid(mp, 168)  # rejilla semanal completa para la serie «sombra»
    r_l = ret(mp, L)
    wb_full = xs_weights(_elig(mp, full, r_l, L), 1 / 3, 1)
    pd_, idx = daily_closes(mp)
    with np.errstate(invalid="ignore", divide="ignore"):
        rd = np.vstack([np.full(mp.N, np.nan), pd_[1:] / pd_[:-1] - 1])
    owner = _day_of(mp, full, idx)  # día de cada decisión semanal
    wday = np.zeros(pd_.shape)
    cur = np.zeros(mp.N)
    ptr = 0
    for tau in range(pd_.shape[0]):
        while ptr < full.size and owner[ptr] < tau:  # pesos decididos ANTES del día tau
            cur = wb_full[ptr]
            ptr += 1
        wday[tau] = cur
    rb = np.nansum(wday * np.nan_to_num(rd), axis=1)
    overlay = int(k["overlay"])
    di = _day_of(mp, dec, idx)
    base = xs_weights(_elig(mp, dec, r_l, L), 1 / 3, 1)
    lam = np.ones(dec.size)
    if overlay in (1, 2):
        w_d = 30 if overlay == 1 else 90
        sig = np.full(rb.size, np.nan)
        for tau in range(w_d, rb.size):
            sig[tau] = rb[tau - w_d + 1 : tau + 1].std(ddof=1) * np.sqrt(365)
        for i, tau in enumerate(di):
            if tau < 0 or not np.isfinite(sig[tau]):
                continue
            hist = sig[:tau]
            hist = hist[np.isfinite(hist)]
            if hist.size >= 90 and sig[tau] > 0:
                lam[i] = min(1.0, float(np.median(hist)) / float(sig[tau]))
    else:
        r7 = ret(mp, 168)
        ok_age = age_ok(mp)

        def disp_at(d: int) -> float:
            x = r7[d][ok_age[d] & np.isfinite(r7[d])]
            return float(np.std(x)) if x.size > 5 else float("nan")

        all_disp = np.array([disp_at(int(d)) for d in full])
        for i, d in enumerate(dec):
            prev = all_disp[full < d]
            prev = prev[np.isfinite(prev)]
            cur_d = disp_at(int(d))
            if prev.size >= 13 and np.isfinite(cur_d):  # ≥ 90 días de historia semanal
                lam[i] = 1.0 if cur_d <= float(np.median(prev)) else 0.0
    return np.asarray(base * lam[:, None])


# ----------------------------------------------------------------------------------- A3
def mkt_carry_gate(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    """Cesta larga de pesos iguales, apagada (o a la mitad) cuando el carry mediano del mercado
    es alto: fijo (25 % anual) o el cuantil 0,8 expansivo de su propia historia."""
    h = int(k["H"])
    carry = funding_sum(mp, h) * (8760.0 / h)
    elig = age_ok(mp) & np.isfinite(mp.c) & np.isfinite(carry)
    med = np.array([np.median(carry[d][elig[d]]) if elig[d].sum() >= 6 else np.nan for d in dec])
    lam = np.ones(dec.size)
    for i in range(dec.size):
        if not np.isfinite(med[i]):
            continue
        if int(k["gate"]) == 1:
            theta = 0.25
        else:
            prev = med[:i][np.isfinite(med[:i])]
            if prev.size < 90:
                continue
            theta = float(np.quantile(prev, 0.8))
        if med[i] >= theta:
            lam[i] = float(k["low"])
    ok = elig[dec]
    cnt = ok.sum(axis=1, keepdims=True)
    w = np.where(ok, 1.0 / np.maximum(cnt, 1), 0.0) * lam[:, None]
    return np.asarray(np.where(cnt >= 6, w, 0.0))


EXTRA: list[MFamily] = [
    MFamily(
        "M7_TS_BREAKOUT_ENS",
        "Conjunto de rupturas Donchian (solo largo/plano, 1/vol): tendencia que espera en efectivo",
        ts_breakout_ens,
        {"set": (1, 2, 3)},
        (24, 72),
    ),
    MFamily(
        "M7_XS_MOM_VOLMAN",
        "Momentum transversal gestionado por su volatilidad o por la dispersión del mercado",
        xs_mom_volman,
        {"L": (168, 336), "overlay": (1, 2, 3)},
        (168,),
    ),
    MFamily(
        "M7_MKT_CARRY_GATE",
        "Cesta larga apagada cuando el carry mediano del mercado es alto (saturación de largos)",
        mkt_carry_gate,
        {"H": (72, 168), "gate": (1, 2), "low": (0.0, 0.5)},
        (24,),
    ),
]

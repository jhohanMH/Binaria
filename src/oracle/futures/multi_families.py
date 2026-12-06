"""Familias de cartera multiactivo (Misión 007). Cada familia devuelve pesos objetivo (K × N)
para las decisiones ``dec`` usando SOLO datos hasta el cierre de cada vela de decisión.

Construcción común: exposición bruta 1× (la suma de |pesos| ≤ 1); las carteras long/short ponen
la mitad en largos y la mitad en cortos (neutral en dólares); las de serie temporal reparten el
bruto entre las señales activas. Un activo es elegible en ``d`` si tiene precio en ``d`` y en
``d − L`` (historia suficiente) y lleva ≥ 30 días cotizando.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from itertools import product
from typing import Any

import numpy as np

from oracle.futures.lab import roll_mean, roll_std, roll_sum
from oracle.futures.multi import MultiPanel

MIN_ASSETS = 6
MIN_AGE_H = 30 * 24


# ----------------------------------------------------------------------------------- variables
def _cols(mp: MultiPanel, fn: Callable[[np.ndarray], np.ndarray], x: np.ndarray) -> np.ndarray:
    out = np.full(x.shape, np.nan)
    for j in range(mp.N):
        out[:, j] = fn(x[:, j])
    return out


def logc(mp: MultiPanel) -> np.ndarray:
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.asarray(np.log(mp.c))


def r1(mp: MultiPanel) -> np.ndarray:
    lc = logc(mp)
    out = np.full(lc.shape, np.nan)
    out[1:] = lc[1:] - lc[:-1]
    return out


def ret(mp: MultiPanel, L: int) -> np.ndarray:  # noqa: N803
    """Rendimiento logarítmico de ``L`` horas hasta el cierre de cada vela."""
    lc = logc(mp)
    out = np.full(lc.shape, np.nan)
    out[L:] = lc[L:] - lc[:-L]
    return out


def vol(mp: MultiPanel, w: int) -> np.ndarray:
    return _cols(mp, lambda x: roll_std(x, w), r1(mp))


def funding_sum(mp: MultiPanel, h: int) -> np.ndarray:
    """Funding liquidado acumulado en las últimas ``h`` horas (liquidaciones en aperturas ≤ d).

    Una hora cuenta como conocida solo si hay precio y la última liquidación tiene ≤ 9 h
    (``fund_rate`` finito): un mes de funding ausente es dato ausente, nunca funding 0
    (auditoría M007, hallazgo 3).
    """
    out = np.full(mp.fund_at.shape, np.nan)
    known = np.isfinite(mp.c) & np.isfinite(mp.fund_rate)
    for j in range(mp.N):
        out[:, j] = roll_sum(np.where(known[:, j], mp.fund_at[:, j], np.nan), h)
    return out


def funding_8h(mp: MultiPanel) -> np.ndarray:
    """Última tasa liquidada conocida, expresada por 8 h (tasa × 8 / horas desde la liquidación
    anterior): los cambios de intervalo (8 h → 4 h → 1 h) no alteran la escala. NaN si la
    última liquidación tiene más de 9 h."""
    out = np.full(mp.fund_at.shape, np.nan)
    mask = mp.fund_mask if mp.fund_mask is not None else mp.fund_at != 0
    for j in range(mp.N):
        idx = np.flatnonzero(mask[:, j])
        if idx.size < 2:
            continue
        gap_h = np.diff(idx).astype(float)
        rate = mp.fund_at[idx[1:], j] * 8.0 / np.clip(gap_h, 1.0, 8.0)
        ev = idx[1:]
        last = np.searchsorted(ev, np.arange(mp.T), side="right") - 1
        ok = last >= 0
        age = np.where(ok, np.arange(mp.T) - ev[np.maximum(last, 0)], 10**9)
        ok &= age <= 9
        out[ok, j] = rate[last[ok]]
    return out


def premium_mean(mp: MultiPanel, h: int) -> np.ndarray:
    if mp.premium is None:
        return np.full(mp.c.shape, np.nan)
    return _cols(mp, lambda x: roll_mean(x, h), mp.premium)


def taker_imb(mp: MultiPanel, h: int) -> np.ndarray:
    tb = _cols(mp, lambda x: roll_sum(x, h), mp.tb)
    v = _cols(mp, lambda x: roll_sum(x, h), mp.v)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.asarray(tb / v - 0.5)


def volume_shock(mp: MultiPanel, h: int, base: int) -> np.ndarray:
    a = _cols(mp, lambda x: roll_mean(x, h), mp.qv)
    b = _cols(mp, lambda x: roll_mean(x, base), mp.qv)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.asarray(np.log(a / b))


def market_r1(mp: MultiPanel) -> np.ndarray:
    """Rendimiento horario del mercado: media de los activos con dato."""
    r = r1(mp)
    with np.errstate(invalid="ignore"):
        cnt = np.isfinite(r).sum(axis=1)
        return np.where(cnt > 0, np.nansum(r, axis=1) / np.maximum(cnt, 1), np.nan)


def residual(mp: MultiPanel, h_beta: int, h_res: int) -> np.ndarray:
    """Rendimiento residual de ``h_res`` horas frente al mercado, con beta de ``h_beta`` horas."""
    r = r1(mp)
    m = market_r1(mp)
    out = np.full(r.shape, np.nan)
    for j in range(mp.N):
        x = r[:, j]
        ok = np.isfinite(x) & np.isfinite(m)
        xm = np.where(ok, x * m, np.nan)
        mm = np.where(ok, m * m, np.nan)
        cov = roll_mean(xm, h_beta) - roll_mean(np.where(ok, x, np.nan), h_beta) * roll_mean(
            np.where(ok, m, np.nan), h_beta
        )
        var = roll_mean(mm, h_beta) - roll_mean(np.where(ok, m, np.nan), h_beta) ** 2
        with np.errstate(invalid="ignore", divide="ignore"):
            beta = cov / var
        rx = roll_sum(np.where(ok, x, np.nan), h_res)
        rm = roll_sum(np.where(ok, m, np.nan), h_res)
        out[:, j] = rx - beta * rm
    return out


def age_ok(mp: MultiPanel) -> np.ndarray:
    first = np.argmax(np.isfinite(mp.c), axis=0)
    has = np.isfinite(mp.c).any(axis=0)
    idx = np.arange(mp.T)[:, None]
    return np.asarray(has[None, :] & (idx - first[None, :] >= MIN_AGE_H))


# ----------------------------------------------------------------------------------- carteras
def _slots(vals: np.ndarray, m: int, top: bool) -> np.ndarray:
    """Cupos (0…1) de los ``m`` extremos de ``vals``; los empatados en el corte comparten los
    cupos que quedan (auditoría M007, hallazgo 4: nada de desempate alfabético)."""
    v = -vals if top else vals
    srt = np.sort(v)
    b = srt[m - 1]
    strict = v < b
    tied = v == b
    out = strict.astype(float)
    rest = m - int(strict.sum())
    if tied.any() and rest > 0:
        out[tied] = rest / int(tied.sum())
    return np.asarray(out, dtype=float)


def xs_weights(
    score: np.ndarray, q: float, direction: int = 1, inv_vol: np.ndarray | None = None
) -> np.ndarray:
    """Largo en el ``q`` superior de ``score`` (o inferior si ``direction = −1``), corto en el
    opuesto; 0,5 de bruto por lado (pesos iguales, o ∝ 1/vol si ``inv_vol``). Los empates en el
    corte reparten el cupo; un activo en ambos lados queda con el neto."""
    k, n = score.shape
    w = np.zeros((k, n))
    for i in range(k):
        s = score[i] * direction
        ok = np.flatnonzero(np.isfinite(s))
        if ok.size < MIN_ASSETS:
            continue
        m = max(1, int(np.floor(q * ok.size)))
        row = np.zeros(n)
        for side, top in ((1.0, True), (-1.0, False)):
            sl = _slots(s[ok], m, top)
            if inv_vol is not None:
                iv = np.nan_to_num(inv_vol[i, ok], nan=0.0)
                sl = sl * (iv if (iv * sl).sum() > 0 else 1.0)
            if sl.sum() > 0:
                row[ok] += side * 0.5 * sl / sl.sum()
        w[i] = row
    return w


def ts_weights(
    signal: np.ndarray, inv_vol: np.ndarray | None = None, neutral: bool = False
) -> np.ndarray:
    """Serie temporal: peso ∝ signo(señal) (· 1/vol), bruto total 1; ``neutral`` resta la media
    para quedar neutral en dólares."""
    sgn = np.sign(np.nan_to_num(signal))
    raw = sgn * (np.nan_to_num(inv_vol, nan=0.0) if inv_vol is not None else 1.0)
    if neutral:
        act = sgn != 0
        cnt = np.maximum(act.sum(axis=1, keepdims=True), 1)
        raw = np.where(act, raw - raw.sum(axis=1, keepdims=True) / cnt, 0.0)
    g = np.abs(raw).sum(axis=1, keepdims=True)
    return np.where(g > 0, raw / np.where(g > 0, g, 1.0), 0.0)


def _elig(mp: MultiPanel, dec: np.ndarray, x: np.ndarray, L: int = 0) -> np.ndarray:  # noqa: N803
    ok = age_ok(mp)[dec] & np.isfinite(mp.c[dec]) & np.isfinite(x[dec])
    if L:
        ok &= np.isfinite(mp.c[np.maximum(dec - L, 0)])
    return np.where(ok, x[dec], np.nan)


# ----------------------------------------------------------------------------------- familias
FamilyFn = Callable[[MultiPanel, np.ndarray, dict[str, float]], np.ndarray]


@dataclass(frozen=True)
class MFamily:
    name: str
    mechanism: str
    fn: FamilyFn
    grid: dict[str, tuple[float, ...]]
    rebalance_h: tuple[int, ...]

    def variants(self) -> list[tuple[str, dict[str, float], int]]:
        keys = sorted(self.grid)
        out = []
        for combo in product(*(self.grid[k] for k in keys)):
            kw = dict(zip(keys, combo, strict=True))
            for r in self.rebalance_h:
                tag = ",".join(f"{k}={v:g}" for k, v in kw.items())
                out.append((f"{self.name}[{tag},R={r}]", kw, r))
        return out


def xs_mom(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    L = int(k["L"])  # noqa: N806
    return xs_weights(_elig(mp, dec, ret(mp, L), L), k["q"], 1)


def xs_rev(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    L = int(k["L"])  # noqa: N806
    return xs_weights(_elig(mp, dec, ret(mp, L), L), k["q"], -1)


def xs_carry(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    return xs_weights(_elig(mp, dec, funding_sum(mp, int(k["H"]))), k["q"], -1)


def xs_premium(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    return xs_weights(_elig(mp, dec, premium_mean(mp, int(k["H"]))), k["q"], -1)


def ts_trend(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    L = int(k["L"])  # noqa: N806
    sig = _elig(mp, dec, ret(mp, L), L)
    with np.errstate(divide="ignore"):
        iv = 1.0 / vol(mp, 720)[dec]
    return ts_weights(sig, iv, neutral=bool(k["neutral"]))


def xs_lowvol(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    v = vol(mp, int(k["H"]))
    with np.errstate(divide="ignore"):
        iv = 1.0 / v[dec] if k["rp"] else None
    return xs_weights(_elig(mp, dec, v), k["q"], -1, inv_vol=iv)


def xs_resrev(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    return xs_weights(_elig(mp, dec, residual(mp, 720, int(k["H"]))), k["q"], -1)


def xs_taker(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    return xs_weights(_elig(mp, dec, taker_imb(mp, int(k["H"]))), 1 / 3, int(k["dir"]))


def xs_volshock(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    sh = volume_shock(mp, 24, 720) * np.sign(ret(mp, 24))
    return xs_weights(_elig(mp, dec, sh, 24), 1 / 3, int(k["dir"]))


def fund_ts(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    """H-018 generalizada a todo el universo: z del funding liquidado (por 8 h) frente a 90
    días; contraria."""
    f8 = funding_8h(mp)
    z = np.full(f8.shape, np.nan)
    for j in range(mp.N):
        x = f8[:, j]
        # suelo de 0,5 pb por 8 h: con funding plano en la tasa base la desviación ≈ 0 y el z
        # explotaría por ruido (especialista de literatura, M007)
        z[:, j] = (x - roll_mean(x, 2160)) / np.maximum(roll_std(x, 2160), 0.00005)
    zz = _elig(mp, dec, z)
    sig = np.where(zz >= k["z"], -1.0, np.where(zz <= -k["z"], 1.0, 0.0))
    return ts_weights(np.where(np.isfinite(zz), sig, 0.0))


def market_long(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    del k
    ok = _elig(mp, dec, np.ones(mp.c.shape))
    return ts_weights(np.where(np.isfinite(ok), 1.0, 0.0))


FAMILIES: list[MFamily] = [
    MFamily(
        "M7_XS_MOM",
        "Momentum transversal: los ganadores relativos siguen ganando",
        xs_mom,
        {"L": (72, 168, 336, 672), "q": (0.2, 1 / 3)},
        (24, 168),
    ),
    MFamily(
        "M7_XS_REV",
        "Reversión transversal a corto plazo (sobrerreacción y liquidez)",
        xs_rev,
        {"L": (24, 72), "q": (0.2, 1 / 3)},
        (24, 72),
    ),
    MFamily(
        "M7_XS_CARRY",
        "Carry de funding: largo en funding bajo, corto en funding alto",
        xs_carry,
        {"H": (24, 72, 168), "q": (0.2, 1 / 3)},
        (8, 24, 72),
    ),
    MFamily(
        "M7_XS_PREMIUM",
        "Prima perpetuo/índice: largo con descuento, corto con prima",
        xs_premium,
        {"H": (8, 24, 72), "q": (0.2, 1 / 3)},
        (8, 24),
    ),
    MFamily(
        "M7_TS_TREND",
        "Tendencia diversificada por activo con ponderación por volatilidad",
        ts_trend,
        {"L": (168, 336, 672, 1344), "neutral": (0, 1)},
        (24, 168),
    ),
    MFamily(
        "M7_XS_LOWVOL",
        "Baja volatilidad: largo en activos tranquilos, corto en volátiles",
        xs_lowvol,
        {"H": (168, 720), "q": (0.2, 1 / 3), "rp": (0, 1)},
        (168,),
    ),
    MFamily(
        "M7_XS_RESREV",
        "Reversión del rendimiento residual frente al mercado (beta 30 d)",
        xs_resrev,
        {"H": (24, 72), "q": (0.2, 1 / 3)},
        (24, 72),
    ),
    MFamily(
        "M7_XS_TAKER",
        "Presión compradora tomadora: continuación (+1) o reversión (−1)",
        xs_taker,
        {"H": (24, 168), "dir": (1, -1)},
        (24, 168),
    ),
    MFamily(
        "M7_XS_VOLSHOCK",
        "Choque de volumen en la dirección del movimiento: atención",
        xs_volshock,
        {"dir": (1, -1)},
        (24, 72),
    ),
    MFamily(
        "M7_FUND_TS",
        "H-018 generalizada: funding extremo frente a 90 días, contraria",
        fund_ts,
        {"z": (1.5, 2.0)},
        (24, 72),
    ),
]
BENCHMARKS: list[MFamily] = [
    MFamily(
        "B_MARKET_LONG",
        "Referencia: largo en todo el universo, pesos iguales",
        market_long,
        {},
        (24,),
    ),
]


def family(name: str) -> MFamily:
    for f in FAMILIES + BENCHMARKS:
        if f.name == name:
            return f
    raise KeyError(name)


def n_variants() -> int:
    return sum(len(f.variants()) for f in FAMILIES)


def describe() -> list[dict[str, Any]]:
    return [
        {
            "name": f.name,
            "mechanism": f.mechanism,
            "grid": {k: list(v) for k, v in f.grid.items()},
            "rebalance_h": list(f.rebalance_h),
            "variants": len(f.variants()),
        }
        for f in FAMILIES
    ]

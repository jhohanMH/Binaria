"""Estrategias de futuros sobre velas de 1 h CERRADAS (decisión al cierre de la hora t).

Cada estrategia devuelve el lado objetivo s_t ∈ {−1, 0, +1} por hora, calculado solo con velas
≤ t; la posición se ejecuta en la apertura de la hora t+1 (orden a mercado). Familias:

* TSMOM(L, H, z0): momentum de serie temporal. Cada H horas (horas UTC múltiplo de H), lado =
  signo(R_L) si |R_L| / (σ_1h·√L) ≥ z0, si no plano; se mantiene hasta la siguiente revisión.
  R_L = ln(C_t / C_(t−L)); σ_1h = desviación típica de los retornos de 1 h en 168 h.
* DONCHIAN(N): entra largo si C_t > máx(H) de las N horas anteriores; corto si C_t < mín(L) de las N
  horas anteriores; sale del largo si C_t < mín(L) de las N/2 horas anteriores (y simétrico).
* RANGE_REV(th, H): reversión dentro del rango de 4 h: largo si la posición del cierre en el rango
  de las 4 últimas horas ≤ th, corto si ≥ 1 − th; se mantiene H horas.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view


@dataclass(frozen=True)
class Bars:
    """Velas de 1 h ordenadas: t = inicio de la hora (época, s)."""

    t: np.ndarray
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray

    def __post_init__(self) -> None:
        if self.t.size > 1 and (np.diff(self.t) <= 0).any():
            raise ValueError("velas desordenadas o duplicadas")


def _roll_max(x: np.ndarray, w: int) -> np.ndarray:
    out = np.full(x.size, np.nan)
    if x.size >= w:
        out[w - 1 :] = sliding_window_view(x, w).max(axis=1)
    return out


def _roll_min(x: np.ndarray, w: int) -> np.ndarray:
    out = np.full(x.size, np.nan)
    if x.size >= w:
        out[w - 1 :] = sliding_window_view(x, w).min(axis=1)
    return out


def _roll_std(x: np.ndarray, w: int) -> np.ndarray:
    out = np.full(x.size, np.nan)
    if x.size >= w:
        out[w - 1 :] = sliding_window_view(x, w).std(axis=1, ddof=1)
    return out


def hourly_sigma(b: Bars, w: int = 168) -> np.ndarray:
    r = np.diff(np.log(b.close), prepend=np.nan)
    return _roll_std(np.nan_to_num(r, nan=0.0), w)


def tsmom(b: Bars, L: int, H: int, z0: float) -> np.ndarray:  # noqa: N803
    hour = (b.t // 3600) % 24
    lc = np.log(b.close)
    R = np.full(b.t.size, np.nan)  # noqa: N806
    R[L:] = lc[L:] - lc[:-L]
    sig = hourly_sigma(b)
    raw = np.where(np.abs(R) >= z0 * sig * np.sqrt(L), np.sign(R), 0.0)
    raw = np.where(np.isfinite(R) & np.isfinite(sig), raw, 0.0)
    out = np.zeros(b.t.size)
    cur = 0.0
    for i in range(b.t.size):
        if (
            hour[i] % H == H - 1 or H == 1
        ):  # la decisión al CIERRE de la hora H−1 rige desde la hora H
            cur = raw[i]
        out[i] = cur
    return out


def donchian(b: Bars, N: int) -> np.ndarray:  # noqa: N803
    hi = np.concatenate([[np.nan], _roll_max(b.high, N)[:-1]])
    lo = np.concatenate([[np.nan], _roll_min(b.low, N)[:-1]])
    hx = np.concatenate([[np.nan], _roll_max(b.high, N // 2)[:-1]])
    lx = np.concatenate([[np.nan], _roll_min(b.low, N // 2)[:-1]])
    out = np.zeros(b.t.size)
    p = 0.0
    for i in range(b.t.size):
        c = b.close[i]
        if np.isnan(hi[i]):
            out[i] = 0.0
            continue
        if p <= 0 and c > hi[i]:
            p = 1.0
        elif p >= 0 and c < lo[i]:
            p = -1.0
        elif (p > 0 and c < lx[i]) or (p < 0 and c > hx[i]):
            p = 0.0
        out[i] = p
    return out


def range_rev(b: Bars, th: float, H: int) -> np.ndarray:  # noqa: N803
    mx, mn = _roll_max(b.high, 4), _roll_min(b.low, 4)
    with np.errstate(invalid="ignore", divide="ignore"):
        pos = (b.close - mn) / (mx - mn)
    raw = np.where(pos <= th, 1.0, np.where(pos >= 1 - th, -1.0, 0.0))
    raw = np.where(np.isfinite(pos), raw, 0.0)
    out = np.zeros(b.t.size)
    i = 0
    while i < b.t.size:
        if raw[i] != 0:
            out[i : i + H] = raw[i]
            i += H
        else:
            i += 1
    return out


@dataclass(frozen=True)
class Spec:
    family: str
    params: dict[str, float]

    @property
    def key(self) -> str:
        return f"{self.family}[" + ",".join(f"{k}={v:g}" for k, v in self.params.items()) + "]"

    def side(self, b: Bars) -> np.ndarray:
        p = self.params
        if self.family == "TSMOM":
            return tsmom(b, int(p["L"]), int(p["H"]), p["z0"])
        if self.family == "DONCHIAN":
            return donchian(b, int(p["N"]))
        if self.family == "RANGE_REV":
            return range_rev(b, p["th"], int(p["H"]))
        raise ValueError(self.family)


GRIDS: dict[str, dict[str, tuple[float, ...]]] = {
    "TSMOM": {"L": (24, 72, 168), "H": (4, 24), "z0": (0.0, 0.5)},
    "DONCHIAN": {"N": (24, 48, 96, 168)},
    "RANGE_REV": {"th": (0.05, 0.10), "H": (1, 4)},
}


def all_specs() -> list[Spec]:
    out = []
    for fam, grid in GRIDS.items():
        keys = list(grid)
        for vals in itertools.product(*(grid[k] for k in keys)):
            out.append(Spec(fam, dict(zip(keys, (float(v) for v in vals), strict=True))))
    return out

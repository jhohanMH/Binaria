"""Auditoría M007 (agente 7): utilidades sintéticas. Sin datos reales ni ventanas protegidas."""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments"))

from oracle.futures.lab import HOUR  # noqa: E402
from oracle.futures.multi import MultiPanel  # noqa: E402


def ts(s: str) -> int:
    return int(datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp())


def synth(
    n_t: int,
    n_a: int,
    seed: int = 0,
    start: str = "2022-01-01",
    vol: float = 0.005,
    fund_mu: float = 1e-4,
    fund_sd: float = 1e-4,
) -> MultiPanel:
    """Paseo aleatorio SIN señal: apertura = cierre previo; funding cada 8 h; prima y tomador
    aleatorios."""
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(vol * rng.standard_normal((n_t, n_a)), axis=0))
    o = np.vstack([c[:1], c[:-1]])
    h = np.maximum(o, c) * 1.002
    lo = np.minimum(o, c) * 0.998
    v = rng.uniform(50, 150, (n_t, n_a))
    tb = v * rng.uniform(0.4, 0.6, (n_t, n_a))
    t = ts(start) + HOUR * np.arange(n_t, dtype=np.int64)
    fund_at = np.zeros((n_t, n_a))
    settle = (t % (8 * HOUR)) == 0
    fund_at[settle] = rng.normal(fund_mu, fund_sd, (int(settle.sum()), n_a))
    fr = np.full((n_t, n_a), np.nan)
    last = np.full(n_a, np.nan)
    for i in range(n_t):
        if settle[i]:
            last = fund_at[i]
        fr[i] = last
    prem = rng.normal(0, 5e-4, (n_t, n_a))
    syms = [f"S{j:02d}USDT" for j in range(n_a)]
    return MultiPanel(syms, t, o, h, lo, c, v, c * v, tb, fr, fund_at, prem)


def blank(mp: MultiPanel, rows: slice, cols: slice | list[int] = slice(None)) -> None:
    """Hueco de datos (como el recorte 'exclude' de la semana sandbox)."""
    for a in (mp.o, mp.h, mp.l, mp.c, mp.v, mp.qv, mp.tb, mp.fund_rate):
        a[rows, cols] = np.nan
    mp.fund_at[rows, cols] = 0.0
    if mp.premium is not None:
        mp.premium[rows, cols] = np.nan

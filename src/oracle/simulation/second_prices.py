"""Precios de referencia a partir de velas spot de 1 s (DEC-027).

Solo se usan segundos CON operaciones (``n_trades > 0``). Con las velas de 1 s de Binance
(equivalentes segundo a segundo a las operaciones agregadas: AUD-0003/EXP-0003/EXP-0003b):

* ``first_at_or_after(T, s)``  = primera operación con ts >= T, si ocurre en [T, T+s):
  apertura de la primera vela con inicio en [T, T+s−1].
* ``last_strictly_before(T, s)`` = última operación con ts < T, si ocurre en [T−s, T):
  cierre de la última vela con inicio en [T−s, T−1].
* ``vwap(a, b)`` = precio medio ponderado por volumen de las operaciones en [a, b)
  (Σ volumen_cotizado / Σ volumen_base de las velas con inicio en [a, b)).
Todos los instantes son SEGUNDOS ENTEROS de época UTC. Sin dato válido → NaN (nunca se rellena).
Son precios de referencia de Binance spot: no son precios ejecutables ni precios contractuales
de ninguna plataforma binaria.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import polars as pl

from oracle.schemas import REAL_BARS, validate_frame


@dataclass(frozen=True)
class SecondPrices:
    t: np.ndarray  # inicio de cada segundo con operaciones (época, s), estrictamente creciente
    open: np.ndarray
    close: np.ndarray
    cum_base: np.ndarray  # longitud n+1
    cum_quote: np.ndarray

    @classmethod
    def from_klines(cls, sec: pl.DataFrame) -> SecondPrices:
        validate_frame(sec, REAL_BARS)
        if sec.height and set(sec.get_column("interval_seconds").unique().to_list()) != {1}:
            raise ValueError("SecondPrices requiere velas de 1 s")
        d = sec.filter(pl.col("n_trades") > 0).sort("ts_open")
        t = (d.get_column("ts_open").dt.epoch("s")).to_numpy().astype(np.int64)
        if t.size > 1 and not (np.diff(t) > 0).all():
            raise ValueError("segundos duplicados o desordenados")
        vb = d.get_column("volume_base").to_numpy().astype(float)
        vq = d.get_column("volume_quote").to_numpy().astype(float)
        return cls(
            t=t,
            open=d.get_column("open").to_numpy().astype(float),
            close=d.get_column("close").to_numpy().astype(float),
            cum_base=np.concatenate([[0.0], np.cumsum(vb)]),
            cum_quote=np.concatenate([[0.0], np.cumsum(vq)]),
        )

    def first_at_or_after(self, t_query: np.ndarray, max_age_s: int) -> np.ndarray:
        T = np.asarray(t_query, dtype=np.int64)  # noqa: N806
        if self.t.size == 0:
            return np.full(T.shape, np.nan)
        i = np.searchsorted(self.t, T, "left")
        j = np.clip(i, 0, self.t.size - 1)
        ok = (i < self.t.size) & (self.t[j] <= T + max_age_s - 1)
        return np.where(ok, self.open[j], np.nan)

    def last_strictly_before(self, t_query: np.ndarray, max_age_s: int) -> np.ndarray:
        T = np.asarray(t_query, dtype=np.int64)  # noqa: N806
        if self.t.size == 0:
            return np.full(T.shape, np.nan)
        i = np.searchsorted(self.t, T - 1, "right") - 1
        j = np.clip(i, 0, self.t.size - 1)
        ok = (i >= 0) & (self.t[j] >= T - max_age_s)
        return np.where(ok, self.close[j], np.nan)

    def vwap(self, start: np.ndarray, end: np.ndarray) -> np.ndarray:
        lo = np.searchsorted(self.t, np.asarray(start, dtype=np.int64), "left")
        hi = np.searchsorted(self.t, np.asarray(end, dtype=np.int64), "left")
        q = self.cum_base[hi] - self.cum_base[lo]
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(q > 0, (self.cum_quote[hi] - self.cum_quote[lo]) / q, np.nan)

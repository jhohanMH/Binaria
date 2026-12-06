"""Mercado sintético para ``selftest --mode paper`` (sin red): solo verifica el arnés de la
autoprueba. Sus resultados son SIMULADOS y nunca se presentan como ejecuciones en Binance."""

from __future__ import annotations

import numpy as np

from oracle.live.exchange import Kline
from oracle.live.fake import FakeExchange

HOUR_MS = 3_600_000


def synthetic_market(
    ex: FakeExchange, n: int = 400, seed: int = 11, price: float = 2000.0
) -> list[Kline]:
    rng = np.random.default_rng(seed)
    c = price * np.exp(np.cumsum(rng.normal(0.0, 0.004, n)))
    o = np.concatenate([[price], c[:-1]])
    hi = np.maximum(o, c) * 1.002
    lo = np.minimum(o, c) * 0.998
    t0 = 1_700_006_400_000
    ks = [
        Kline(
            t0 + i * HOUR_MS,
            float(o[i]),
            float(hi[i]),
            float(lo[i]),
            float(c[i]),
            1.0,
            t0 + (i + 1) * HOUR_MS - 1,
        )
        for i in range(n)
    ]
    ex.history = ks  # type: ignore[attr-defined]
    ex.last_price = ks[-1].close
    ex.clock_ms = ks[-1].close_time_ms + 5_000
    return ks

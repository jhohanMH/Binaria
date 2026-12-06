"""Modo paper: mercado REAL (datos públicos de Binance, sin claves) y ejecución SIMULADA en memoria.

Las órdenes no salen del ordenador: se ejecutan contra ``FakeExchange`` al último precio con
deslizamiento y comisiones supuestas. Sirve para observar la estrategia en tiempo real sin riesgo;
NO prueba la conectividad de órdenes con Binance (para eso: ``selftest`` en Demo Trading).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from oracle.live.binance import BinanceUSDM
from oracle.live.exchange import Kline
from oracle.live.fake import FakeExchange


@dataclass
class PaperExchange(FakeExchange):
    data_venue: str = "live"
    venue: str = "paper-simulado"
    public: Any = field(default=None, repr=False)

    def __post_init__(self) -> None:
        self.public = BinanceUSDM(self.data_venue, public_only=True)
        self.info = self.public.exchange_info()
        super().__post_init__()
        self.clock_ms = int(time.time() * 1000)

    def server_time_ms(self) -> int:
        self._maybe_fail("time")
        return int(time.time() * 1000)

    def klines(self, symbol: str, interval: str, limit: int) -> list[Kline]:
        self._maybe_fail("klines")
        ks: list[Kline] = self.public.klines(symbol, interval, limit)
        if ks and not self.last_price:
            self.last_price = ks[-1].close
        return ks

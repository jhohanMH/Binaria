"""Interfaz de exchange del motor y errores normalizados.

El motor solo habla con ``ExchangeAPI``. Implementaciones:
- ``oracle.live.fake.FakeExchange``: exchange SIMULADO en memoria (pruebas y modo paper).
- ``oracle.live.binance.BinanceUSDM``: Binance USDⓈ-M real (testnet / demo / live) con el conector
  oficial ``binance-sdk-derivatives-trading-usds-futures``.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol

# Códigos de Binance que indican un problema transitorio (se reintenta con la misma clientOrderId).
TRANSIENT_CODES = {-1000, -1001, -1003, -1006, -1007, -1008, -1021}
# Rechazos de negocio (no se reintentan): precisión, mínimo, margen, reduce-only, precio fuera
# de banda, stop duplicado u orden inexistente.
REJECT_CODES = {
    -1111,
    -1013,
    -4164,
    -2019,
    -2022,
    -4131,
    -4003,
    -4005,
    -1102,
    -1106,
    -2021,
    -4130,
    -2013,
}


class ExchangeError(RuntimeError):
    def __init__(self, msg: str, code: int | None = None) -> None:
        super().__init__(msg)
        self.code = code


class TransientError(ExchangeError):
    """Red, tiempo de espera, 5xx, límite de peticiones o desfase de reloj: se puede reintentar."""


class RejectedError(ExchangeError):
    """La orden no es válida tal cual: no se reintenta."""


@dataclass(frozen=True)
class Kline:
    open_time_ms: int
    open: float
    high: float
    low: float
    close: float
    volume: float
    close_time_ms: int
    closed: bool = True
    n_trades: int = 0
    taker_buy_base: float = float("nan")  # volumen base comprado por tomadores (campo 9 de la API)

    @classmethod
    def from_rest(cls, k: list[Any]) -> Kline:
        return cls(
            int(k[0]),
            float(k[1]),
            float(k[2]),
            float(k[3]),
            float(k[4]),
            float(k[5]),
            int(k[6]),
            True,
            int(k[8]) if len(k) > 8 else 0,
            float(k[9]) if len(k) > 9 else float("nan"),
        )


@dataclass(frozen=True)
class Position:
    qty: Decimal  # con signo: > 0 largo, < 0 corto
    entry_price: float

    @property
    def side(self) -> int:
        return 0 if self.qty == 0 else (1 if self.qty > 0 else -1)


@dataclass(frozen=True)
class Fill:
    order_id: str
    client_id: str
    status: str  # FILLED, NEW, CANCELED, REJECTED, EXPIRED
    avg_price: float
    executed_qty: Decimal
    commission_usdt: float = 0.0
    time_ms: int = 0  # hora de la última actualización en el reloj del exchange (updateTime)


class ExchangeAPI(Protocol):
    venue: str

    def server_time_ms(self) -> int: ...
    def exchange_info(self) -> dict[str, Any]: ...
    def klines(self, symbol: str, interval: str, limit: int) -> list[Kline]: ...
    def position(self, symbol: str) -> Position: ...
    def open_orders(self, symbol: str) -> list[dict[str, Any]]: ...
    def market_order(
        self, symbol: str, side: str, qty: Decimal, client_id: str, reduce_only: bool
    ) -> Fill: ...
    def stop_market_close(
        self, symbol: str, side: str, stop_price: Decimal, client_id: str
    ) -> Fill: ...
    def cancel_all(self, symbol: str) -> None: ...
    def query_order(self, symbol: str, client_id: str) -> Fill | None: ...
    def balance_usdt(self) -> float: ...
    def commission(self, symbol: str) -> tuple[float, float]: ...
    def prepare_symbol(self, symbol: str, leverage: int) -> dict[str, Any]:
        """Deja el símbolo listo: modo de posición único (one-way), apalancamiento ``leverage`` y
        margen aislado (si no hay posición). Devuelve la configuración resultante."""
        ...

    def income_between(self, symbol: str, start_ms: int, end_ms: int) -> dict[str, float]:
        """PnL realizado, comisiones (positivas = pagadas) y funding entre dos instantes."""
        ...

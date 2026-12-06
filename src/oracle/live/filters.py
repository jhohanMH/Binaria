"""Filtros de símbolo de Binance USDⓈ-M (exchangeInfo) y redondeo exacto con Decimal.

Nunca se codifican mínimos ni precisiones: se leen de ``exchangeInfo`` al arrancar.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Any


class FilterError(ValueError):
    """Orden que no cumple los filtros del símbolo (no se envía)."""


@dataclass(frozen=True)
class SymbolFilters:
    symbol: str
    tick_size: Decimal
    step_size: Decimal
    min_qty: Decimal
    max_qty: Decimal
    market_step_size: Decimal
    market_min_qty: Decimal
    market_max_qty: Decimal
    min_notional: Decimal
    percent_up: Decimal
    percent_down: Decimal
    status: str

    @classmethod
    def from_exchange_info(cls, info: dict[str, Any], symbol: str) -> SymbolFilters:
        (s,) = [x for x in info["symbols"] if x["symbol"] == symbol]
        f = {x["filterType"]: x for x in s["filters"]}
        pp = f.get("PERCENT_PRICE", {})
        return cls(
            symbol=symbol,
            tick_size=Decimal(f["PRICE_FILTER"]["tickSize"]),
            step_size=Decimal(f["LOT_SIZE"]["stepSize"]),
            min_qty=Decimal(f["LOT_SIZE"]["minQty"]),
            max_qty=Decimal(f["LOT_SIZE"]["maxQty"]),
            market_step_size=Decimal(f["MARKET_LOT_SIZE"]["stepSize"]),
            market_min_qty=Decimal(f["MARKET_LOT_SIZE"]["minQty"]),
            market_max_qty=Decimal(f["MARKET_LOT_SIZE"]["maxQty"]),
            min_notional=Decimal(f["MIN_NOTIONAL"]["notional"]),
            percent_up=Decimal(pp.get("multiplierUp", "10")),
            percent_down=Decimal(pp.get("multiplierDown", "0")),
            status=str(s["status"]),
        )

    # ------------------------------------------------------------------ redondeos
    def floor_qty(self, qty: float | Decimal, market: bool = True) -> Decimal:
        step = self.market_step_size if market else self.step_size
        q = Decimal(str(qty))
        return (q / step).to_integral_value(rounding=ROUND_DOWN) * step

    def round_price(self, price: float | Decimal) -> Decimal:
        p = Decimal(str(price))
        return (p / self.tick_size).to_integral_value(rounding=ROUND_HALF_UP) * self.tick_size

    def ceil_qty_for_notional(
        self, notional: Decimal, price: Decimal, market: bool = True
    ) -> Decimal:
        step = self.market_step_size if market else self.step_size
        q = (notional / price / step).to_integral_value(rounding=ROUND_DOWN) * step
        while q * price < notional:
            q += step
        return q

    # ------------------------------------------------------------------ validación
    def validate_order(
        self, qty: Decimal, price: Decimal, market: bool = True, reduce_only: bool = False
    ) -> None:
        """Valida cantidad y nocional. Las órdenes reduce-only están exentas del nocional mínimo
        en Binance USDⓈ-M (mensaje de -4164: «...unless you choose reduce only»): así se puede
        cerrar una posición cuyo nocional cayó por debajo del mínimo tras moverse el precio."""
        mn = self.market_min_qty if market else self.min_qty
        mx = self.market_max_qty if market else self.max_qty
        step = self.market_step_size if market else self.step_size
        if self.status != "TRADING":
            raise FilterError(f"{self.symbol} no está en TRADING ({self.status})")
        if qty < mn or qty > mx:
            raise FilterError(f"cantidad {qty} fuera de [{mn}, {mx}]")
        if (qty / step) != (qty / step).to_integral_value():
            raise FilterError(f"cantidad {qty} no es múltiplo de {step}")
        if not reduce_only and qty * price < self.min_notional:
            raise FilterError(f"nocional {qty * price} < mínimo {self.min_notional}")

    def validate_stop_price(self, stop: Decimal) -> None:
        if (stop / self.tick_size) != (stop / self.tick_size).to_integral_value():
            raise FilterError(f"precio {stop} no es múltiplo de {self.tick_size}")

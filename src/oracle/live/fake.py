"""Exchange SIMULADO en memoria (pruebas y modo paper). NO es Binance ni Binance Demo.

Reproduce lo que el motor necesita de Binance USDⓈ-M: filtros, órdenes a mercado con deslizamiento,
stop de cierre (STOP_MARKET closePosition) evaluado con el máximo/mínimo de cada vela, comisiones,
funding, la semántica real de ``clientOrderId`` (única solo entre órdenes abiertas: reenviar una
orden a mercado ejecutada la DUPLICA) y fallos inyectables (transitorios, rechazos, reloj).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from oracle.live.exchange import Fill, Kline, Position, RejectedError
from oracle.live.filters import FilterError, SymbolFilters


def default_exchange_info(symbol: str = "ETHUSDT") -> dict[str, Any]:
    """Filtros del testnet de Binance (2026-12-06), solo para pruebas; el motor real los lee."""
    tick, step, mn = ("0.01", "0.001", "20") if symbol == "ETHUSDT" else ("0.10", "0.0001", "50")
    return {
        "symbols": [
            {
                "symbol": symbol,
                "status": "TRADING",
                "filters": [
                    {
                        "filterType": "PRICE_FILTER",
                        "tickSize": tick,
                        "minPrice": "0.01",
                        "maxPrice": "1000000",
                    },
                    {"filterType": "LOT_SIZE", "stepSize": step, "minQty": step, "maxQty": "10000"},
                    {
                        "filterType": "MARKET_LOT_SIZE",
                        "stepSize": step,
                        "minQty": step,
                        "maxQty": "10000",
                    },
                    {"filterType": "MIN_NOTIONAL", "notional": mn},
                    {
                        "filterType": "PERCENT_PRICE",
                        "multiplierUp": "1.05",
                        "multiplierDown": "0.95",
                    },
                ],
            }
        ]
    }


@dataclass
class FakeExchange:
    symbol: str = "ETHUSDT"
    balance: float = 50.0
    taker_fee: float = 0.0005
    maker_fee: float = 0.0002
    slippage_bps: float = 1.0
    stop_slippage_bps: float = 3.0
    venue: str = "paper-simulado"
    clock_ms: int = 0
    clock_offset_ms: int = 0  # desfase del reloj del exchange frente al local
    last_price: float = 0.0
    info: dict[str, Any] = field(default_factory=dict)
    fail_next: list[Exception] = field(default_factory=list)
    fail_on: dict[str, list[Exception]] = field(
        default_factory=dict
    )  # fallos dirigidos por operación
    _pos_qty: Decimal = Decimal(0)
    _entry: float = 0.0
    _stop: dict[str, Any] | None = None
    _orders: dict[str, Fill] = field(default_factory=dict)
    _realized: list[dict[str, float]] = field(default_factory=list)
    _seq: int = 0
    calls: list[str] = field(default_factory=list)
    market_fills: int = 0
    fill_latency_ms: int = 1500  # cada ejecución avanza el reloj (latencia + asentamiento)
    hedge_mode: bool = False
    leverage: int = 20  # el valor por defecto habitual de Binance; el motor lo baja a 1×

    def __post_init__(self) -> None:
        if not self.info:
            self.info = default_exchange_info(self.symbol)
        self.filters = SymbolFilters.from_exchange_info(self.info, self.symbol)

    # -------------------------------------------------------------- utilidades de fallo
    def _maybe_fail(self, op: str) -> None:
        self.calls.append(op)
        if self.fail_on.get(op):
            raise self.fail_on[op].pop(0)
        if self.fail_next:
            raise self.fail_next.pop(0)

    # -------------------------------------------------------------- consultas
    def server_time_ms(self) -> int:
        self._maybe_fail("time")
        return self.clock_ms + self.clock_offset_ms

    def exchange_info(self) -> dict[str, Any]:
        self._maybe_fail("exchange_info")
        return self.info

    def klines(self, symbol: str, interval: str, limit: int) -> list[Kline]:
        self._maybe_fail("klines")
        return list(self.history[-limit:]) if hasattr(self, "history") else []

    def position(self, symbol: str) -> Position:
        self._maybe_fail("position")
        return Position(self._pos_qty, self._entry)

    def open_orders(self, symbol: str) -> list[dict[str, Any]]:
        self._maybe_fail("open_orders")
        return [dict(self._stop)] if self._stop else []

    def query_order(self, symbol: str, client_id: str) -> Fill | None:
        self._maybe_fail("query_order")
        return self._orders.get(client_id)

    def balance_usdt(self) -> float:
        self._maybe_fail("balance")
        return self.balance

    def prepare_symbol(self, symbol: str, leverage: int) -> dict[str, Any]:
        self._maybe_fail("prepare_symbol")
        if self.hedge_mode:
            return {"dual_side_position": True, "leverage": None, "margin_type": None}
        self.leverage = leverage
        return {"dual_side_position": False, "leverage": leverage, "margin_type": "ISOLATED"}

    def commission(self, symbol: str) -> tuple[float, float]:
        return self.maker_fee, self.taker_fee

    def income_between(self, symbol: str, start_ms: int, end_ms: int) -> dict[str, float]:
        rows = [r for r in self._realized if start_ms <= r["t"] <= end_ms]
        return {
            "realized_pnl": sum(r["pnl"] for r in rows),
            "commission": sum(r["fee"] for r in rows),
            "funding": sum(r.get("funding", 0.0) for r in rows),
        }

    # -------------------------------------------------------------- órdenes
    def market_order(
        self, symbol: str, side: str, qty: Decimal, client_id: str, reduce_only: bool
    ) -> Fill:
        self._maybe_fail("market_order")
        # Como Binance: la clientOrderId solo es única entre órdenes ABIERTAS. Una orden a mercado
        # ya ejecutada NO impide reenviarla: reenviar crea OTRA orden (duplicado). El motor debe
        # consultar antes de reintentar; esta simulación no lo protege.
        px = self.last_price * (1 + (self.slippage_bps / 1e4) * (1 if side == "BUY" else -1))
        try:
            self.filters.validate_order(qty, Decimal(str(px)), reduce_only=reduce_only)
        except FilterError as e:
            raise RejectedError(str(e), -4164) from e
        signed = qty if side == "BUY" else -qty
        if reduce_only and (self._pos_qty == 0 or (self._pos_qty > 0) == (signed > 0)):
            raise RejectedError("ReduceOnly Order is rejected", -2022)
        notional = float(qty) * px
        if not reduce_only and notional / 1.0 > self.balance:
            raise RejectedError("Margin is insufficient", -2019)
        fee = notional * self.taker_fee
        self.clock_ms += self.fill_latency_ms
        self._apply_fill(signed, px, fee)
        self._seq += 1
        f = Fill(str(self._seq), client_id, "FILLED", px, qty, fee, self.clock_ms)
        self._orders[client_id] = f
        self.market_fills += 1
        return f

    def stop_market_close(
        self, symbol: str, side: str, stop_price: Decimal, client_id: str
    ) -> Fill:
        self._maybe_fail("stop_order")
        if self._stop is not None and self._stop["clientOrderId"] == client_id:
            return self._orders[client_id]  # ya abierta con esa id
        if self._stop is not None:
            raise RejectedError(
                "An open stop or take profit order with closePosition in the direction "
                "is existing.",
                -4130,
            )
        self.filters.validate_stop_price(stop_price)
        if self._pos_qty == 0:
            raise RejectedError("no hay posición que cerrar", -2022)
        long_ = self._pos_qty > 0
        if (long_ and side != "SELL") or (not long_ and side != "BUY"):
            raise RejectedError("lado del stop incoherente con la posición", -2021)
        if (long_ and float(stop_price) >= self.last_price) or (
            not long_ and float(stop_price) <= self.last_price
        ):
            raise RejectedError("Order would immediately trigger.", -2021)
        self._seq += 1
        self._stop = {
            "clientOrderId": client_id,
            "orderId": str(self._seq),
            "type": "STOP_MARKET",
            "side": side,
            "stopPrice": str(stop_price),
            "closePosition": True,
        }
        f = Fill(str(self._seq), client_id, "NEW", 0.0, Decimal(0))
        self._orders[client_id] = f
        return f

    def cancel_all(self, symbol: str) -> None:
        self._maybe_fail("cancel_all")
        self._stop = None

    # -------------------------------------------------------------- simulación de mercado
    def _apply_fill(self, signed: Decimal, px: float, fee: float) -> None:
        self.balance -= fee
        if self._pos_qty == 0 or (self._pos_qty > 0) == (signed > 0):
            new = self._pos_qty + signed
            self._entry = (
                self._entry * float(abs(self._pos_qty)) + px * float(abs(signed))
            ) / float(abs(new))
            self._pos_qty = new
            self._realized.append({"t": self.clock_ms, "pnl": 0.0, "fee": fee})
            return
        closing = min(abs(signed), abs(self._pos_qty))
        side = 1 if self._pos_qty > 0 else -1
        pnl = side * (px - self._entry) * float(closing)
        self.balance += pnl
        self._pos_qty += signed
        self._realized.append({"t": self.clock_ms, "pnl": pnl, "fee": fee})
        if self._pos_qty == 0:
            self._entry = 0.0
            self._stop = None

    def on_bar(self, k: Kline, funding_rate: float | None = None) -> str | None:
        """Avanza el mercado una vela: stop con máximo/mínimo dentro de la vela, último precio =
        cierre y, si se indica, liquidación de funding en el cierre (= apertura de la siguiente),
        ANTES de que el motor opere en esa apertura (como en Binance: paga quien tiene posición en
        ese instante). Devuelve la clientOrderId del stop si se ejecutó."""
        self.clock_ms = k.close_time_ms
        hit = None
        if self._stop is not None:
            sp = float(self._stop["stopPrice"])
            long_ = self._pos_qty > 0
            if (long_ and k.low <= sp) or (not long_ and k.high >= sp):
                base = min(k.open, sp) if long_ else max(k.open, sp)
                px = base * (1 - (self.stop_slippage_bps / 1e4) * (1 if long_ else -1))
                qty = abs(self._pos_qty)
                cid, oid = str(self._stop["clientOrderId"]), str(self._stop["orderId"])
                fee = float(qty) * px * self.taker_fee
                self._apply_fill(-self._pos_qty, px, fee)
                self._orders[cid] = Fill(oid, cid, "FILLED", px, qty, fee, self.clock_ms)
                self._stop = None
                hit = cid
        self.last_price = k.close
        self.clock_ms = k.close_time_ms + 1
        if funding_rate is not None and self._pos_qty != 0:
            side = 1 if self._pos_qty > 0 else -1
            f = -side * funding_rate * float(abs(self._pos_qty)) * k.close
            self.balance += f
            self._realized.append({"t": self.clock_ms, "pnl": 0.0, "fee": 0.0, "funding": f})
        return hit

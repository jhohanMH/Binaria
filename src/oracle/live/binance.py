"""Adaptador Binance USDⓈ-M con el conector OFICIAL ``binance-sdk-derivatives-trading-usds-futures``
(versión fijada en ``uv.lock``). Verificado contra la documentación oficial (2026-12-06):

- Entrada y cierre: ``POST /fapi/v1/order`` MARKET con ``newOrderRespType=RESULT`` (estado final).
- Stop de protección: desde 2025-12-09 las órdenes condicionales van por ``POST /fapi/v1/algoOrder``
  (``algoType=CONDITIONAL``, ``type=STOP_MARKET``, ``triggerPrice``, ``closePosition=true``,
  ``workingType=MARK_PRICE``, ``priceProtect=true``). En ``/fapi/v1/order`` devuelven -4120.
- El SDK se crea con ``retries=0``: reintentar una orden a mercado a ciegas puede DUPLICAR la
  posición (la clientOrderId solo es única entre órdenes abiertas). Los reintentos los gestiona el
  motor consultando la orden primero.
- Credenciales: SOLO desde variables de entorno; este módulo nunca las escribe ni las registra.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
from decimal import Decimal
from typing import Any

from binance_common import errors as bce
from binance_common.configuration import ConfigurationRestAPI
from binance_common.constants import (
    DERIVATIVES_TRADING_USDS_FUTURES_REST_API_DEMO_URL,
    DERIVATIVES_TRADING_USDS_FUTURES_REST_API_PROD_URL,
    DERIVATIVES_TRADING_USDS_FUTURES_REST_API_TESTNET_URL,
    DERIVATIVES_TRADING_USDS_FUTURES_WS_STREAMS_PROD_URL,
    DERIVATIVES_TRADING_USDS_FUTURES_WS_STREAMS_TESTNET_URL,
)
from binance_sdk_derivatives_trading_usds_futures.derivatives_trading_usds_futures import (
    DerivativesTradingUsdsFutures,
)
from binance_sdk_derivatives_trading_usds_futures.rest_api.models import enums as E  # noqa: N812

from oracle.live.exchange import (
    REJECT_CODES,
    TRANSIENT_CODES,
    ExchangeError,
    Fill,
    Kline,
    Position,
    RejectedError,
    TransientError,
)

REST_URLS = {
    "testnet": DERIVATIVES_TRADING_USDS_FUTURES_REST_API_TESTNET_URL,
    "demo": DERIVATIVES_TRADING_USDS_FUTURES_REST_API_DEMO_URL,
    "live": DERIVATIVES_TRADING_USDS_FUTURES_REST_API_PROD_URL,
}
# Base de los streams de mercado; el SDK añade la ruta (``/market/stream``). La de Demo Trading no
# figura entre las constantes del SDK: se toma de la documentación de Binance y es configurable.
WS_STREAM_URLS = {
    "testnet": DERIVATIVES_TRADING_USDS_FUTURES_WS_STREAMS_TESTNET_URL,
    "demo": "wss://demo-fstream.binance.com",
    "live": DERIVATIVES_TRADING_USDS_FUTURES_WS_STREAMS_PROD_URL,
}


def _code(e: Exception) -> int | None:
    m = re.search(r'"code"\s*:\s*(-?\d+)', str(getattr(e, "error_message", "")) or str(e))
    return int(m.group(1)) if m else None


def _wrap(e: Exception) -> ExchangeError:
    code = _code(e)
    msg = str(getattr(e, "error_message", e))
    if (
        isinstance(e, (bce.NetworkError, bce.ServerError, bce.TooManyRequestsError))
        or code in TRANSIENT_CODES
    ):
        return TransientError(msg, code)
    if code in REJECT_CODES or isinstance(e, bce.BadRequestError):
        return RejectedError(msg, code)
    if isinstance(e, (bce.UnauthorizedError, bce.ForbiddenError, bce.RateLimitBanError)):
        return RejectedError(msg, code)
    return ExchangeError(msg, code)


class BinanceUSDM:
    def __init__(
        self,
        venue: str,
        *,
        recv_window: int = 5000,
        timeout_ms: int = 10_000,
        public_only: bool = False,
    ) -> None:
        if venue not in REST_URLS:
            raise ValueError(f"venue desconocido: {venue}")
        self.venue = venue
        key = None if public_only else os.environ.get("ORACLE_BINANCE_API_KEY")
        secret = None if public_only else os.environ.get("ORACLE_BINANCE_API_SECRET")
        if not public_only and (not key or not secret):
            raise RejectedError(
                "faltan ORACLE_BINANCE_API_KEY / ORACLE_BINANCE_API_SECRET en el entorno"
            )
        cfg = ConfigurationRestAPI(
            api_key=key,
            api_secret=secret,
            base_path=REST_URLS[venue],
            timeout=timeout_ms,
            retries=0,
        )
        self.c = DerivativesTradingUsdsFutures(config_rest_api=cfg).rest_api
        self.recv = recv_window

    def _do(self, fn: Any, *a: Any, **kw: Any) -> Any:
        try:
            return fn(*a, **kw).data()
        except bce.Error as e:
            raise _wrap(e) from e
        except (OSError, TimeoutError) as e:
            raise TransientError(str(e)) from e

    @staticmethod
    def _d(x: Any) -> Any:
        return x.to_dict() if hasattr(x, "to_dict") else x

    # ------------------------------------------------------------------ públicos
    def server_time_ms(self) -> int:
        return int(self._do(self.c.check_server_time).server_time)

    def exchange_info(self) -> dict[str, Any]:
        return dict(self._d(self._do(self.c.exchange_information)))

    def klines(self, symbol: str, interval: str, limit: int) -> list[Kline]:
        """Últimas ``limit`` velas; pagina hacia atrás de 1.500 en 1.500 (límite de la API)."""
        iv = E.KlineCandlestickDataIntervalEnum["INTERVAL_" + interval]
        out: list[Kline] = []
        end: int | None = None
        while len(out) < limit:
            kw: dict[str, Any] = {
                "symbol": symbol,
                "interval": iv,
                "limit": min(limit - len(out), 1500),
            }
            if end is not None:
                kw["end_time"] = end
            rows = self._do(self.c.kline_candlestick_data, **kw)
            page = [Kline.from_rest(r) for r in rows]
            if not page:
                break
            out = page + out
            end = page[0].open_time_ms - 1
            if len(page) < kw["limit"]:
                break
        return out[-limit:]

    # ------------------------------------------------------------------ cuenta
    def position(self, symbol: str) -> Position:
        rows = [
            self._d(r)
            for r in self._do(self.c.position_information_v3, symbol=symbol, recv_window=self.recv)
        ]
        rows = [r for r in rows if r.get("symbol") == symbol]
        if not rows:
            return Position(Decimal(0), 0.0)
        amt = sum((Decimal(str(r.get("positionAmt", "0"))) for r in rows), Decimal(0))
        entry = float(rows[0].get("entryPrice", 0) or 0)
        return Position(amt, entry)

    def open_orders(self, symbol: str) -> list[dict[str, Any]]:
        algo = self._d(
            self._do(self.c.current_all_algo_open_orders, symbol=symbol, recv_window=self.recv)
        )
        rows = algo if isinstance(algo, list) else algo.get("orders", [])
        out = []
        for raw in rows:
            r = self._d(raw)
            out.append({**r, "clientOrderId": r.get("clientAlgoId", r.get("clientOrderId"))})
        return out

    def balance_usdt(self) -> float:
        rows = [
            self._d(r) for r in self._do(self.c.futures_account_balance_v3, recv_window=self.recv)
        ]
        usdt = [r for r in rows if r.get("asset") == "USDT"]
        return float(usdt[0].get("availableBalance", usdt[0].get("balance", 0))) if usdt else 0.0

    def prepare_symbol(self, symbol: str, leverage: int) -> dict[str, Any]:
        mode = self._d(self._do(self.c.get_current_position_mode, recv_window=self.recv))
        dual = bool(mode.get("dualSidePosition", False))
        if dual:  # el motor no envía positionSide: con modo cobertura no opera
            return {"dual_side_position": True, "leverage": None, "margin_type": None}
        lev = self._d(
            self._do(
                self.c.change_initial_leverage,
                symbol=symbol,
                leverage=leverage,
                recv_window=self.recv,
            )
        )
        margin = "ISOLATED"
        try:
            self._do(
                self.c.change_margin_type,
                symbol=symbol,
                margin_type=E.ChangeMarginTypeMarginTypeEnum["ISOLATED"],
                recv_window=self.recv,
            )
        except RejectedError as e:
            if (
                e.code != -4046
            ):  # -4046: ya estaba en aislado; otro rechazo (p. ej., posición abierta) se informa
                margin = f"sin cambiar ({e.code})"
        return {
            "dual_side_position": False,
            "leverage": int(lev.get("leverage", leverage)),
            "margin_type": margin,
        }

    def commission(self, symbol: str) -> tuple[float, float]:
        r = self._d(self._do(self.c.user_commission_rate, symbol=symbol, recv_window=self.recv))
        return float(r["makerCommissionRate"]), float(r["takerCommissionRate"])

    def income_between(self, symbol: str, start_ms: int, end_ms: int) -> dict[str, float]:
        rows = [
            self._d(r)
            for r in self._do(
                self.c.get_income_history,
                symbol=symbol,
                start_time=start_ms,
                end_time=end_ms,
                limit=1000,
                recv_window=self.recv,
            )
        ]

        def tot(kind: str, usdt: bool = True) -> float:
            return sum(
                float(r.get("income", 0))
                for r in rows
                if r.get("incomeType") == kind and (r.get("asset") == "USDT") == usdt
            )

        # Las comisiones pagadas en BNB (descuento) no son USDT: se informan aparte y no se mezclan.
        return {
            "realized_pnl": tot("REALIZED_PNL"),
            "commission": -tot("COMMISSION"),
            "funding": tot("FUNDING_FEE"),
            "commission_non_usdt": -tot("COMMISSION", usdt=False),
        }

    # ------------------------------------------------------------------ órdenes
    def market_order(
        self, symbol: str, side: str, qty: Decimal, client_id: str, reduce_only: bool
    ) -> Fill:
        kw: dict[str, Any] = {
            "symbol": symbol,
            "side": E.NewOrderSideEnum[side],
            "type": E.NewOrderTypeEnum["MARKET"],
            "quantity": float(qty),
            "new_client_order_id": client_id,
            "new_order_resp_type": E.NewOrderNewOrderRespTypeEnum["RESULT"],
            "recv_window": self.recv,
        }
        if reduce_only:
            kw["reduce_only"] = E.NewOrderReduceOnlyEnum["TRUE"]
        return self._fill(self._d(self._do(self.c.new_order, **kw)), client_id)

    @staticmethod
    def _fill(r: dict[str, Any], client_id: str) -> Fill:
        return Fill(
            str(r.get("orderId")),
            client_id,
            str(r.get("status")),
            float(r.get("avgPrice") or 0),
            Decimal(str(r.get("executedQty") or "0")),
            0.0,
            int(r.get("updateTime") or 0),
        )

    def stop_market_close(
        self, symbol: str, side: str, stop_price: Decimal, client_id: str
    ) -> Fill:
        r = self._d(
            self._do(
                self.c.new_algo_order,
                algo_type=E.NewAlgoOrderAlgoTypeEnum["CONDITIONAL"],
                symbol=symbol,
                side=E.NewAlgoOrderSideEnum[side],
                type=E.NewAlgoOrderTypeEnum["STOP_MARKET"],
                trigger_price=float(stop_price),
                working_type=E.NewAlgoOrderWorkingTypeEnum["MARK_PRICE"],
                close_position=E.NewAlgoOrderClosePositionEnum["TRUE"],
                price_protect=E.NewAlgoOrderPriceProtectEnum["TRUE"],
                client_algo_id=client_id,
                recv_window=self.recv,
            )
        )
        return Fill(
            str(r.get("algoId")), client_id, str(r.get("algoStatus", "NEW")), 0.0, Decimal(0)
        )

    def cancel_all(self, symbol: str) -> None:
        for fn in (self.c.cancel_all_algo_open_orders, self.c.cancel_all_open_orders):
            with contextlib.suppress(RejectedError):  # nada que cancelar
                self._do(fn, symbol=symbol, recv_window=self.recv)

    def query_order(self, symbol: str, client_id: str) -> Fill | None:
        """Busca la orden por clientOrderId; si no existe como orden normal, como orden algorítmica
        (stops). Devuelve None si no existe en ninguna de las dos (-2013 / no encontrada)."""
        try:
            return self._fill(
                self._d(
                    self._do(
                        self.c.query_order,
                        symbol=symbol,
                        orig_client_order_id=client_id,
                        recv_window=self.recv,
                    )
                ),
                client_id,
            )
        except RejectedError:
            pass
        try:
            a = self._d(
                self._do(self.c.query_algo_order, client_algo_id=client_id, recv_window=self.recv)
            )
        except RejectedError:
            return None
        if not a or not a.get("algoId"):
            return None
        return Fill(
            str(a.get("algoId")),
            client_id,
            str(a.get("algoStatus", "")),
            0.0,
            Decimal(0),
            0.0,
            int(a.get("updateTime") or 0),
        )


def describe_public(venue: str, symbol: str) -> dict[str, Any]:
    """Comprobación pública (sin credenciales): hora, filtros del símbolo y última vela."""
    b = BinanceUSDM(venue, public_only=True)
    info = b.exchange_info()
    s = next(x for x in info["symbols"] if x["symbol"] == symbol)
    ks = b.klines(symbol, "1h", 2)
    return {
        "venue": venue,
        "server_time_ms": b.server_time_ms(),
        "status": s["status"],
        "filters": {f["filterType"]: f for f in s["filters"]},
        "last_kline": json.loads(json.dumps(ks[-1].__dict__)),
    }

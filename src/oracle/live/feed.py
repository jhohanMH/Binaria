"""Velas cerradas en tiempo real: WebSocket del conector oficial + respaldo REST + vigilante.

- ``WsKlineStream`` (hilo propio con su bucle asyncio): stream ``<symbol>@kline_1h`` del SDK
  oficial. Cada mensaje actualiza el último precio; las velas cerradas (``x = true``) se entregan
  al ``BarFeed``. Reconexión: si la conexión cae o no llega ningún mensaje en ``stale_s`` segundos,
  se cierra y se vuelve a abrir con espera exponencial (1 s → 60 s); además se renueva antes de
  las 24 h que Binance permite por conexión.
- ``BarFeed``: entrega cada vela cerrada EXACTAMENTE una vez y en orden. Si la vela esperada no ha
  llegado por WebSocket ``rest_after_s`` segundos después de su cierre, la pide por REST (respaldo).
El motor sigue validando huecos, retrasos y duplicados por su cuenta (defensa en profundidad).
"""

from __future__ import annotations

import asyncio
import os
import queue
import threading
import time
import urllib.parse
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any, Protocol

from oracle.live.exchange import Kline

HOUR_MS = 3_600_000


class RestKlines(Protocol):
    def klines(self, symbol: str, interval: str, limit: int) -> list[Kline]: ...


@dataclass
class FeedStatus:
    ws_url: str = ""
    connected: bool = False
    last_msg_ms: int = 0
    last_price: float = 0.0
    reconnects: int = 0
    ws_bars: int = 0
    rest_bars: int = 0
    last_bar_open_ms: int = 0
    last_error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def kline_from_ws(k: dict[str, Any]) -> Kline:
    return Kline(
        int(k["t"]),
        float(k["o"]),
        float(k["h"]),
        float(k["l"]),
        float(k["c"]),
        float(k["v"]),
        int(k["T"]),
        bool(k["x"]),
        int(k.get("n", 0)),
        float(k.get("V", "nan")),
    )


def proxy_from_env() -> dict[str, Any] | None:
    """Proxy HTTPS del entorno (si existe) en el formato del SDK. Nunca se registra."""
    px = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if not px:
        return None
    u = urllib.parse.urlparse(px)
    d: dict[str, Any] = {"host": u.hostname, "port": u.port, "protocol": u.scheme}
    if u.username:
        d["auth"] = {
            "username": urllib.parse.unquote(u.username),
            "password": urllib.parse.unquote(u.password or ""),
        }
    return d


class BarFeed:
    def __init__(
        self,
        symbol: str,
        rest: RestKlines,
        *,
        interval_ms: int = HOUR_MS,
        rest_after_s: float = 15.0,
        rest_min_gap_s: float = 10.0,
        now_ms: Callable[[], int] = lambda: int(time.time() * 1000),
    ) -> None:
        self.symbol, self.rest, self.interval_ms = symbol, rest, interval_ms
        self.rest_after_s, self.rest_min_gap_s, self.now_ms = rest_after_s, rest_min_gap_s, now_ms
        self.q: queue.Queue[Kline] = queue.Queue()
        self.status = FeedStatus()
        self.last_open_ms = 0
        self._last_rest_ms = 0

    def set_last(self, open_ms: int) -> None:
        self.last_open_ms = open_ms
        self.status.last_bar_open_ms = open_ms

    def on_ws_kline(self, k: Kline) -> None:
        """Llamado desde el hilo del WebSocket."""
        now = self.now_ms()
        self.status.last_msg_ms, self.status.last_price = now, k.close
        if k.closed:
            self.q.put(k)

    def next_bars(self, timeout_s: float = 1.0) -> list[tuple[Kline, str]]:
        got: list[Kline] = []
        try:
            got.append(self.q.get(timeout=timeout_s))
            while True:
                got.append(self.q.get_nowait())
        except queue.Empty:
            pass
        out: list[tuple[Kline, str]] = []
        for k in sorted(got, key=lambda x: x.open_time_ms):
            if k.open_time_ms > self.last_open_ms:
                out.append((k, "ws"))
                self._advance(k, "ws")
        if not out and self.last_open_ms:
            out.extend(self._rest_fallback())
        return out

    def _advance(self, k: Kline, src: str) -> None:
        self.last_open_ms = k.open_time_ms
        self.status.last_bar_open_ms = k.open_time_ms
        if src == "ws":
            self.status.ws_bars += 1
        else:
            self.status.rest_bars += 1

    def _rest_fallback(self) -> list[tuple[Kline, str]]:
        now = self.now_ms()
        expected_close = self.last_open_ms + 2 * self.interval_ms - 1
        if (
            now < expected_close + self.rest_after_s * 1000
            or now - self._last_rest_ms < self.rest_min_gap_s * 1000
        ):
            return []
        self._last_rest_ms = now
        try:
            ks = self.rest.klines(self.symbol, "1h", 5)
        except Exception as e:  # el respaldo nunca debe tumbar el bucle principal
            self.status.last_error = f"REST: {type(e).__name__}: {e}"[:300]
            return []
        out: list[tuple[Kline, str]] = []
        for k in sorted(ks, key=lambda x: x.open_time_ms):
            if k.open_time_ms > self.last_open_ms and k.close_time_ms < now:
                out.append((k, "rest"))
                self._advance(k, "rest")
        return out


class WsKlineStream(threading.Thread):
    def __init__(
        self,
        url: str,
        symbol: str,
        feed: BarFeed,
        *,
        stale_s: float = 90.0,
        max_conn_s: float = 23 * 3600,
    ) -> None:
        super().__init__(daemon=True, name="oracle-ws-kline")
        self.url, self.symbol, self.feed = url, symbol.lower(), feed
        self.stale_s, self.max_conn_s = stale_s, max_conn_s
        self._stop_evt = threading.Event()
        feed.status.ws_url = url

    def stop(self) -> None:
        self._stop_evt.set()

    def run(self) -> None:
        asyncio.run(self._main())

    def _on_message(self, d: Any) -> None:
        payload = d.to_dict() if hasattr(d, "to_dict") else d
        k = payload.get("k") if isinstance(payload, dict) else None
        if k:
            self.feed.on_ws_kline(kline_from_ws(k))

    async def _main(self) -> None:
        from binance_common.configuration import ConfigurationWebSocketStreams  # noqa: PLC0415
        from binance_sdk_derivatives_trading_usds_futures.derivatives_trading_usds_futures import (  # noqa: PLC0415
            DerivativesTradingUsdsFutures,
        )
        from binance_sdk_derivatives_trading_usds_futures.websocket_streams.models import (  # noqa: PLC0415
            enums as ws_enums,
        )

        backoff = 1.0
        st = self.feed.status
        while not self._stop_evt.is_set():
            conn = None
            try:
                cfg = ConfigurationWebSocketStreams(
                    stream_url=self.url, reconnect_delay=5000, proxy=proxy_from_env()
                )
                client = DerivativesTradingUsdsFutures(config_ws_streams=cfg)
                conn = await client.websocket_streams.create_connection()  # type: ignore[no-untyped-call]
                stream = await conn.kline_candlestick_streams(
                    symbol=self.symbol,
                    interval=ws_enums.KlineCandlestickStreamsIntervalEnum["INTERVAL_1h"],
                )
                stream.on("message", self._on_message)
                st.connected, backoff = True, 1.0
                opened = time.time()
                st.last_msg_ms = max(st.last_msg_ms, int(opened * 1000))
                while not self._stop_evt.is_set():
                    await asyncio.sleep(1.0)
                    if time.time() * 1000 - st.last_msg_ms > self.stale_s * 1000:
                        raise TimeoutError(f"sin mensajes durante {self.stale_s:.0f} s")
                    if time.time() - opened > self.max_conn_s:
                        break  # renovación preventiva antes del corte de 24 h
            except Exception as e:  # cualquier fallo de red o del stream → reconexión
                st.last_error = f"WS: {type(e).__name__}: {e}"[:300]
            finally:
                st.connected = False
                if conn is not None:
                    try:
                        await conn.close_connection(close_session=True)
                    except Exception as e:
                        st.last_error = f"WS cierre: {type(e).__name__}: {e}"[:300]
            if self._stop_evt.is_set():
                break
            st.reconnects += 1
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60.0)

"""Panel de control local (solo lectura): lee ``state.json``, ``feed.json`` y el diario del motor.

Se sirve con la biblioteca estándar en ``127.0.0.1`` (nunca en una interfaz pública), sin recursos
externos ni credenciales. ``build_status`` es la única fuente de las cifras (también la usa
``oracle-live status``). El panel no envía órdenes.
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

VENUE_LABEL = {
    "paper": "SIMULADO (no es Binance)",
    "testnet": "BINANCE TESTNET",
    "demo": "BINANCE DEMO TRADING",
    "live": "DINERO REAL",
}
SIDE = {1: "LARGO", -1: "CORTO", 0: "FUERA"}


def _read_json(p: Path) -> dict[str, Any]:
    try:
        return dict(json.loads(p.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return {}


def _tail(p: Path, n: int) -> list[dict[str, Any]]:
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines()[-n:]:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def _collapse(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Agrupa eventos consecutivos idénticos (salvo la hora) en una fila con sus repeticiones."""
    out: list[dict[str, Any]] = []
    for e in events:
        body = {k: v for k, v in e.items() if k != "ts"}
        if out and {k: v for k, v in out[-1].items() if k not in ("ts", "count")} == body:
            out[-1]["count"] = out[-1].get("count", 1) + 1
            out[-1]["ts"] = e.get("ts")
        else:
            out.append(dict(e))
    return out


def _iso(ms: int | float | None) -> str:
    return datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%d %H:%M:%S UTC") if ms else ""


def build_status(
    base: Path, mode: str, strategy: dict[str, Any], now_ms: int | None = None
) -> dict[str, Any]:
    """Resumen de estado para el panel y la CLI. ``strategy``: clave, símbolo, capital y reglas."""
    now = now_ms if now_ms is not None else int(time.time() * 1000)
    st = _read_json(base / "state.json")
    feed = _read_json(base / "feed.json")
    events = _collapse(_tail(base / "journal.jsonl", 400))[-40:]
    side = int(st.get("position_side", 0) or 0)
    qty = float(st.get("position_qty", 0) or 0)
    entry = float(st.get("entry_price", 0) or 0)
    stop = float(st.get("stop_price") or 0)
    last = float(feed.get("last_price") or 0)
    taker = float(strategy.get("taker_fee", 0.0005))
    risk = qty * abs(entry - stop) + qty * stop * taker if side and stop else 0.0
    unreal = side * (last - entry) * qty if side and last else 0.0
    trades = list(st.get("trades", []))
    eq, cum = [], 0.0
    for t in trades:
        cum += float(t.get("net_usdt", 0))
        eq.append({"t": int(t.get("close_ms", 0)), "equity": round(cum, 6)})
    wins = sum(1 for t in trades if float(t.get("net_usdt", 0)) > 0)
    sig = st.get("last_signal", {}) or {}
    msg_age = (now - int(feed.get("last_msg_ms", 0))) / 1000 if feed.get("last_msg_ms") else None
    if st.get("halted"):
        health = ("critical", "DETENIDO: " + str(st.get("halt_reason", "")))
    elif not feed:
        health = ("serious", "Motor sin datos de mercado (¿está en marcha?)")
    elif not feed.get("connected") or (msg_age is not None and msg_age > 120):
        health = ("warning", "WebSocket desconectado: respaldo REST activo")
    else:
        health = ("good", "Conectado")
    return {
        "generated_utc": _iso(now),
        "mode": mode,
        "venue_label": VENUE_LABEL.get(mode, mode),
        "strategy": strategy,
        "health": {"level": health[0], "text": health[1]},
        "signal": {
            "target": SIDE.get(int(sig.get("target", 0) or 0), "FUERA"),
            "bar_utc": _iso(sig.get("bar_open_ms")),
            "changed": bool(sig.get("changed", False)),
            "close": sig.get("close"),
        },
        "position": {
            "side": SIDE.get(side, "FUERA"),
            "qty": st.get("position_qty", "0"),
            "entry": entry or None,
            "stop": stop or None,
            "target": "sin objetivo fijo: sale por cambio de señal o por stop",
            "entry_utc": _iso(st.get("entry_ms")) if side else "",
            "risk_usdt": round(risk, 4),
            "last_price": last or None,
            "unrealized_usdt": round(unreal, 4),
        },
        "pnl": {
            "realized_total_usdt": round(float(st.get("total_realized_usdt", 0)), 4),
            "realized_today_usdt": round(float(st.get("day_realized_usdt", 0)), 4),
            "fees_usdt": round(float(st.get("total_fees_usdt", 0)), 4),
            "funding_usdt": round(float(st.get("total_funding_usdt", 0)), 4),
            "max_drawdown_usdt": round(float(st.get("max_drawdown_usdt", 0)), 4),
            "trades": len(trades),
            "win_rate": round(wins / len(trades), 4) if trades else None,
            "consecutive_losses": st.get("consecutive_losses", 0),
        },
        "capital": {
            "balance_usdt": st.get("last_balance_usdt"),
            "capital_usdt": strategy.get("capital_usdt"),
        },
        "connection": {
            "ws_connected": bool(feed.get("connected", False)),
            "ws_url": feed.get("ws_url", ""),
            "last_msg_age_s": round(msg_age, 1) if msg_age is not None else None,
            "reconnects": feed.get("reconnects", 0),
            "ws_bars": feed.get("ws_bars", 0),
            "rest_bars": feed.get("rest_bars", 0),
            "last_error": feed.get("last_error", ""),
            "clock_drift_ms": st.get("clock_drift_ms", 0),
            "last_bar_utc": _iso(st.get("last_bar_open_ms")),
            "halted": bool(st.get("halted", False)),
        },
        "equity": eq,
        "trades": trades[-50:],
        "events": events,
    }


PAGE_PATH = Path(__file__).with_name("dashboard.html")


def serve(base: Path, mode: str, strategy: dict[str, Any], port: int = 8765) -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path.startswith("/api/status"):
                body = json.dumps(
                    build_status(base, mode, strategy), ensure_ascii=False, default=str
                ).encode()
                ctype = "application/json; charset=utf-8"
            elif self.path in ("/", "/index.html"):
                body, ctype = PAGE_PATH.read_bytes(), "text/html; charset=utf-8"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'",
            )
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:
            return

    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Panel en http://127.0.0.1:{port}  (Ctrl+C para salir; solo lectura)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()

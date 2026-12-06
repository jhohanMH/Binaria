"""CLI del motor de ejecución ``oracle-live`` (también ``python -m oracle.live.app``).

Órdenes:
  check      conectividad pública (sin claves): hora del servidor, estado y filtros del símbolo
  run        arranca el motor: paper | testnet | demo | live (live BLOQUEADO sin certificado)
  selftest   ciclo completo + pruebas de fallo en testnet/demo (o 'paper' = simulador sin red)
  status     resumen de estado en JSON (mismas cifras que el panel)
  dashboard  panel local de solo lectura en http://127.0.0.1:<puerto>
  resume     reanuda un motor detenido por un interruptor, tras revisar la causa
  flatten    cancela órdenes y cierra la posición del símbolo (emergencia; pide --yes)

Las claves se leen SOLO de ``ORACLE_BINANCE_API_KEY`` / ``ORACLE_BINANCE_API_SECRET``.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import threading
import time
from pathlib import Path
from typing import Any

import yaml

from oracle.futures.strategies import Spec
from oracle.live.engine import Breakers, Engine, EngineConfig, default_paths
from oracle.live.exchange import ExchangeAPI
from oracle.live.sizing import SizingRules
from oracle.live.state import Journal, StateStore

MODES = ("paper", "testnet", "demo", "live")
DEFAULT_CONFIG = Path("config") / "live" / "oracle_live.example.yaml"


def repo_root() -> Path:
    here = Path.cwd()
    for p in (here, *here.parents):
        if (p / "pyproject.toml").exists() and (p / "src" / "oracle").exists():
            return p
    return here


def load_config(path: Path | None) -> dict[str, Any]:
    p = path or repo_root() / DEFAULT_CONFIG
    cfg = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    for k in ("api_key", "api_secret", "secret", "key"):
        if k in cfg:
            raise SystemExit(f"la configuración no puede contener '{k}': use variables de entorno")
    return dict(cfg)


def engine_config(cfg: dict[str, Any]) -> EngineConfig:
    s = cfg.get("strategy", {})
    return EngineConfig(
        symbol=str(cfg.get("symbol", "ETHUSDT")),
        spec=Spec(
            str(s.get("family", "TSMOM")),
            {k: float(v) for k, v in (s.get("params") or {"L": 72, "H": 24, "z0": 0.0}).items()},
        ),
        stop_k_atr=float(cfg.get("stop", {}).get("k_atr", 3.0)),
        atr_window=int(cfg.get("stop", {}).get("atr_window", 24)),
        sizing=SizingRules(**{k: v for k, v in (cfg.get("sizing") or {}).items()}),
        breakers=Breakers(**{k: v for k, v in (cfg.get("breakers") or {}).items()}),
        capital_usdt=float(cfg["capital_usdt"]) if cfg.get("capital_usdt") else None,
    )


def strategy_summary(cfg: dict[str, Any]) -> dict[str, Any]:
    ec = engine_config(cfg)
    return {
        "key": ec.spec.key,
        "symbol": ec.symbol,
        "capital_usdt": ec.capital_usdt,
        "risk_frac": ec.sizing.risk_frac,
        "stop": f"{ec.stop_k_atr}×ATR{ec.atr_window}",
        "taker_fee": ec.sizing.taker_fee,
    }


def ws_url(cfg: dict[str, Any], venue: str) -> str:
    from oracle.live.binance import WS_STREAM_URLS  # noqa: PLC0415

    return str((cfg.get("ws_urls") or {}).get(venue) or WS_STREAM_URLS[venue])


def make_exchange(mode: str, cfg: dict[str, Any]) -> ExchangeAPI:
    if mode == "paper":
        from oracle.live.paper import PaperExchange  # noqa: PLC0415

        p = cfg.get("paper") or {}
        return PaperExchange(
            symbol=str(cfg.get("symbol", "ETHUSDT")),
            balance=float(p.get("balance_usdt", 50.0)),
            data_venue=str(p.get("data_venue", "live")),
        )
    from oracle.live.binance import BinanceUSDM  # noqa: PLC0415

    return BinanceUSDM(mode)


def _write_json(path: Path, d: dict[str, Any]) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, default=str), encoding="utf-8")
    os.replace(tmp, path)


# ------------------------------------------------------------------------------------- órdenes
def cmd_check(a: argparse.Namespace) -> int:
    from oracle.live.binance import describe_public  # noqa: PLC0415

    r = describe_public(a.venue, a.symbol)
    keep = ("PRICE_FILTER", "LOT_SIZE", "MARKET_LOT_SIZE", "MIN_NOTIONAL", "PERCENT_PRICE")
    r["filters"] = {k: v for k, v in r["filters"].items() if k in keep}
    r["clock_drift_ms"] = r["server_time_ms"] - int(time.time() * 1000)
    print(json.dumps(r, indent=1, ensure_ascii=False, default=str))
    return 0


def cmd_run(a: argparse.Namespace) -> int:
    from oracle.live.feed import BarFeed, WsKlineStream  # noqa: PLC0415
    from oracle.live.gate import LiveBlockedError, assert_live_allowed  # noqa: PLC0415

    cfg = load_config(a.config)
    ec = engine_config(cfg)
    root = repo_root()
    if a.mode == "live":
        try:
            assert_live_allowed(root, ec.spec.key)
        except LiveBlockedError as e:
            print(f"BLOQUEADO: {e}", file=sys.stderr)
            return 2
    ex = make_exchange(a.mode, cfg)
    state_path, journal_path = default_paths(root, a.mode)
    eng = Engine(ec, ex, StateStore(state_path), Journal(journal_path))
    paper = a.mode == "paper"
    if paper and eng.state.position_side != 0:
        # La posición simulada vivía en memoria y se perdió al detener el proceso:
        # se descarta sin PnL.
        eng.j.log(
            "paper_position_discarded", side=eng.state.position_side, qty=eng.state.position_qty
        )
        (
            eng.state.position_side,
            eng.state.position_qty,
            eng.state.stop_price,
            eng.state.stop_client_id,
        ) = 0, "0", "", ""
    eng.start()
    rest = getattr(ex, "public", None) if paper else ex
    venue = str((cfg.get("paper") or {}).get("data_venue", "live")) if paper else a.mode
    feed = BarFeed(ec.symbol, rest)  # type: ignore[arg-type]
    feed.set_last(eng.state.last_bar_open_ms)
    ws = WsKlineStream(ws_url(cfg, venue), ec.symbol, feed)
    ws.start()
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    print(
        f"Motor en marcha · modo {a.mode} · {ec.spec.key} · {ec.symbol}. "
        f"Panel: oracle-live dashboard --mode {a.mode}. Ctrl+C para detener."
    )
    feed_path = state_path.parent / "feed.json"
    last_write = 0.0
    while not stop.is_set():
        for k, src in feed.next_bars(timeout_s=1.0):
            eng.j.log("bar_received", source=src, open_time_ms=k.open_time_ms)
            if paper:
                ex.on_bar(k)  # type: ignore[attr-defined]
            eng.on_bar(k)
        if time.time() - last_write >= 2.0:
            _write_json(feed_path, {**feed.status.to_dict(), "written_ms": int(time.time() * 1000)})
            last_write = time.time()
    ws.stop()
    if paper:
        eng.j.log("stop", note="motor paper detenido; la simulación en memoria termina aquí")
        print("Motor paper detenido (la posición simulada, si había, no se conserva).")
    else:
        eng.j.log(
            "stop",
            note="motor detenido por el usuario; una posición abierta conserva su stop",
        )
        print(
            "Motor detenido. Si había posición, sigue protegida por su stop en el exchange "
            "(ver 'flatten')."
        )
    return 0


def cmd_selftest(a: argparse.Namespace) -> int:
    from oracle.live.selftest import run_selftest  # noqa: PLC0415

    root = repo_root()
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    workdir = root / "data" / "live" / a.mode / f"selftest-{stamp}"
    if a.mode == "paper":
        from oracle.live.fake import FakeExchange  # noqa: PLC0415
        from oracle.live.selftest_sim import synthetic_market  # noqa: PLC0415

        ex = FakeExchange(symbol=a.symbol, balance=50.0)
        synthetic_market(ex)
        rep = run_selftest(
            ex,
            a.symbol,
            workdir,
            label="SIMULADOR LOCAL (no es Binance)",
            now_ms=lambda: ex.clock_ms,
            sleep=lambda s: None,
        )
    else:
        from oracle.live.binance import BinanceUSDM  # noqa: PLC0415

        label = {"testnet": "Binance Futures Testnet", "demo": "Binance Demo Trading"}[a.mode]
        rep = run_selftest(BinanceUSDM(a.mode), a.symbol, workdir, label=label)
    for s in rep["steps"]:
        print(("OK   " if s["ok"] else "FALLO"), s["step"])
    print(
        f"Resultado: {'SUPERADA' if rep['passed'] else 'NO SUPERADA'} · "
        f"informe: {workdir / 'selftest_report.json'}"
    )
    return 0 if rep["passed"] else 1


def cmd_status(a: argparse.Namespace) -> int:
    from oracle.live.dashboard import build_status  # noqa: PLC0415

    cfg = load_config(a.config)
    base = default_paths(repo_root(), a.mode)[0].parent
    d = build_status(base, a.mode, strategy_summary(cfg))
    d.pop("events", None)
    print(json.dumps(d, indent=1, ensure_ascii=False, default=str))
    return 0


def cmd_dashboard(a: argparse.Namespace) -> int:
    from oracle.live.dashboard import serve  # noqa: PLC0415

    cfg = load_config(a.config)
    serve(default_paths(repo_root(), a.mode)[0].parent, a.mode, strategy_summary(cfg), a.port)
    return 0


def cmd_resume(a: argparse.Namespace) -> int:
    state_path, journal_path = default_paths(repo_root(), a.mode)
    store, j = StateStore(state_path), Journal(journal_path)
    st = store.load()
    if not st.halted:
        print("El motor no está detenido.")
        return 0
    j.log("RESUME", previous_reason=st.halt_reason, note=a.note)
    st.halted, st.halt_reason, st.consecutive_losses, st.api_error_streak = False, "", 0, 0
    store.save(st)
    print("Reanudado. Arranque de nuevo el motor con 'run'.")
    return 0


def cmd_flatten(a: argparse.Namespace) -> int:
    if not a.yes:
        print(
            "Acción de emergencia: cancela las órdenes y cierra la posición. Repita con --yes.",
            file=sys.stderr,
        )
        return 2
    from oracle.live.binance import BinanceUSDM  # noqa: PLC0415

    ex = BinanceUSDM(a.mode)
    ex.cancel_all(a.symbol)
    p = ex.position(a.symbol)
    if p.side != 0:
        f = ex.market_order(
            a.symbol,
            "SELL" if p.qty > 0 else "BUY",
            abs(p.qty),
            "ORCZ" + str(int(time.time())),
            True,
        )
        print(f"Cerrada: {f.executed_qty} a {f.avg_price} ({f.status})")
    print(
        f"Posición actual: {ex.position(a.symbol).qty} · "
        f"órdenes abiertas: {len(ex.open_orders(a.symbol))}"
    )
    _, journal_path = default_paths(repo_root(), a.mode)
    Journal(journal_path).log("FLATTEN", symbol=a.symbol)
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="oracle-live", description="Motor de ejecución ORACLE para Binance USDⓈ-M"
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--venue", choices=("testnet", "demo", "live"), default="testnet")
    c.add_argument("--symbol", default="ETHUSDT")
    c.set_defaults(fn=cmd_check)
    r = sub.add_parser("run")
    r.add_argument("--mode", choices=MODES, required=True)
    r.add_argument("--config", type=Path)
    r.set_defaults(fn=cmd_run)
    s = sub.add_parser("selftest")
    s.add_argument("--mode", choices=("paper", "testnet", "demo"), required=True)
    s.add_argument("--symbol", default="ETHUSDT")
    s.set_defaults(fn=cmd_selftest)
    for name, fn in (("status", cmd_status), ("dashboard", cmd_dashboard)):
        x = sub.add_parser(name)
        x.add_argument("--mode", choices=MODES, required=True)
        x.add_argument("--config", type=Path)
        if name == "dashboard":
            x.add_argument("--port", type=int, default=8765)
        x.set_defaults(fn=fn)
    u = sub.add_parser("resume")
    u.add_argument("--mode", choices=MODES, required=True)
    u.add_argument("--note", required=True, help="qué se revisó y por qué se reanuda")
    u.set_defaults(fn=cmd_resume)
    f = sub.add_parser("flatten")
    f.add_argument("--mode", choices=("testnet", "demo", "live"), required=True)
    f.add_argument("--symbol", default="ETHUSDT")
    f.add_argument("--yes", action="store_true")
    f.set_defaults(fn=cmd_flatten)
    return ap


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    return int(a.fn(a))


if __name__ == "__main__":
    raise SystemExit(main())

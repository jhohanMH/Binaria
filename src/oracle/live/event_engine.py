"""Motor para estrategias de EVENTO de la Misión 006 (``oracle.futures.hypotheses``).

Misma regla que ``oracle.futures.lab.simulate``:
- decisión al cierre de cada vela con la familia congelada; si no hay posición y la señal es
  LARGO o CORTO, entrada a mercado en la apertura siguiente;
- salida a mercado al cierre de la vela ``i + h`` (``h`` velas después de la de decisión), o antes
  por el stop de protección (STOP_MARKET closePosition por precio de marca, ``stop_k`` × ATR24);
- tras una salida se puede volver a entrar en la misma vela si la señal lo pide.
Reutiliza del motor base la idempotencia de órdenes, la conciliación con el exchange, el PnL desde
el historial de ingresos y los interruptores.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from oracle.futures.hypotheses import families
from oracle.futures.lab import Family, Panel
from oracle.live.engine import Engine, EngineConfig
from oracle.live.exchange import ExchangeAPI, Kline
from oracle.live.state import Journal, StateStore


@dataclass(frozen=True)
class EventSpec:
    family: str
    params: dict[str, float] = field(default_factory=dict)
    h: int = 24  # velas de tenencia
    # stop de protección (× ATR24) congelado con la estrategia y validado con ella
    stop_k: float = 8.0

    @property
    def key(self) -> str:
        inner = ",".join(f"{k}={v:g}" for k, v in sorted(self.params.items()))
        return f"{self.family}[{inner},h={self.h},stop={self.stop_k:g}]"


# Insumos que cada familia necesita además de las velas (auditoría D, hallazgo 3b) y su historia
# mínima en velas de 1 h según sus parámetros (hallazgo 3c).
EXTRA_INPUTS: dict[str, set[str]] = {
    "H018_FUNDING_CROWD": {"funding"},
    "H031_FUNDING_NEG": {"funding"},
    "H019_PREMIUM_REV": {"premium"},
    "H026_FUNDING_SETTLE": {"premium"},
    "H020_OI_PRICE": {"open_interest"},
    "H021_LIQ_CASCADE": {"open_interest"},
    "H027_LEAD_LAG": {"reference_asset"},
}


def lookback_bars(family: str, params: dict[str, float]) -> int:
    """Velas de historia necesarias para que la señal esté definida (con margen del 25 %)."""
    k = params
    base = {
        "H018_FUNDING_CROWD": 2160,
        "H019_PREMIUM_REV": 168,
        "H020_OI_PRICE": 720 + int(k.get("k", 24)),
        "H021_LIQ_CASCADE": 721,
        "H022_TAKER_FLOW": 720 + int(k.get("k", 24)),
        "H023_EFFICIENT_TREND": int(k.get("L", 168)) + 1,
        "H024_SQUEEZE": 720 + 24 + int(k.get("N", 48)),
        "H025_SEASONAL_HOUR": 1,
        "H026_FUNDING_SETTLE": 1,
        "H027_LEAD_LAG": 720 + int(k.get("k", 4)),
        "H028_VARIANCE_RATIO": 168 + int(k.get("k", 12)),
        "H030_DAILY_TSMOM": max(int(k.get("L", 56)) * 24, 24) + 24 * 90 + 24,
        "H031_FUNDING_NEG": 24 * 180,
        "H032_DAILY_DONCHIAN": int(k.get("N", 55)) * 24 + 1,
    }.get(family, 4500)
    return int(base * 1.25) + 1


def family_by_name(name: str) -> Family:
    for f in families():
        if f.name == name:
            return f
    raise KeyError(f"familia desconocida: {name}")


def panel_from_klines(asset: str, ks: list[Kline]) -> Panel:
    """Panel con lo que dan las velas de la API (sin funding, prima ni OI: quedan en NaN/None)."""
    t = np.array([k.open_time_ms // 1000 for k in ks], dtype=np.int64)
    arr = {
        f: np.array([getattr(k, f) for k in ks], dtype=float)
        for f in ("open", "high", "low", "close", "volume", "taker_buy_base")
    }
    n = np.array([k.n_trades for k in ks], dtype=float)
    nan = np.full(t.size, np.nan)
    return Panel(
        asset,
        t,
        arr["open"],
        arr["high"],
        arr["low"],
        arr["close"],
        arr["volume"],
        arr["taker_buy_base"],
        n,
        nan,
        {},
    )


class EventEngine(Engine):
    def __init__(  # noqa: PLR0917
        self,
        cfg: EngineConfig,
        spec: EventSpec,
        ex: ExchangeAPI,
        store: StateStore,
        journal: Journal,
        now_ms: Callable[[], int] | None = None,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        super().__init__(cfg, ex, store, journal)
        if now_ms is not None:
            self.now_ms = now_ms
        if sleep is not None:
            self.sleep = sleep
        self.spec = spec
        self.fam = family_by_name(spec.family)
        missing = EXTRA_INPUTS.get(spec.family, set())
        need = lookback_bars(spec.family, dict(spec.params))
        if missing:
            raise ValueError(
                f"{spec.family} necesita {sorted(missing)}, que el motor en vivo aún no suministra"
            )
        if cfg.history_bars < need:
            raise ValueError(f"{spec.family} necesita ≥ {need} velas de historia (history_bars)")
        if abs(cfg.stop_k_atr - spec.stop_k) > 1e-12:
            raise ValueError("el stop del motor debe ser el congelado con la estrategia (stop_k)")

    def panel(self) -> Panel:
        return panel_from_klines(self.cfg.symbol, self.history)

    def _target(self) -> int:
        s = self.fam.fn(self.panel(), dict(self.spec.params))
        v = s[-1] if s.size else 0.0
        return int(np.sign(v)) if np.isfinite(v) else 0

    def _act(self, target: int, changed: bool, k: Kline) -> None:
        st = self.state
        pos = self._call(lambda: self.ex.position(self.cfg.symbol))
        if pos.side != 0:
            entry_bar = (st.entry_ms // self.cfg.interval_ms) * self.cfg.interval_ms
            if k.open_time_ms < entry_bar + (self.spec.h - 1) * self.cfg.interval_ms:
                return  # aún dentro del horizonte; el stop protege en el exchange
            self._close(pos.qty, k, reason=f"horizonte de {self.spec.h} velas")
            pos = self._call(lambda: self.ex.position(self.cfg.symbol))
        if pos.side == 0 and target != 0 and not st.halted:
            self._open(target, k)

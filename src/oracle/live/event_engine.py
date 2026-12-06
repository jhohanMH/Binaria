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

    @property
    def key(self) -> str:
        inner = ",".join(f"{k}={v:g}" for k, v in sorted(self.params.items()))
        return f"{self.family}[{inner},h={self.h}]"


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

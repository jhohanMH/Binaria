"""Estado persistente del motor (sobrevive a reinicios) y diario de eventos JSONL."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


@dataclass
class EngineState:
    last_bar_open_ms: int = 0
    prev_target: int = 0
    position_side: int = 0
    position_qty: str = "0"
    entry_price: float = 0.0
    entry_ms: int = 0
    stop_price: str = ""
    stop_client_id: str = ""
    entry_client_id: str = ""
    day: str = ""
    day_realized_usdt: float = 0.0
    total_realized_usdt: float = 0.0
    total_fees_usdt: float = 0.0
    total_funding_usdt: float = 0.0
    peak_equity_usdt: float = 0.0
    max_drawdown_usdt: float = 0.0
    consecutive_losses: int = 0
    api_error_streak: int = 0
    halted: bool = False
    halt_reason: str = ""
    last_signal: dict[str, Any] = field(default_factory=dict)
    last_heartbeat_ms: int = 0
    clock_drift_ms: int = 0
    last_balance_usdt: float = 0.0
    trades: list[dict[str, Any]] = field(default_factory=list)


class StateStore:
    """JSON con escritura atómica (archivo temporal + rename)."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> EngineState:
        if not self.path.exists():
            return EngineState()
        d = json.loads(self.path.read_text(encoding="utf-8"))
        known = {f.name for f in fields(EngineState)}
        return EngineState(**{k: v for k, v in d.items() if k in known})

    def save(self, s: EngineState) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(s), indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)


class Journal:
    """Diario de eventos (señales, órdenes, ejecuciones, errores) en JSONL, solo de anexado."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, event: str, **fields: Any) -> None:
        rec = {"ts": datetime.now(UTC).isoformat(), "event": event, **fields}
        with self.path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")

    def tail(self, n: int = 200) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()[-n:]
        return [json.loads(x) for x in lines if x.strip()]

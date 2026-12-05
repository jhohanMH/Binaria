"""Protección de la prueba final reservada (holdout).

El conjunto de prueba final se fija ANTES de analizar los datos (``config/settings.yaml``).
Cualquier lectura de datos que se solape con esa ventana:

* falla por defecto (``mode="forbid"``);
* puede recortarse explícitamente (``mode="exclude"``), devolviendo solo filas fuera de la ventana;
* o permitirse (``mode="allow"``) indicando un motivo, que queda registrado de forma permanente
  en ``logs/holdout_access.jsonl``. El historial de accesos forma parte de la auditoría: un
  resultado obtenido tras múltiples accesos al holdout deja de ser una prueba final limpia.

Si un dominio no tiene ventana definida, la investigación sobre él queda bloqueada hasta
definirla (se evita fijar el holdout después de haber mirado los datos).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import polars as pl

from oracle.config import HoldoutWindow
from oracle.domain import Market
from oracle.logging_setup import get_logger

log = get_logger("storage.holdout")

HoldoutMode = Literal["forbid", "exclude", "allow"]


class HoldoutAccessError(PermissionError):
    """Acceso no autorizado a la ventana de prueba final reservada."""


class HoldoutUndefinedError(PermissionError):
    """El dominio no tiene ventana de holdout definida: no se permite investigación todavía."""


@dataclass(frozen=True)
class HoldoutPolicy:
    windows: dict[Market, HoldoutWindow | None]
    audit_log: Path

    def window(self, market: Market) -> HoldoutWindow:
        w = self.windows.get(market)
        if w is None:
            raise HoldoutUndefinedError(
                f"el dominio {market.value} no tiene holdout definido; fíjelo en settings.yaml "
                "antes de cualquier análisis"
            )
        return w

    def overlaps(self, market: Market, start: datetime, end: datetime) -> bool:
        """``start``/``end`` son el primer y último instante (inclusive) de los datos."""
        w = self.window(market)
        return start < w.end and end >= w.start

    def apply(
        self,
        df: pl.DataFrame,
        *,
        market: Market,
        ts_col: str,
        mode: HoldoutMode,
        dataset_id: str,
        reason: str | None = None,
    ) -> pl.DataFrame:
        if df.height == 0:
            return df
        start = df.get_column(ts_col).min()
        end = df.get_column(ts_col).max()
        assert isinstance(start, datetime) and isinstance(end, datetime)
        if not self.overlaps(market, start, end):
            return df
        w = self.window(market)
        if mode == "forbid":
            raise HoldoutAccessError(
                f"{dataset_id} se solapa con el holdout {market.value} [{w.start}, {w.end}); "
                "use mode='exclude' para recortarlo o mode='allow' con un motivo registrado"
            )
        if mode == "exclude":
            return df.filter((pl.col(ts_col) < w.start) | (pl.col(ts_col) >= w.end))
        if not reason or len(reason.strip()) < 10:
            raise HoldoutAccessError(
                "el acceso al holdout requiere un motivo explícito (>= 10 caracteres)"
            )
        self._audit(market, dataset_id, reason)
        return df

    def _audit(self, market: Market, dataset_id: str, reason: str) -> None:
        self.audit_log.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "ts": datetime.now(UTC).isoformat(),
            "market": market.value,
            "dataset_id": dataset_id,
            "reason": reason,
        }
        with self.audit_log.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        log.warning("holdout_access", extra=entry)

    def access_count(self) -> int:
        if not self.audit_log.exists():
            return 0
        return sum(1 for line in self.audit_log.read_text(encoding="utf-8").splitlines() if line)

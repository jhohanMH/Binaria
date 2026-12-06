"""Protección de ventanas temporales reservadas.

Tipos: holdout histórico, exclusión, prueba prospectiva y sandbox metodológico.

Versión 2 (DEC-014). La versión 1 protegía una única ventana por dominio; ver git d63d0c3.

Reglas:
* Una ventana es *vinculante* según el propósito del acceso:
  - ``purpose="research"`` (desarrollo y evaluación de hipótesis): TODAS las ventanas son
    vinculantes, incluido el sandbox metodológico (datos ya examinados).
  - ``purpose="methodology"`` (calidad de datos, auditorías, experimentos de método): el sandbox
    no es vinculante; holdout, exclusión y prospectiva sí.
* Con datos que se solapan con una ventana vinculante:
  - ``mode="forbid"`` (por defecto) lanza ``HoldoutAccessError``;
  - ``mode="exclude"`` devuelve solo las filas fuera de todas las ventanas vinculantes;
  - ``mode="allow"`` exige nombrar explícitamente CADA ventana tocada y un motivo; cada acceso
    queda registrado con su número de orden en ``logs/holdout_access.jsonl``. A partir del
    segundo acceso, un holdout histórico deja de ser ciego y así se registra.
* Un dominio sin ventanas declaradas (``None``) bloquea toda la investigación sobre él.
* La ingesta de datos dentro de ventanas vinculantes también requiere autorización
  (``check_range``): descargar y evaluar la calidad de esos datos ya es una forma de acceso.

Limitación: es una salvaguarda de proceso. Quien lea los Parquet fuera de este paquete la elude.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import polars as pl

from oracle.config import ProtectedWindow
from oracle.domain import Market, WindowKind
from oracle.logging_setup import get_logger

log = get_logger("storage.holdout")

HoldoutMode = Literal["forbid", "exclude", "allow", "allow_only"]
Purpose = Literal["research", "methodology"]


class HoldoutAccessError(PermissionError):
    """Acceso no autorizado a una ventana protegida."""


class HoldoutUndefinedError(PermissionError):
    """El dominio no tiene ventanas declaradas: no se permite investigación todavía."""


ProtectedWindowError = HoldoutAccessError


@dataclass(frozen=True)
class HoldoutPolicy:
    windows: dict[Market, list[ProtectedWindow] | None]
    audit_log: Path

    # ----------------------------------------------------------------- consulta
    def windows_for(self, market: Market) -> list[ProtectedWindow]:
        w = self.windows.get(market)
        if w is None:
            raise HoldoutUndefinedError(
                f"el dominio {market.value} no tiene ventanas protegidas declaradas; "
                "defínalas en settings.yaml antes de cualquier análisis"
            )
        return list(w)

    def binding(self, market: Market, purpose: Purpose) -> list[ProtectedWindow]:
        ws = self.windows_for(market)
        if purpose == "methodology":
            return [w for w in ws if w.kind is not WindowKind.METHODOLOGY_SANDBOX]
        return ws

    def overlapping(
        self, market: Market, first: datetime, last: datetime, purpose: Purpose
    ) -> list[ProtectedWindow]:
        return [w for w in self.binding(market, purpose) if w.contains_range(first, last)]

    def outside_expr(self, ts_col: str, windows: Sequence[ProtectedWindow]) -> pl.Expr:
        """Expresión booleana: fila fuera de todas las ventanas indicadas."""
        expr = pl.lit(True)
        for w in windows:
            inside = pl.col(ts_col) >= w.start
            if w.end is not None:
                inside = inside & (pl.col(ts_col) < w.end)
            expr = expr & ~inside
        return expr

    def outside_sql(self, ts_col: str, market: Market, purpose: Purpose) -> str:
        parts = []
        for w in self.binding(market, purpose):
            cond = f"{ts_col} >= TIMESTAMPTZ '{w.start.isoformat()}'"
            if w.end is not None:
                cond += f" AND {ts_col} < TIMESTAMPTZ '{w.end.isoformat()}'"
            parts.append(f"NOT ({cond})")
        return " AND ".join(parts) if parts else "TRUE"

    # --------------------------------------------------------------- aplicación
    def apply(
        self,
        df: pl.DataFrame,
        *,
        market: Market,
        ts_col: str,
        mode: HoldoutMode,
        dataset_id: str,
        reason: str | None = None,
        purpose: Purpose = "research",
        allow_windows: Sequence[str] = (),
    ) -> pl.DataFrame:
        binding = self.binding(market, purpose)  # lanza si el dominio no tiene ventanas
        if df.height == 0:
            return df
        first, last = df.get_column(ts_col).min(), df.get_column(ts_col).max()
        assert isinstance(first, datetime) and isinstance(last, datetime)
        hits = [w for w in binding if w.contains_range(first, last)]
        if not hits:
            return df
        names = [w.name for w in hits]
        if mode == "forbid":
            raise HoldoutAccessError(
                f"{dataset_id} se solapa con ventanas protegidas {names} (propósito {purpose}); "
                "use mode='exclude' para recortarlas o mode='allow' nombrando cada ventana"
            )
        if mode == "exclude":
            return df.filter(self.outside_expr(ts_col, hits))
        if mode == "allow_only":
            # Mínimo privilegio: se abren SOLO las ventanas nombradas (con motivo y auditoría) y el
            # resto de ventanas protegidas que toca el conjunto se recortan como en "exclude".
            named = [w for w in hits if w.name in allow_windows]
            others = [w for w in hits if w.name not in allow_windows]
            if not named:
                return df.filter(self.outside_expr(ts_col, others))
            self._authorize(named, allow_windows, reason)
            for w in named:
                rows = df.filter(~self.outside_expr(ts_col, [w])).height
                self._audit(
                    market=market,
                    w=w,
                    target=dataset_id,
                    reason=reason or "",
                    purpose=purpose,
                    rows=rows,
                )
            return df.filter(self.outside_expr(ts_col, others)) if others else df
        self._authorize(hits, allow_windows, reason)
        for w in hits:
            rows = df.filter(~self.outside_expr(ts_col, [w])).height
            self._audit(
                market=market,
                w=w,
                target=dataset_id,
                reason=reason or "",
                purpose=purpose,
                rows=rows,
            )
        return df

    def check_range(
        self,
        market: Market,
        first: datetime,
        last: datetime,
        *,
        context: str,
        reason: str | None = None,
        allow_windows: Sequence[str] = (),
    ) -> list[ProtectedWindow]:
        """Para operaciones sin DataFrame (descarga/ingesta). Propósito: metodología."""
        hits = self.overlapping(market, first, last, "methodology")
        if not hits:
            return []
        if not allow_windows:
            raise HoldoutAccessError(
                f"{context}: el rango [{first}, {last}] toca ventanas protegidas "
                f"{[w.name for w in hits]}; la ingesta requiere autorización explícita"
            )
        self._authorize(hits, allow_windows, reason)
        for w in hits:
            self._audit(
                market=market,
                w=w,
                target=context,
                reason=reason or "",
                purpose="ingestion",
                rows=None,
            )
        return hits

    @staticmethod
    def _authorize(
        hits: Sequence[ProtectedWindow], allow: Sequence[str], reason: str | None
    ) -> None:
        missing = [w.name for w in hits if w.name not in allow]
        if missing:
            raise HoldoutAccessError(
                f"faltan autorizaciones explícitas para las ventanas {missing}"
            )
        if not reason or len(reason.strip()) < 10:
            raise HoldoutAccessError(
                "el acceso a una ventana protegida requiere un motivo (>= 10 caracteres)"
            )

    # ---------------------------------------------------------------- auditoría
    def _audit(
        self,
        *,
        market: Market,
        w: ProtectedWindow,
        target: str,
        reason: str,
        purpose: str,
        rows: int | None,
    ) -> None:
        number = self.access_count(w.name) + 1
        entry = {
            "ts": datetime.now(UTC).isoformat(),
            "market": market.value,
            "window": w.name,
            "kind": w.kind.value,
            "target": target,
            "purpose": purpose,
            "rows_in_window": rows,
            "access_number": number,
            "reason": reason,
            "blind_status": (
                "BLIND_FIRST_ACCESS"
                if w.kind is WindowKind.HISTORICAL_BLIND_HOLDOUT and number == 1
                else "NO_LONGER_BLIND"
                if w.kind is WindowKind.HISTORICAL_BLIND_HOLDOUT
                else None
            ),
        }
        self.audit_log.parent.mkdir(parents=True, exist_ok=True)
        with self.audit_log.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        log.warning("protected_window_access", extra=entry)

    def accesses(self) -> list[dict[str, object]]:
        if not self.audit_log.exists():
            return []
        return [json.loads(x) for x in self.audit_log.read_text(encoding="utf-8").splitlines() if x]

    def access_count(self, window: str | None = None) -> int:
        return sum(1 for a in self.accesses() if window is None or a.get("window") == window)

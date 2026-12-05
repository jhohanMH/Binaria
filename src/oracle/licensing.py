"""Registro de licencias de fuentes de datos y puerta de usos permitidos.

Regla: **denegar por defecto**. Un dataset solo puede usarse para un fin si la licencia de su
fuente está registrada (versión, fecha, hash del texto) y ese uso figura como permitido.
En esta versión ningún registro puede permitir ``LIVE_EXECUTION``.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from oracle.domain import UseCase


class LicenseError(PermissionError):
    """Uso no permitido o fuente sin licencia registrada."""


class LicenseTerms(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    title: str
    url: str
    last_updated: date | None
    retrieved_at: datetime
    sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    license: str
    scope: str = Field(min_length=20)
    permitted_uses: list[UseCase]
    prohibited_uses: list[UseCase]
    conditions: list[str] = Field(default_factory=list)
    verification_notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _coherent(self) -> LicenseTerms:
        both = set(self.permitted_uses) & set(self.prohibited_uses)
        if both:
            raise ValueError(f"usos a la vez permitidos y prohibidos: {sorted(both)}")
        if UseCase.LIVE_EXECUTION in self.permitted_uses:
            raise ValueError("ninguna licencia puede habilitar ejecución en vivo en esta versión")
        return self


class LicenseRegistry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sources: dict[str, LicenseTerms]

    @classmethod
    def load(cls, path: Path) -> LicenseRegistry:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        return cls.model_validate(data)

    def terms(self, source: str) -> LicenseTerms:
        if source not in self.sources:
            raise LicenseError(f"la fuente {source!r} no tiene licencia registrada: uso denegado")
        return self.sources[source]

    def check(self, source: str, use: UseCase) -> LicenseTerms:
        t = self.terms(source)
        if use not in t.permitted_uses:
            raise LicenseError(
                f"uso {use.value} no permitido para {source!r} ({t.license}); "
                f"permitidos: {[u.value for u in t.permitted_uses]}"
            )
        return t

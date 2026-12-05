"""Carga y validación estricta de la configuración YAML.

Principios:
* Claves desconocidas => error (``extra="forbid"``). Así, un parámetro inventado o mal escrito
  (por ejemplo ``martingale_multiplier``) no se ignora en silencio.
* La ejecución con dinero real no existe en esta versión: ``live_trading_enabled: true`` falla.
* Cada activo pertenece a un único dominio de mercado (REAL u OTC).
"""

from __future__ import annotations

from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from oracle.domain import (
    Market,
    PriceType,
    QualityStatus,
    VerificationStatus,
    VolumeType,
    WindowKind,
)
from oracle.licensing import LicenseRegistry


class ConfigError(ValueError):
    """Configuración inválida o insegura."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# --------------------------------------------------------------------------- settings.yaml
class Paths(_Strict):
    data_dir: Path
    knowledge_dir: Path
    logs_dir: Path


class LoggingCfg(_Strict):
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"


def _require_utc(v: datetime, what: str) -> datetime:
    if v.tzinfo is None or v.utcoffset() != UTC.utcoffset(None):
        raise ValueError(f"{what} debe estar en UTC explícito (sufijo Z)")
    return v


class ProtectedWindow(_Strict):
    """Ventana temporal protegida [start, end). ``end = None`` significa abierta."""

    name: str = Field(pattern=r"^[A-Z0-9_]+$")
    kind: WindowKind
    start: datetime
    end: datetime | None
    registered_at: datetime
    rationale: str = Field(min_length=20)
    evidence: list[str] = Field(default_factory=list)

    @field_validator("start", "end", "registered_at")
    @classmethod
    def _utc(cls, v: datetime | None) -> datetime | None:
        return None if v is None else _require_utc(v, "los límites de la ventana")

    @model_validator(mode="after")
    def _consistent(self) -> ProtectedWindow:
        if self.end is not None and not self.start < self.end:
            raise ValueError(f"{self.name}: start debe ser anterior a end")
        if self.end is None and self.kind is not WindowKind.PROSPECTIVE_TEST:
            raise ValueError(f"{self.name}: solo una ventana PROSPECTIVE_TEST puede ser abierta")
        if self.kind is WindowKind.PROSPECTIVE_TEST and not self.registered_at < self.start:
            raise ValueError(
                f"{self.name}: una prueba prospectiva debe registrarse antes de su primer dato"
            )
        return self

    def contains_range(self, first: datetime, last: datetime) -> bool:
        """¿Se solapa con datos cuyo primer y último instante (inclusive) son first/last?"""
        return last >= self.start and (self.end is None or first < self.end)


def _check_windows(windows: list[ProtectedWindow]) -> None:
    names = [w.name for w in windows]
    if len(set(names)) != len(names):
        raise ValueError(f"nombres de ventana repetidos: {names}")
    ordered = sorted(windows, key=lambda w: w.start)
    for a, b in pairwise(ordered):
        if a.end is None or a.end > b.start:
            raise ValueError(f"las ventanas {a.name} y {b.name} se solapan")


class NetworkCfg(_Strict):
    user_agent: str
    min_seconds_between_requests: float = Field(ge=0.5)
    timeout_seconds: float = Field(gt=0)
    max_retries: int = Field(ge=0, le=10)


class Settings(_Strict):
    project: Literal["ORACLE"]
    timezone: Literal["UTC"]
    random_seed: int
    paths: Paths
    logging: LoggingCfg
    protected_windows: dict[Market, list[ProtectedWindow] | None]
    network: NetworkCfg

    @field_validator("protected_windows")
    @classmethod
    def _both_domains(
        cls, v: dict[Market, list[ProtectedWindow] | None]
    ) -> dict[Market, list[ProtectedWindow] | None]:
        missing = set(Market) - set(v)
        if missing:
            raise ValueError(
                f"protected_windows debe declarar ambos dominios; faltan {sorted(missing)}"
            )
        for windows in v.values():
            if windows:
                _check_windows(windows)
        return v


# --------------------------------------------------------------------------- markets.yaml
class AssetCfg(_Strict):
    asset: str = Field(pattern=r"^[A-Z0-9_]+$")
    display: str
    source: str | None
    venue: str | None
    price_type: PriceType
    volume_type: VolumeType
    price_decimals: int = Field(ge=0, le=10)
    verification: VerificationStatus
    license: str | None

    @model_validator(mode="after")
    def _verified_needs_source(self) -> AssetCfg:
        if self.verification is VerificationStatus.VERIFIED and (
            not self.source or not self.license
        ):
            raise ValueError(f"{self.asset}: una fuente VERIFIED debe declarar source y license")
        return self


class MarketsCfg(_Strict):
    REAL: list[AssetCfg]
    OTC: list[AssetCfg]

    @model_validator(mode="after")
    def _domain_rules(self) -> MarketsCfg:
        real = {a.asset for a in self.REAL}
        otc = {a.asset for a in self.OTC}
        overlap = real & otc
        if overlap:
            raise ValueError(f"un activo no puede pertenecer a ambos dominios: {sorted(overlap)}")
        for a in self.OTC:
            if not a.asset.endswith("_OTC"):
                raise ValueError(f"activo OTC sin sufijo _OTC (riesgo de confusión): {a.asset}")
            if a.price_type is not PriceType.PLATFORM_QUOTE:
                raise ValueError(f"{a.asset}: un activo OTC solo admite price_type PLATFORM_QUOTE")
        for a in self.REAL:
            if a.asset.endswith("_OTC") or a.price_type is PriceType.PLATFORM_QUOTE:
                raise ValueError(f"{a.asset}: activo con semántica OTC declarado en REAL")
        return self

    def get(self, market: Market, asset: str) -> AssetCfg:
        for a in getattr(self, market.value):
            if a.asset == asset:
                return a  # type: ignore[no-any-return]
        raise ConfigError(f"activo {asset!r} no declarado en el dominio {market.value}")


# ------------------------------------------------------------------------ expirations.yaml
class ExpirationsCfg(_Strict):
    horizons_seconds: list[int]
    decision_to_entry_latency_seconds: float = Field(ge=0)
    max_staleness_seconds: dict[int, float]

    @model_validator(mode="after")
    def _consistent(self) -> ExpirationsCfg:
        if not self.horizons_seconds or any(h <= 0 for h in self.horizons_seconds):
            raise ValueError("los horizontes deben ser enteros positivos")
        if len(set(self.horizons_seconds)) != len(self.horizons_seconds):
            raise ValueError("horizontes duplicados")
        missing = set(self.horizons_seconds) - set(self.max_staleness_seconds)
        if missing:
            raise ValueError(f"falta max_staleness_seconds para los horizontes {sorted(missing)}")
        for h, s in self.max_staleness_seconds.items():
            if not 0 < s < h:
                raise ValueError(f"staleness {s}s para horizonte {h}s debe estar en (0, horizonte)")
        return self


# ------------------------------------------------------------------------------- risk.yaml
class RiskCfg(_Strict):
    live_trading_enabled: bool
    stake_policy: Literal["FIXED_UNIT", "FIXED_FRACTION"]
    stake_units: float = Field(gt=0)
    max_daily_loss_units: float = Field(gt=0)
    max_open_positions: int = Field(ge=1)
    max_consecutive_losses_halt: int = Field(ge=1)
    min_payout_net: float = Field(gt=0, le=1.5)
    halt_on_data_quality: list[QualityStatus]

    @field_validator("live_trading_enabled")
    @classmethod
    def _no_live(cls, v: bool) -> bool:
        if v:
            raise ValueError(
                "la ejecución con dinero real no está implementada ni autorizada en esta versión; "
                "requiere autorización explícita posterior del usuario y "
                "verificaciones regulatorias"
            )
        return v

    @field_validator("halt_on_data_quality")
    @classmethod
    def _fail_always_halts(cls, v: list[QualityStatus]) -> list[QualityStatus]:
        if QualityStatus.FAIL not in v:
            raise ValueError("los datos con calidad FAIL siempre deben bloquear la operativa")
        return v


# ----------------------------------------------------------------------------------- todo
class OracleConfig(_Strict):
    root: Path
    settings: Settings
    markets: MarketsCfg
    expirations: ExpirationsCfg
    risk: RiskCfg
    licenses: LicenseRegistry

    @model_validator(mode="after")
    def _verified_sources_are_licensed(self) -> OracleConfig:
        for a in [*self.markets.REAL, *self.markets.OTC]:
            if (
                a.verification is VerificationStatus.VERIFIED
                and a.source not in self.licenses.sources
            ):
                raise ValueError(
                    f"{a.asset}: la fuente {a.source!r} no tiene licencia en licenses.yaml"
                )
        return self

    def path(self, which: Literal["data_dir", "knowledge_dir", "logs_dir"]) -> Path:
        p: Path = getattr(self.settings.paths, which)
        return p if p.is_absolute() else self.root / p


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigError(f"no existe el archivo de configuración {path}")
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ConfigError(f"{path} debe contener un mapeo YAML")
    return data


def load_config(root: Path | str) -> OracleConfig:
    """Carga ``<root>/config/*.yaml`` y valida todo el conjunto.

    Lanza ``ConfigError`` con un mensaje legible si algo es inválido o inseguro.
    """
    root = Path(root).resolve()
    cfg_dir = root / "config"
    try:
        return OracleConfig(
            root=root,
            settings=Settings.model_validate(_read_yaml(cfg_dir / "settings.yaml")),
            markets=MarketsCfg.model_validate(_read_yaml(cfg_dir / "markets.yaml")),
            expirations=ExpirationsCfg.model_validate(_read_yaml(cfg_dir / "expirations.yaml")),
            risk=RiskCfg.model_validate(_read_yaml(cfg_dir / "risk.yaml")),
            licenses=LicenseRegistry.model_validate(_read_yaml(cfg_dir / "licenses.yaml")),
        )
    except ValueError as exc:  # pydantic.ValidationError hereda de ValueError
        if isinstance(exc, ConfigError):
            raise
        raise ConfigError(str(exc)) from exc


def find_project_root(start: Path | None = None) -> Path:
    """Sube directorios hasta encontrar ``config/settings.yaml``."""
    here = (start or Path.cwd()).resolve()
    for candidate in (here, *here.parents):
        if (candidate / "config" / "settings.yaml").is_file():
            return candidate
    raise ConfigError("no se encontró la raíz del proyecto (config/settings.yaml)")


def utc_now() -> datetime:
    return datetime.now(UTC)

"""Vocabulario cerrado del dominio de ORACLE.

Todos los conceptos que deben distinguirse de forma inequívoca (mercado REAL frente a OTC,
tipo de precio, tipo de volumen, resultado contractual...) se representan como enumeraciones
para que un error de tipeo o una mezcla accidental falle de forma explícita.
"""

from __future__ import annotations

from enum import StrEnum


class Market(StrEnum):
    """Dominio de mercado. Nunca se mezclan en un mismo conjunto de datos ni modelo."""

    REAL = "REAL"
    OTC = "OTC"

    @property
    def storage_dir(self) -> str:
        return {"REAL": "real_market", "OTC": "otc"}[self.value]


class PriceType(StrEnum):
    """Qué representa un precio. Un cierre de vela NO es un precio de liquidación."""

    BID = "BID"
    ASK = "ASK"
    MID = "MID"
    LAST_TRADE = "LAST_TRADE"
    REFERENCE = "REFERENCE"
    PLATFORM_QUOTE = "PLATFORM_QUOTE"  # cotización mostrada por una plataforma OTC
    CONTRACT_SETTLEMENT = "CONTRACT_SETTLEMENT"


class VolumeType(StrEnum):
    """Qué representa un volumen. El volumen de ticks de Forex no es volumen negociado."""

    EXCHANGE_TRADED_BASE = "EXCHANGE_TRADED_BASE"  # volumen negociado en un exchange concreto
    TICK_COUNT = "TICK_COUNT"  # número de actualizaciones de cotización de un proveedor
    QUOTED_LIQUIDITY = "QUOTED_LIQUIDITY"  # tamaño cotizado en bid/ask de un proveedor
    NONE = "NONE"


class Direction(StrEnum):
    CALL = "CALL"
    PUT = "PUT"


class Action(StrEnum):
    """Acción del motor de decisión. ABSTAIN es una salida normal y deseable."""

    CALL = "CALL"
    PUT = "PUT"
    ABSTAIN = "ABSTAIN"


class Outcome(StrEnum):
    """Resultado de un contrato binario hipotético evaluado con reglas contractuales."""

    CALL_WIN = "CALL_WIN"  # precio de liquidación > precio de entrada
    PUT_WIN = "PUT_WIN"  # precio de liquidación < precio de entrada
    TIE = "TIE"  # iguales tras el redondeo contractual
    NOT_EVALUABLE = "NOT_EVALUABLE"  # datos insuficientes o defectuosos


class TieRule(StrEnum):
    """Tratamiento contractual de un empate."""

    REFUND = "REFUND"  # se devuelve la inversión
    LOSS = "LOSS"  # el empate se pierde
    UNVERIFIED = "UNVERIFIED"  # regla no comprobada: impide calcular expectativa


class PriceSelectionRule(StrEnum):
    """Cómo se elige la observación que representa el precio en un instante objetivo."""

    LAST_AT_OR_BEFORE = "LAST_AT_OR_BEFORE"  # última observación con ts <= instante
    FIRST_AT_OR_AFTER = "FIRST_AT_OR_AFTER"  # primera observación con ts >= instante


class LabelResolution(StrEnum):
    """Fidelidad con la que una etiqueta reproduce la liquidación del contrato."""

    EXACT_TICK = "EXACT_TICK"  # reconstruida con observaciones individuales (ticks/operaciones)
    APPROXIMATE_BAR = "APPROXIMATE_BAR"  # reconstruida con velas: solo aproximación


class QualityStatus(StrEnum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


class VerificationStatus(StrEnum):
    """Estado de verificación de una fuente o capacidad externa."""

    VERIFIED = "VERIFIED"
    PENDING = "PENDING"
    BLOCKED = "BLOCKED"


class WindowKind(StrEnum):
    """Tipos de ventana temporal protegida (ver DEC-014 y VALIDATION_PROTOCOL)."""

    HISTORICAL_BLIND_HOLDOUT = "HISTORICAL_BLIND_HOLDOUT"  # histórica, reservada antes de verla
    EXCLUSION = "EXCLUSION"  # cuarentena: no se usa ni para desarrollo ni para evaluación
    PROSPECTIVE_TEST = "PROSPECTIVE_TEST"  # datos posteriores al congelamiento del protocolo
    METHODOLOGY_SANDBOX = "METHODOLOGY_SANDBOX"  # ya usada en experimentos metodológicos


class UseCase(StrEnum):
    """Usos de un dataset sujetos a licencia (ver config/licenses.yaml)."""

    METHODOLOGY = "METHODOLOGY"  # experimentos de calidad de datos y método
    HISTORICAL_RESEARCH = "HISTORICAL_RESEARCH"  # investigación y backtesting históricos
    PAPER_TRADING = "PAPER_TRADING"  # predicción prospectiva simulada
    LIVE_EXECUTION = "LIVE_EXECUTION"  # órdenes reales
    SIGNAL_DISTRIBUTION = "SIGNAL_DISTRIBUTION"  # entrega de señales a terceros
    COMMERCIAL_DISTRIBUTION = "COMMERCIAL_DISTRIBUTION"  # venta/licencia de datos o derivados
    MODEL_DISTRIBUTION = "MODEL_DISTRIBUTION"  # distribución de modelos entrenados

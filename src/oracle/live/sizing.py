"""Dimensionamiento para cuentas pequeñas (p. ej., 50 USDT) con riesgo por operación acotado.

Regla (determinista):
1. Riesgo objetivo R = capital × ``risk_frac`` (1 % por defecto). Distancia al stop d (fracción).
2. Nocional deseado N* = R / d, acotado por ``max_notional_frac`` × capital × apalancamiento.
3. Cantidad = redondeo hacia abajo al paso; si su nocional < mínimo del símbolo, se sube al mínimo.
4. Si con esa cantidad el riesgo real (N·d + costes de ida y vuelta) supera ``max_risk_frac`` del
   capital, se ABSTIENE: el capital no es compatible con esa operación.
5. Margen requerido N / apalancamiento ≤ ``max_margin_frac`` del capital disponible; si no, se
   abstiene.
No hay martingala: el tamaño no depende del resultado de operaciones anteriores.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from oracle.live.filters import SymbolFilters


@dataclass(frozen=True)
class SizingRules:
    risk_frac: float = 0.01
    max_risk_frac: float = 0.015
    leverage: int = 1
    max_notional_frac: float = 0.5  # nunca todo el capital en una sola posición
    max_margin_frac: float = 0.5
    taker_fee: float = 0.0005


@dataclass(frozen=True)
class SizeDecision:
    qty: Decimal
    notional: float
    risk_usdt: float
    risk_frac: float
    margin_usdt: float
    reason: str  # "OK" o motivo de abstención

    @property
    def ok(self) -> bool:
        return self.reason == "OK" and self.qty > 0


def size_position(
    capital: float, price: float, stop_dist: float, filters: SymbolFilters, rules: SizingRules
) -> SizeDecision:
    if capital <= 0 or price <= 0 or not (0 < stop_dist < 0.5):
        return SizeDecision(Decimal(0), 0.0, 0.0, 0.0, 0.0, "entrada inválida")
    p = Decimal(str(price))
    target_notional = capital * rules.risk_frac / stop_dist
    cap = capital * rules.max_notional_frac * rules.leverage
    notional = min(target_notional, cap)
    qty = filters.floor_qty(notional / price)
    if qty * p < filters.min_notional or qty < filters.market_min_qty:
        qty = max(filters.ceil_qty_for_notional(filters.min_notional, p), filters.market_min_qty)
    n = float(qty * p)
    risk = n * stop_dist + 2 * n * rules.taker_fee
    margin = n / rules.leverage
    if n > cap + 1e-9:
        return SizeDecision(
            qty,
            n,
            risk,
            risk / capital,
            margin,
            "el mínimo del símbolo supera el nocional máximo permitido",
        )
    if risk / capital > rules.max_risk_frac:
        need = risk / rules.max_risk_frac
        return SizeDecision(
            qty,
            n,
            risk,
            risk / capital,
            margin,
            f"riesgo {risk / capital:.2%} > máximo; capital necesario ≥ {need:.2f} USDT",
        )
    if margin > capital * rules.max_margin_frac:
        return SizeDecision(qty, n, risk, risk / capital, margin, "margen requerido excesivo")
    return SizeDecision(qty, n, risk, risk / capital, margin, "OK")


def minimum_capital(
    price: float, stop_dist: float, filters: SymbolFilters, rules: SizingRules
) -> float:
    """Capital mínimo para que la operación de tamaño mínimo respete ``risk_frac`` exactamente."""
    p = Decimal(str(price))
    qty = max(filters.ceil_qty_for_notional(filters.min_notional, p), filters.market_min_qty)
    n = float(qty * p)
    risk = n * stop_dist + 2 * n * rules.taker_fee
    return max(risk / rules.risk_frac, n / (rules.max_notional_frac * rules.leverage))

"""Motor de capital multiactivo (Misión 007): cantidades redondeadas, abstención y capital mínimo.

Funciones puras (sin red ni estado) para una cartera de perpetuos USDⓈ-M a 1× (margen aislado, modo
unidireccional) con exposición bruta Σ|w| ≤ 1× del capital. Reutilizan ``oracle.live.filters``
(filtros y redondeos exactos con ``Decimal``) y ``oracle.live.sizing``: cada posición se
dimensiona con ``size_position`` usando como nocional máximo el presupuesto de su peso objetivo, y
los capitales mínimos por riesgo salen de ``minimum_capital``.

Reglas por posición (peso con signo ``w``, fracción del capital ``C``; largo > 0, corto < 0;
distancia al stop protector ``d``, fracción del precio):
1. Presupuesto de nocional ``|w|·C``. Tope de riesgo ``C·risk_frac/d`` (1 % del capital hasta el
   stop, con la convención de ``size_position``: las comisiones de ida y vuelta se suman después al
   riesgo comunicado). Nocional objetivo = el menor de los dos.
2. Cantidad = redondeo HACIA ABAJO al paso de ``MARKET_LOT_SIZE`` (rebalanceo con órdenes a
   mercado y comisión taker). Nunca se redondea por encima del peso objetivo: la exposición bruta
   conseguida no supera la objetivo.
3. Si esa cantidad no llega a la orden mínima del símbolo (``MIN_NOTIONAL`` y ``minQty``), se usa la
   orden mínima solo si cabe en ``|w|·C`` y su riesgo ``N·d + 2·N·comisión`` no supera
   ``max_risk_frac`` (techo duro del 1,5 %). Si no, la posición se ABSTIENE (peso conseguido 0).
4. Margen a 1× = N; coste de ida y vuelta = 2·N·(comisión taker + deslizamiento por lado opcional).

Comisiones por defecto: VIP 0 sin descuento BNB (taker 0,05 %, maker 0,02 %), iguales a las que
devolvió la consulta de solo lectura de la cuenta conectada (``M007_production_specs.json``).
El precio de referencia debe ser el de marca actual: una orden justo en el mínimo puede rechazarse
(-4164) si el precio baja antes de enviarla; el motor de ejecución vuelve a validar cada orden.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from decimal import Decimal
from enum import StrEnum
from typing import Any

from oracle.live.filters import SymbolFilters
from oracle.live.sizing import SizingRules, minimum_capital, size_position

TAKER_FEE_VIP0 = 0.0005
MAKER_FEE_VIP0 = 0.0002
DEFAULT_CAPITALS: tuple[float, ...] = (
    50.0,
    100.0,
    150.0,
    200.0,
    250.0,
    300.0,
    500.0,
    750.0,
    1000.0,
)
_TOL = 1e-9  # misma tolerancia absoluta (USDT) que ``size_position`` al comparar nocionales


class Outcome(StrEnum):
    """Resultado de dimensionar una posición objetivo."""

    OK = "OK"
    OK_MIN_ORDER = "OK_MIN_ORDER"  # orden mínima forzada: riesgo > objetivo y ≤ techo
    NO_POSITION = "NO_POSITION"  # peso objetivo nulo
    ABSTAIN_MIN_NOTIONAL = "ABSTAIN_MIN_NOTIONAL"  # la orden mínima no cabe en |w|·C
    ABSTAIN_RISK_CEILING = "ABSTAIN_RISK_CEILING"  # la orden mínima arriesga más que el techo
    ABSTAIN_NOT_TRADING = "ABSTAIN_NOT_TRADING"  # símbolo fuera de TRADING
    ABSTAIN_INVALID = "ABSTAIN_INVALID"  # precio o distancia al stop no válidos

    @property
    def is_open(self) -> bool:
        return self in (Outcome.OK, Outcome.OK_MIN_ORDER)

    @property
    def is_abstention(self) -> bool:
        return self.value.startswith("ABSTAIN")


@dataclass(frozen=True)
class PositionPlan:
    symbol: str
    target_weight: float  # con signo
    price: float
    stop_dist: float
    qty: Decimal  # sin signo; múltiplo del paso de mercado
    side: int  # +1 largo, -1 corto, 0 sin posición
    notional: float  # sin signo
    achieved_weight: float  # con signo
    min_order_notional: float  # nocional de la orden mínima válida al precio dado
    risk_usdt: float  # pérdida hasta el stop con comisiones de ida y vuelta
    risk_frac: float  # risk_usdt / capital
    margin_usdt: float
    round_trip_cost_usdt: float
    outcome: Outcome
    detail: str = ""

    @property
    def is_open(self) -> bool:
        return self.outcome.is_open


@dataclass(frozen=True)
class CapitalRow:
    """Resumen de una cartera dimensionada con un capital dado (una fila de ``capital_table``)."""

    capital: float
    n_target: int
    n_open: int
    n_min_order: int
    abstained: dict[str, str]
    gross_target: float
    gross_achieved: float
    net_target: float
    net_achieved: float
    weight_error_l1: float
    tracking_error_l2: float
    max_risk_frac: float
    total_risk_usdt: float
    total_margin_usdt: float
    entry_fee_usdt: float
    margin_ok: bool
    round_trip_cost_usdt: float
    round_trip_cost_bps: float  # sobre el capital

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PortfolioPlan:
    capital: float
    positions: tuple[PositionPlan, ...]
    rules: SizingRules

    @property
    def target_weights(self) -> dict[str, float]:
        return {p.symbol: p.target_weight for p in self.positions}

    @property
    def achieved_weights(self) -> dict[str, float]:
        return {p.symbol: p.achieved_weight for p in self.positions}

    @property
    def open_positions(self) -> tuple[PositionPlan, ...]:
        return tuple(p for p in self.positions if p.is_open)

    @property
    def abstained(self) -> dict[str, str]:
        return {p.symbol: p.outcome.value for p in self.positions if p.outcome.is_abstention}

    @property
    def gross_achieved(self) -> float:
        return sum(abs(p.achieved_weight) for p in self.positions)

    @property
    def weight_error_l1(self) -> float:
        return sum(abs(p.achieved_weight - p.target_weight) for p in self.positions)

    @property
    def tracking_error_l2(self) -> float:
        return tracking_error(self.target_weights, self.achieved_weights)

    @property
    def total_risk_usdt(self) -> float:
        return sum(p.risk_usdt for p in self.positions)

    @property
    def max_risk_frac(self) -> float:
        return max((p.risk_frac for p in self.positions), default=0.0)

    @property
    def total_margin_usdt(self) -> float:
        return sum(p.margin_usdt for p in self.positions)

    @property
    def entry_fee_usdt(self) -> float:
        return sum(p.notional for p in self.positions) * self.rules.taker_fee

    @property
    def round_trip_cost_usdt(self) -> float:
        return sum(p.round_trip_cost_usdt for p in self.positions)

    @property
    def margin_ok(self) -> bool:
        """El margen a 1× más las comisiones de entrada caben en el capital."""
        return self.total_margin_usdt + self.entry_fee_usdt <= self.capital + _TOL

    def summary(self) -> CapitalRow:
        return CapitalRow(
            capital=self.capital,
            n_target=sum(p.target_weight != 0 for p in self.positions),
            n_open=len(self.open_positions),
            n_min_order=sum(p.outcome is Outcome.OK_MIN_ORDER for p in self.positions),
            abstained=self.abstained,
            gross_target=sum(abs(p.target_weight) for p in self.positions),
            gross_achieved=self.gross_achieved,
            net_target=sum(p.target_weight for p in self.positions),
            net_achieved=sum(p.achieved_weight for p in self.positions),
            weight_error_l1=self.weight_error_l1,
            tracking_error_l2=self.tracking_error_l2,
            max_risk_frac=self.max_risk_frac,
            total_risk_usdt=self.total_risk_usdt,
            total_margin_usdt=self.total_margin_usdt,
            entry_fee_usdt=self.entry_fee_usdt,
            margin_ok=self.margin_ok,
            round_trip_cost_usdt=self.round_trip_cost_usdt,
            round_trip_cost_bps=self.round_trip_cost_usdt / self.capital * 1e4,
        )


@dataclass(frozen=True)
class CapitalRequirement:
    """Capital mínimo de una cartera: máximo de los mínimos por símbolo (``inf`` si alguno nunca
    es factible, p. ej. un símbolo fuera de TRADING) y el símbolo que lo fija."""

    capital: float
    binding_symbol: str | None
    per_symbol: dict[str, float]


# ----------------------------------------------------------------------------- órdenes mínimas
def min_order_qty(filters: SymbolFilters, price: float | Decimal) -> Decimal:
    """Menor cantidad válida para una orden a mercado: múltiplo del paso, ≥ ``minQty`` y con
    nocional ≥ ``MIN_NOTIONAL`` al precio dado."""
    p = Decimal(str(price))
    return max(filters.ceil_qty_for_notional(filters.min_notional, p), filters.market_min_qty)


def min_order_notional(filters: SymbolFilters, price: float | Decimal) -> float:
    return float(min_order_qty(filters, price) * Decimal(str(price)))


# ----------------------------------------------------------------------------- métricas
def tracking_error(
    target: Mapping[str, float],
    achieved: Mapping[str, float],
    cov: Mapping[str, Mapping[str, float]] | None = None,
) -> float:
    """Error de seguimiento de los pesos conseguidos frente a los objetivo.

    Sin ``cov``: norma euclídea de las diferencias de peso (fracción del capital). Con ``cov``
    (covarianza de rendimientos por par de símbolos): volatilidad ex ante ``sqrt(Δwᵀ Σ Δw)`` en la
    misma unidad temporal que ``cov``; exige las entradas de los símbolos con Δw ≠ 0.
    """
    keys = list(dict.fromkeys([*target, *achieved]))
    dw = {k: achieved.get(k, 0.0) - target.get(k, 0.0) for k in keys}
    if cov is None:
        return math.sqrt(sum(x * x for x in dw.values()))
    active = [k for k in keys if dw[k] != 0.0]
    var = sum(dw[i] * dw[j] * cov[i][j] for i in active for j in active)
    return math.sqrt(max(var, 0.0))


# ----------------------------------------------------------------------------- dimensionamiento
def _require[T](table: Mapping[str, T], symbol: str, what: str) -> T:
    try:
        return table[symbol]
    except KeyError:
        raise ValueError(f"falta {what} para {symbol}") from None


def _check_rules(rules: SizingRules) -> None:
    if rules.leverage < 1:
        raise ValueError(f"apalancamiento no válido: {rules.leverage}")
    if not 0 < rules.risk_frac <= rules.max_risk_frac:
        raise ValueError("se requiere 0 < risk_frac ≤ max_risk_frac")


def _closed(
    *,
    symbol: str,
    weight: float,
    price: float,
    stop: float,
    n_min: float,
    outcome: Outcome,
    why: str,
) -> PositionPlan:
    return PositionPlan(
        symbol=symbol,
        target_weight=weight,
        price=price,
        stop_dist=stop,
        qty=Decimal(0),
        side=0,
        notional=0.0,
        achieved_weight=0.0,
        min_order_notional=n_min,
        risk_usdt=0.0,
        risk_frac=0.0,
        margin_usdt=0.0,
        round_trip_cost_usdt=0.0,
        outcome=outcome,
        detail=why,
    )


def _plan_position(
    *,
    capital: float,
    symbol: str,
    weight: float,
    price: float,
    stop: float,
    filters: SymbolFilters,
    rules: SizingRules,
    slippage: float,
) -> PositionPlan:
    side = (weight > 0) - (weight < 0)
    valid = math.isfinite(price) and price > 0 and 0 < stop < 0.5
    n_min = min_order_notional(filters, price) if valid else math.nan
    base: dict[str, Any] = {"symbol": symbol, "weight": weight, "price": price, "stop": stop}
    if filters.status != "TRADING":
        return _closed(**base, n_min=n_min, outcome=Outcome.ABSTAIN_NOT_TRADING, why=filters.status)
    if not valid:
        why = "precio o distancia al stop no válidos"
        return _closed(**base, n_min=n_min, outcome=Outcome.ABSTAIN_INVALID, why=why)
    # El presupuesto del peso actúa como «nocional máximo» de ``size_position``; el margen de la
    # cartera se comprueba aparte (``PortfolioPlan.margin_ok``).
    per_position = replace(
        rules, max_notional_frac=abs(weight) / rules.leverage, max_margin_frac=1.0
    )
    dec = size_position(capital, price, stop, filters, per_position)
    if not dec.ok:
        if dec.notional > capital * abs(weight) + _TOL:
            outcome = Outcome.ABSTAIN_MIN_NOTIONAL
        elif dec.risk_frac > rules.max_risk_frac:
            outcome = Outcome.ABSTAIN_RISK_CEILING
        else:
            outcome = Outcome.ABSTAIN_INVALID
        return _closed(**base, n_min=n_min, outcome=outcome, why=dec.reason)
    qty, notional, risk, detail = dec.qty, dec.notional, dec.risk_usdt, ""
    if qty > filters.market_max_qty:  # la orden se rechazaría: se limita al máximo de mercado
        qty = filters.floor_qty(filters.market_max_qty)
        notional = float(qty * Decimal(str(price)))
        risk = notional * stop + 2 * notional * rules.taker_fee
        detail = "limitada por maxQty de MARKET_LOT_SIZE"
    forced = qty == min_order_qty(filters, price) and n_min > capital * rules.risk_frac / stop * (
        1 + _TOL
    )
    return PositionPlan(
        symbol=symbol,
        target_weight=weight,
        price=price,
        stop_dist=stop,
        qty=qty,
        side=side,
        notional=notional,
        achieved_weight=side * notional / capital,
        min_order_notional=n_min,
        risk_usdt=risk,
        risk_frac=risk / capital,
        margin_usdt=notional / rules.leverage,
        round_trip_cost_usdt=2 * notional * (rules.taker_fee + slippage),
        outcome=Outcome.OK_MIN_ORDER if forced else Outcome.OK,
        detail=detail,
    )


def plan_portfolio(
    *,
    capital: float,
    weights: Mapping[str, float],
    prices: Mapping[str, float],
    stops: Mapping[str, float],
    filters: Mapping[str, SymbolFilters],
    rules: SizingRules | None = None,
    slippage: Mapping[str, float] | None = None,
    max_gross: float = 1.0,
) -> PortfolioPlan:
    """Dimensiona una cartera objetivo con un capital dado (reglas en el docstring del módulo).

    ``weights``: pesos con signo (fracción del capital), Σ|w| ≤ ``max_gross``. ``prices``: precio
    de referencia (de marca). ``stops``: distancia al stop protector (fracción del precio,
    0 < d < 0,5).
    ``slippage``: deslizamiento por lado opcional (fracción del precio, p. ej. medio diferencial).
    ``rules``: ``SizingRules`` (riesgo objetivo 1 %, techo 1,5 %, 1×, comisión taker 0,05 %); sus
    ``max_notional_frac`` y ``max_margin_frac`` se sustituyen por el presupuesto de cada peso.
    Los datos que faltan para un peso no nulo son un error (``ValueError``), no una abstención.
    """
    r = rules or SizingRules()
    _check_rules(r)
    if not (math.isfinite(capital) and capital > 0):
        raise ValueError(f"capital no válido: {capital}")
    gross = sum(abs(w) for w in weights.values())
    if gross > max_gross + _TOL:
        raise ValueError(f"exposición bruta objetivo {gross:.6f} > {max_gross}")
    slip = slippage or {}
    positions: list[PositionPlan] = []
    for symbol, w in weights.items():
        if w == 0:
            positions.append(
                _closed(
                    symbol=symbol,
                    weight=0.0,
                    price=prices.get(symbol, math.nan),
                    stop=stops.get(symbol, math.nan),
                    n_min=math.nan,
                    outcome=Outcome.NO_POSITION,
                    why="peso objetivo nulo",
                )
            )
            continue
        positions.append(
            _plan_position(
                capital=capital,
                symbol=symbol,
                weight=w,
                price=_require(prices, symbol, "precio"),
                stop=_require(stops, symbol, "distancia al stop"),
                filters=_require(filters, symbol, "filtros"),
                rules=r,
                slippage=slip.get(symbol, 0.0),
            )
        )
    return PortfolioPlan(capital=capital, positions=tuple(positions), rules=r)


# ----------------------------------------------------------------------------- capital mínimo
def _requirement(per: dict[str, float]) -> CapitalRequirement:
    if not per:
        return CapitalRequirement(capital=0.0, binding_symbol=None, per_symbol=per)
    binding = max(per, key=per.__getitem__)
    return CapitalRequirement(capital=per[binding], binding_symbol=binding, per_symbol=per)


def min_technical_capital(
    *,
    weights: Mapping[str, float],
    prices: Mapping[str, float],
    filters: Mapping[str, SymbolFilters],
) -> CapitalRequirement:
    """Menor capital con el que la orden mínima de cada posición objetivo cabe en su peso:
    ``N_min/|w|``. Solo mira los filtros del exchange (paso, ``minQty``, ``MIN_NOTIONAL``)."""
    per: dict[str, float] = {}
    for symbol, w in weights.items():
        if w == 0:
            continue
        f = _require(filters, symbol, "filtros")
        if f.status != "TRADING":
            per[symbol] = math.inf
            continue
        per[symbol] = min_order_notional(f, _require(prices, symbol, "precio")) / abs(w)
    return _requirement(per)


def min_risk_capital(
    *,
    weights: Mapping[str, float],
    prices: Mapping[str, float],
    stops: Mapping[str, float],
    filters: Mapping[str, SymbolFilters],
    rules: SizingRules | None = None,
    level: float | None = None,
) -> CapitalRequirement:
    """Menor capital con el que la orden mínima de cada posición objetivo arriesga como mucho
    ``level`` del capital hasta su stop, comisiones de ida y vuelta incluidas.

    ``level`` es ``rules.risk_frac`` (1 %) por defecto; con ``rules.max_risk_frac`` (1,5 %) da el
    umbral por debajo del cual el motor se abstiene. Usa ``sizing.minimum_capital``, que además
    exige que el capital cubra el margen de esa orden mínima.
    """
    r = rules or SizingRules()
    _check_rules(r)
    lv = r.risk_frac if level is None else level
    if not lv > 0:
        raise ValueError(f"nivel de riesgo no válido: {lv}")
    probe = replace(r, risk_frac=lv, max_notional_frac=1.0)
    per: dict[str, float] = {}
    for symbol, w in weights.items():
        if w == 0:
            continue
        f = _require(filters, symbol, "filtros")
        price = _require(prices, symbol, "precio")
        stop = _require(stops, symbol, "distancia al stop")
        ok = f.status == "TRADING" and math.isfinite(price) and price > 0 and 0 < stop < 0.5
        per[symbol] = minimum_capital(price, stop, f, probe) if ok else math.inf
    return _requirement(per)


def capital_table(
    *,
    weights: Mapping[str, float],
    prices: Mapping[str, float],
    stops: Mapping[str, float],
    filters: Mapping[str, SymbolFilters],
    rules: SizingRules | None = None,
    capitals: Sequence[float] = DEFAULT_CAPITALS,
    slippage: Mapping[str, float] | None = None,
) -> tuple[CapitalRow, ...]:
    """Dimensiona la misma cartera objetivo con cada capital de ``capitals`` (por defecto
    50–1000 USDT) y devuelve una fila resumen por capital."""
    return tuple(
        plan_portfolio(
            capital=c,
            weights=weights,
            prices=prices,
            stops=stops,
            filters=filters,
            rules=rules,
            slippage=slippage,
        ).summary()
        for c in capitals
    )


# ----------------------------------------------------------------------------- especificaciones
def filters_from_specs(
    specs: Mapping[str, Any], symbols: Iterable[str] | None = None
) -> dict[str, SymbolFilters]:
    """Construye ``SymbolFilters`` desde ``experiments/results/M007_production_specs.json`` (clave
    ``symbols``), pasando por ``SymbolFilters.from_exchange_info`` para no duplicar el análisis."""
    table: Mapping[str, Any] = specs["symbols"]
    out: dict[str, SymbolFilters] = {}
    for symbol in table if symbols is None else symbols:
        e = _require(table, symbol, "especificación")
        filters = [
            {"filterType": "PRICE_FILTER", "tickSize": e["tickSize"]},
            {
                "filterType": "LOT_SIZE",
                "stepSize": e["stepSize"],
                "minQty": e["minQty"],
                "maxQty": e["maxQty"],
            },
            {
                "filterType": "MARKET_LOT_SIZE",
                "stepSize": e["marketStepSize"],
                "minQty": e["marketMinQty"],
                "maxQty": e["marketMaxQty"],
            },
            {"filterType": "MIN_NOTIONAL", "notional": e["minNotional"]},
            {
                "filterType": "PERCENT_PRICE",
                "multiplierDown": e["percentPrice"][0],
                "multiplierUp": e["percentPrice"][1],
            },
        ]
        info = {"symbols": [{"symbol": symbol, "status": e["status"], "filters": filters}]}
        out[symbol] = SymbolFilters.from_exchange_info(info, symbol)
    return out

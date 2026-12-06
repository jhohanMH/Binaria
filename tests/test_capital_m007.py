"""Pruebas del motor de capital multiactivo de M007 (``oracle.futures.capital``).

Filtros SINTÉTICOS con los valores de producción que importan (BTC: paso 0,001 y mínimo 50 USDT;
ETH: paso 0,001 y mínimo 20 USDT; altcoins: mínimo 5 USDT). Sin red.
"""

from __future__ import annotations

import json
import math
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from oracle.futures.capital import (
    DEFAULT_CAPITALS,
    Outcome,
    PositionPlan,
    capital_table,
    filters_from_specs,
    min_order_notional,
    min_order_qty,
    min_risk_capital,
    min_technical_capital,
    plan_portfolio,
    tracking_error,
)
from oracle.live.filters import SymbolFilters
from oracle.live.sizing import SizingRules, size_position

SPECS = Path(__file__).resolve().parents[1] / "experiments/results/M007_production_specs.json"
CEILING = SizingRules().max_risk_frac


def flt(
    symbol: str = "ALTUSDT",
    *,
    step: str = "1",
    min_notional: str = "5",
    status: str = "TRADING",
    market_max: str = "1000000000",
) -> SymbolFilters:
    s = Decimal(step)
    return SymbolFilters(
        symbol=symbol,
        tick_size=Decimal("0.0001"),
        step_size=s,
        min_qty=s,
        max_qty=Decimal("1000000000"),
        market_step_size=s,
        market_min_qty=s,
        market_max_qty=Decimal(market_max),
        min_notional=Decimal(min_notional),
        percent_up=Decimal("1.05"),
        percent_down=Decimal("0.95"),
        status=status,
    )


BTC = flt("BTCUSDT", step="0.001", min_notional="50")
ETH = flt("ETHUSDT", step="0.001", min_notional="20")


def plan1(
    capital: float, weight: float, price: float, stop: float, f: SymbolFilters
) -> PositionPlan:
    s = f.symbol
    plan = plan_portfolio(
        capital=capital, weights={s: weight}, prices={s: price}, stops={s: stop}, filters={s: f}
    )
    return plan.positions[0]


# ----------------------------------------------------------------------------- orden mínima
def test_btc_like_min_order_needs_two_steps() -> None:
    assert min_order_qty(BTC, 46_400.0) == Decimal("0.002")  # 0,001 BTC = 46,4 < 50 USDT
    assert min_order_notional(BTC, 46_400.0) == pytest.approx(92.8)
    assert min_order_qty(BTC, 60_000.0) == Decimal("0.001")
    assert min_order_qty(BTC, 25_000.0) == Decimal("0.002")  # exactamente 50 USDT


def test_btc_like_abstains_with_small_capital_and_opens_with_large() -> None:
    small = plan1(100.0, 0.25, 46_400.0, 0.05, BTC)
    assert small.outcome is Outcome.ABSTAIN_MIN_NOTIONAL
    assert small.qty == 0 and small.achieved_weight == 0
    big = plan1(1000.0, 0.25, 46_400.0, 0.05, BTC)  # tope de riesgo 1000·1 %/5 % = 200 USDT
    assert big.outcome is Outcome.OK and big.qty == Decimal("0.004")
    assert big.notional == pytest.approx(185.6)
    assert big.risk_usdt == pytest.approx(185.6 * (0.05 + 2 * 0.0005))


def test_step_rounding_is_floor_and_never_exceeds_weight() -> None:
    pos = plan1(300.0, 0.1, 1437.43, 0.10, ETH)  # 30 USDT = 0,0208706… ETH
    assert pos.qty == Decimal("0.020") and pos.qty % ETH.market_step_size == 0
    assert pos.notional == pytest.approx(28.7486) and pos.notional <= 30.0
    assert pos.achieved_weight == pytest.approx(28.7486 / 300)


def test_min_notional_binding_forced_min_order_and_abstentions() -> None:
    # Mínimo 5 USDT con paso 1 a 2 USDT: la orden mínima es 3 unidades = 6 USDT.
    forced = plan1(100.0, 0.06, 2.0, 0.20, flt())  # tope de riesgo 5 USDT < 6 ≤ presupuesto 6
    assert forced.outcome is Outcome.OK_MIN_ORDER and forced.qty == 3
    assert forced.risk_frac == pytest.approx(6.0 * 0.201 / 100)  # 1,206 %: entre 1 % y 1,5 %
    assert plan1(100.0, 0.05, 2.0, 0.20, flt()).outcome is Outcome.ABSTAIN_MIN_NOTIONAL
    assert plan1(100.0, 0.06, 2.0, 0.30, flt()).outcome is Outcome.ABSTAIN_RISK_CEILING


def test_risk_cap_shrinks_position() -> None:
    pos = plan1(1000.0, 0.5, 100.0, 0.08, flt("AUSDT", step="0.01"))  # tope 125 USDT < 500
    assert pos.outcome is Outcome.OK and pos.notional == pytest.approx(125.0)
    assert pos.achieved_weight == pytest.approx(0.125)
    assert pos.risk_frac == pytest.approx(125 * 0.081 / 1000)


def test_market_max_qty_clamps_order() -> None:
    capped = flt("BTCUSDT", step="0.001", min_notional="50", market_max="0.003")
    pos = plan1(10_000.0, 0.5, 46_400.0, 0.01, capped)
    assert pos.outcome is Outcome.OK and pos.qty == Decimal("0.003") and "maxQty" in pos.detail


@pytest.mark.parametrize(
    ("capital", "price", "stop", "f"),
    [
        (50.0, 1437.43, 0.03, ETH),
        (300.0, 0.1292, 0.08, flt()),
        (1000.0, 46_400.0, 0.04, BTC),
        (100.0, 46_400.0, 0.04, BTC),
    ],
)
def test_single_position_reuses_size_position(
    capital: float, price: float, stop: float, f: SymbolFilters
) -> None:
    """Con w = 0,5 el motor reproduce ``size_position`` con las reglas por defecto."""
    dec = size_position(capital, price, stop, f, SizingRules())
    pos = plan1(capital, 0.5, price, stop, f)
    assert pos.is_open == dec.ok
    assert pos.qty == (dec.qty if dec.ok else 0)


# ----------------------------------------------------------------------------- cartera
def test_portfolio_long_short_margin_and_costs() -> None:
    kw: dict[str, Any] = {
        "prices": {"AUSDT": 100.0, "BUSDT": 50.0},
        "stops": {"AUSDT": 0.02, "BUSDT": 0.02},
        "filters": {"AUSDT": flt("AUSDT", step="0.01"), "BUSDT": flt("BUSDT", step="0.01")},
    }
    plan = plan_portfolio(
        capital=1000.0, weights={"AUSDT": 0.49, "BUSDT": -0.49}, slippage={"BUSDT": 1e-4}, **kw
    )
    a, b = plan.positions
    assert (a.side, b.side) == (1, -1)
    assert a.achieved_weight == pytest.approx(0.49) and b.achieved_weight == pytest.approx(-0.49)
    assert plan.gross_achieved == pytest.approx(0.98) and plan.weight_error_l1 == pytest.approx(0)
    assert plan.total_margin_usdt == pytest.approx(980.0) and plan.margin_ok
    assert plan.round_trip_cost_usdt == pytest.approx(2 * 980 * 0.0005 + 2 * 490 * 1e-4)
    row = plan.summary()
    assert row.round_trip_cost_bps == pytest.approx(plan.round_trip_cost_usdt / 1000 * 1e4)
    full = plan_portfolio(capital=1000.0, weights={"AUSDT": 0.5, "BUSDT": -0.5}, **kw)
    assert full.total_margin_usdt == pytest.approx(1000.0)
    assert not full.margin_ok  # el margen a 1× no deja sitio a la comisión de entrada


def test_not_trading_invalid_inputs_and_gross_limit() -> None:
    assert plan1(500.0, 0.2, 1.0, 0.05, flt(status="SETTLING")).outcome is (
        Outcome.ABSTAIN_NOT_TRADING
    )
    assert plan1(500.0, 0.2, 1.0, 0.0, flt()).outcome is Outcome.ABSTAIN_INVALID
    assert plan1(500.0, 0.2, 0.0, 0.05, flt()).outcome is Outcome.ABSTAIN_INVALID
    assert plan1(500.0, 0.0, 1.0, 0.05, flt()).outcome is Outcome.NO_POSITION
    with pytest.raises(ValueError, match="bruta"):
        plan_portfolio(
            capital=500.0, weights={"A": 0.7, "B": -0.4}, prices={}, stops={}, filters={}
        )
    with pytest.raises(ValueError, match="precio"):
        plan_portfolio(
            capital=500.0,
            weights={"ALTUSDT": 0.2},
            prices={},
            stops={"ALTUSDT": 0.05},
            filters={"ALTUSDT": flt()},
        )


def test_tracking_error_plain_and_with_covariance() -> None:
    target, achieved = {"A": 0.3, "B": -0.2}, {"A": 0.2, "B": -0.1}
    assert tracking_error(target, achieved) == pytest.approx(math.sqrt(0.02))
    cov = {"A": {"A": 0.04, "B": 0.01}, "B": {"A": 0.01, "B": 0.09}}
    # Δw = (−0,1; +0,1): var = 0,01·0,04 + 0,01·0,09 − 2·0,01·0,01 = 0,0011
    assert tracking_error(target, achieved, cov) == pytest.approx(math.sqrt(0.0011))


# ----------------------------------------------------------------------------- capital mínimo
def test_min_technical_and_risk_capital_match_the_planner() -> None:
    kw: dict[str, Any] = {
        "weights": {"BTCUSDT": 0.25, "ETHUSDT": 0.25},
        "prices": {"BTCUSDT": 46_400.0, "ETHUSDT": 1437.43},
        "filters": {"BTCUSDT": BTC, "ETHUSDT": ETH},
    }
    stops = {"BTCUSDT": 0.05, "ETHUSDT": 0.05}
    tech = min_technical_capital(**kw)
    assert tech.binding_symbol == "BTCUSDT" and tech.capital == pytest.approx(92.8 / 0.25)
    assert tech.per_symbol["ETHUSDT"] == pytest.approx(0.014 * 1437.43 / 0.25)
    r1 = min_risk_capital(**kw, stops=stops)
    r15 = min_risk_capital(**kw, stops=stops, level=CEILING)
    assert r1.capital == pytest.approx(92.8 * 0.051 / 0.01)  # 473,28 USDT
    assert r15.capital == pytest.approx(92.8 * 0.051 / 0.015)  # 315,52 USDT

    def btc(capital: float) -> PositionPlan:
        return plan_portfolio(capital=capital, stops=stops, **kw).positions[0]

    assert btc(tech.capital * (1 + 1e-9)).outcome is Outcome.OK_MIN_ORDER  # riesgo 1,28 %
    assert btc(tech.capital * (1 - 1e-6)).outcome is Outcome.ABSTAIN_MIN_NOTIONAL
    at_target = btc(r1.capital * (1 + 1e-9))
    assert at_target.outcome is Outcome.OK and at_target.risk_frac == pytest.approx(0.01)

    # Cuando manda el riesgo (stop amplio y peso grande), el umbral es el del 1,5 %.
    wide: dict[str, Any] = {
        "weights": {"BTCUSDT": 0.5},
        "prices": {"BTCUSDT": 46_400.0},
        "stops": {"BTCUSDT": 0.10},
        "filters": {"BTCUSDT": BTC},
    }
    need = min_risk_capital(**wide, level=CEILING).capital
    assert need == pytest.approx(92.8 * 0.101 / 0.015)
    above = plan_portfolio(capital=need * (1 + 1e-9), **wide).positions[0]
    below = plan_portfolio(capital=need * 0.999, **wide).positions[0]
    assert above.outcome is Outcome.OK_MIN_ORDER and above.risk_frac == pytest.approx(CEILING)
    assert below.outcome is Outcome.ABSTAIN_RISK_CEILING


def test_capital_table_default_capitals_monotone_and_json_ready() -> None:
    kw: dict[str, Any] = {
        "weights": {"BTCUSDT": 0.2, "ETHUSDT": -0.2, "ALTUSDT": 0.15, "AUSDT": -0.15},
        "prices": {"BTCUSDT": 46_400.0, "ETHUSDT": 1437.43, "ALTUSDT": 0.1292, "AUSDT": 61.69},
        "filters": {
            "BTCUSDT": BTC,
            "ETHUSDT": ETH,
            "ALTUSDT": flt(),
            "AUSDT": flt("AUSDT", step="0.01"),
        },
    }
    stops = dict.fromkeys(kw["weights"], 0.06)
    rows = capital_table(**kw, stops=stops)
    assert [r.capital for r in rows] == list(DEFAULT_CAPITALS)
    assert rows[0].abstained == {
        "BTCUSDT": "ABSTAIN_MIN_NOTIONAL",
        "ETHUSDT": "ABSTAIN_MIN_NOTIONAL",
    }
    opens = [r.n_open for r in rows]
    assert opens == sorted(opens) and opens[-1] == 4
    need = max(
        min_technical_capital(**kw).capital,
        min_risk_capital(**kw, stops=stops, level=CEILING).capital,
    )
    assert need == pytest.approx(92.8 / 0.2)  # BTC fija el mínimo: 464 USDT
    for r in rows:
        assert (r.n_open == 4) == (r.capital >= need)
        assert r.gross_achieved <= r.gross_target + 1e-12
        assert r.max_risk_frac <= CEILING + 1e-12
    json.dumps([r.as_dict() for r in rows])


# ----------------------------------------------------------------------------- propiedades
@settings(max_examples=300, deadline=None)
@given(
    capital=st.floats(20, 5000),
    weight=st.floats(-0.5, 0.5).filter(lambda w: abs(w) > 1e-3),
    price=st.floats(1e-3, 1e5),
    stop=st.floats(0.005, 0.3),
    spec=st.sampled_from([("1", "5"), ("0.1", "5"), ("0.01", "20"), ("0.001", "50"), ("1", "100")]),
)
def test_invariants_and_feasibility(
    capital: float, weight: float, price: float, stop: float, spec: tuple[str, str]
) -> None:
    f = flt(step=spec[0], min_notional=spec[1])
    price = float(f"{price:.6g}")  # pocas cifras significativas, como un precio real
    pos = plan1(capital, weight, price, stop, f)
    n_min, budget = min_order_notional(f, price), abs(weight) * capital
    risk_min = n_min * (stop + 2 * SizingRules().taker_fee) / capital
    assume(abs(n_min - budget) > 1e-6 * budget and abs(risk_min - CEILING) > 1e-9)
    assert pos.is_open == (n_min <= budget and risk_min <= CEILING)
    if pos.is_open:
        assert pos.qty % f.market_step_size == 0 and pos.qty >= f.market_min_qty
        assert pos.qty * Decimal(str(price)) >= f.min_notional
        assert pos.notional <= budget + 1e-9 and pos.risk_frac <= CEILING + 1e-12
        assert math.copysign(1.0, pos.achieved_weight) == math.copysign(1.0, weight)
    else:
        assert pos.outcome in (Outcome.ABSTAIN_MIN_NOTIONAL, Outcome.ABSTAIN_RISK_CEILING)
        assert pos.achieved_weight == 0


# ----------------------------------------------------------------------------- especificaciones
def test_filters_from_specs_roundtrip() -> None:
    entry = {
        "status": "TRADING",
        "tickSize": "0.10",
        "stepSize": "0.001",
        "minQty": "0.001",
        "maxQty": "1000",
        "marketStepSize": "0.001",
        "marketMinQty": "0.001",
        "marketMaxQty": "120",
        "minNotional": "50",
        "percentPrice": ["0.9700", "1.0300"],
    }
    f = filters_from_specs({"symbols": {"BTCUSDT": entry}})["BTCUSDT"]
    assert (f.tick_size, f.market_step_size, f.min_notional) == (
        Decimal("0.10"),
        Decimal("0.001"),
        Decimal("50"),
    )
    assert (f.market_max_qty, f.percent_down, f.percent_up) == (
        Decimal("120"),
        Decimal("0.9700"),
        Decimal("1.0300"),
    )


@pytest.mark.skipif(not SPECS.exists(), reason="sin especificaciones de producción M007")
def test_production_specs_build_filters() -> None:
    specs = json.loads(SPECS.read_text(encoding="utf-8"))
    filters = filters_from_specs(specs)
    assert len(filters) == len(specs["symbols"]) and "BTCUSDT" in filters
    for f in filters.values():
        assert f.status == "TRADING" and f.min_notional > 0 and f.market_step_size > 0

"""Pruebas de ORACLE-SR-01 y de su motor de simulación. Datos SINTÉTICOS (nunca de mercado).

Cubren: fórmulas exactas, condiciones CALL/PUT, abstenciones, ventana temporal, invariancia de
prefijo, perturbación del futuro, detección de anticipaciones inyectadas, precios de 1 s
(DEC-027), marcas de tiempo, etiquetas, selección sin solapes, métricas, Holm, régimen causal y
determinismo.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from oracle.features.regime import causal_percentiles, regime_labels
from oracle.schemas import REAL_BARS
from oracle.simulation.bars import minute_bars_from_seconds
from oracle.simulation.engine import TimingSpec, contract_table, select_trades
from oracle.simulation.metrics import CellSpec, classify, holm, max_drawdown, returns, summarize
from oracle.simulation.second_prices import SecondPrices
from oracle.simulation.selection import select_non_overlapping
from oracle.strategies.oracle_sr01 import (
    SR01Config,
    load_sr01_config,
    momentum5_directions,
    simple_reversal_directions,
    sr01_signals,
)
from tests.conftest import PROJECT_ROOT, utc

CFG = load_sr01_config(PROJECT_ROOT / "config" / "strategies" / "oracle_sr01.yaml")
T0 = utc(2023, 3, 1)


def minute_bars(
    closes: list[float],
    lows: list[float] | None = None,
    highs: list[float] | None = None,
    skip: set[int] | None = None,
) -> pl.DataFrame:
    n = len(closes)
    lows = lows or [c - 0.01 for c in closes]
    highs = highs or [c + 0.01 for c in closes]
    rows = [i for i in range(n) if not skip or i not in skip]
    return pl.DataFrame(
        {
            "ts_open": [T0 + timedelta(minutes=i) for i in rows],
            "close": [closes[i] for i in rows],
            "low": [lows[i] for i in rows],
            "high": [highs[i] for i in rows],
        }
    ).with_columns(pl.col("ts_open").cast(pl.Datetime("us", "UTC")))


def shock_series(
    kind: str = "down", recovery_close: float = 99.5, confirm: bool = True
) -> tuple[list[float], list[float], list[float]]:
    """66 velas: ruido alterno ±0,02 %, C_{t−5}=100 y shock de 5 velas; cierre según el caso."""
    closes = [100.0 * (1.0002 if i % 2 else 0.9998) for i in range(61)]  # t−65 … t−5
    closes[-1] = 100.0  # C_{t−5}
    if kind == "down":
        body = [
            99.6,
            99.2,
            99.0,
            (recovery_close - 0.1) if confirm else recovery_close + 0.1,
            recovery_close,
        ]
        lows = [c - 0.01 for c in closes] + [99.5, 99.1, 98.9, 99.0, 99.2]
        highs = [c + 0.01 for c in closes] + [c + 0.05 for c in body]
    else:
        body = [
            100.4,
            100.8,
            101.0,
            (2 * 100 - recovery_close + 0.1) if confirm else 2 * 100 - recovery_close - 0.1,
            2 * 100 - recovery_close,
        ]
        highs = [c + 0.01 for c in closes] + [100.5, 100.9, 101.1, 101.0, 100.8]
        lows = [c - 0.01 for c in closes] + [c - 0.05 for c in body]
    return closes + body, lows, highs


def test_config_is_frozen_and_strict(tmp_path: Path) -> None:
    assert CFG.primary_horizon_seconds == 300 and CFG.shock_z_threshold == 2.0
    data = (
        (PROJECT_ROOT / "config/strategies/oracle_sr01.yaml")
        .read_text()
        .replace("recovery_threshold: 0.35", "recovery_threshold: 0.35\nmartingale: true")
    )
    p = tmp_path / "bad.yaml"
    p.write_text(data)
    with pytest.raises(ValueError):
        load_sr01_config(p)


def test_exact_formulas_and_call_signal() -> None:
    closes, lows, highs = shock_series("down")
    sig = sr01_signals(minute_bars(closes, lows, highs), CFG)
    last = sig.row(-1, named=True)
    c = np.array(closes)
    r = np.log(c[1:] / c[:-1])  # r[k−1] = r_k
    t = len(c) - 1
    sigma = np.std(r[(t - 64) - 1 : (t - 5)], ddof=1)  # r_{t−64} … r_{t−5}: 60 valores
    assert len(r[(t - 64) - 1 : (t - 5)]) == 60
    l5 = min(lows[t - 4 : t + 1])
    assert last["sigma_pre"] == pytest.approx(sigma, rel=1e-12)
    assert last["down_shock_z"] == pytest.approx(
        math.log(l5 / c[t - 5]) / (sigma * math.sqrt(5)), rel=1e-12
    )
    assert last["recovery_fraction"] == pytest.approx((c[t] - l5) / (c[t - 5] - l5))
    assert last["direction"] == "CALL" and last["status"] == "SIGNAL"
    assert last["signal_ts"] == T0 + timedelta(minutes=t + 1)  # cierre de la vela t


def test_put_is_symmetric() -> None:
    closes, lows, highs = shock_series("up")
    last = sr01_signals(minute_bars(closes, lows, highs), CFG).row(-1, named=True)
    assert last["up_shock_z"] >= 2.0 and last["retracement_fraction"] >= 0.35
    assert last["direction"] == "PUT"


@pytest.mark.parametrize("case", ["low_recovery", "no_confirmation", "gap", "flat_sigma", "short"])
def test_abstentions(case: str) -> None:
    if case == "low_recovery":
        closes, lows, highs = shock_series("down", recovery_close=99.15)  # recupera 0,25 < 0,35
        bars = minute_bars(closes, lows, highs)
        expect = "SHOCK_WITHOUT_RECOVERY_OR_CONFIRMATION"
    elif case == "no_confirmation":
        closes, lows, highs = shock_series("down", confirm=False)  # C_t < C_{t−1}
        bars = minute_bars(closes, lows, highs)
        expect = "SHOCK_WITHOUT_RECOVERY_OR_CONFIRMATION"
    elif case == "gap":
        closes, lows, highs = shock_series("down")
        closes, lows, highs = [*closes, closes[-1]], [*lows, lows[-1]], [*highs, highs[-1]]
        bars = minute_bars(closes, lows, highs, skip={30})  # falta un minuto dentro de la ventana
        expect = "INVALID_DATA"
    elif case == "flat_sigma":
        closes = [100.0] * 61 + [99.6, 99.2, 99.0, 99.4, 99.5]
        bars = minute_bars(closes, [c - 0.01 for c in closes[:61]] + [99.5, 99.1, 98.9, 99.0, 99.2])
        expect = "INVALID_DATA"
    else:
        closes, lows, highs = shock_series("down")
        bars = minute_bars(closes[1:], lows[1:], highs[1:])  # solo 65 velas
        expect = "INVALID_DATA"
    last = sr01_signals(bars, CFG).row(-1, named=True)
    assert last["direction"] is None and last["status"] == expect


def random_minutes(n: int = 1500, seed: int = 3) -> pl.DataFrame:
    rng = np.random.default_rng(seed)
    ret = rng.normal(0, 0.001, n)
    ret[rng.choice(np.arange(100, n), 40, replace=False)] -= 0.006  # shocks inyectados
    ret[rng.choice(np.arange(100, n), 40, replace=False)] += 0.006
    close = 100 * np.exp(np.cumsum(ret))
    low = close * np.exp(-np.abs(rng.normal(0, 0.0015, n)))
    high = close * np.exp(np.abs(rng.normal(0, 0.0015, n)))
    return minute_bars(close.tolist(), low.tolist(), high.tolist())


def _same(a: pl.DataFrame, b: pl.DataFrame) -> list[str]:
    bad = []
    for col in a.columns:
        x, y = a[col], b[col]
        if x.dtype == pl.Float64:
            xv, yv = x.to_numpy(), y.to_numpy()
            if not ((np.isnan(xv) & np.isnan(yv)) | np.isclose(xv, yv, rtol=1e-12, atol=0)).all():
                bad.append(col)
        elif not x.equals(y):
            bad.append(col)
    return bad


def test_signals_exist_in_synthetic_series() -> None:
    sig = sr01_signals(random_minutes(), CFG)
    assert sig.filter(pl.col("direction").is_not_null()).height >= 5


@pytest.mark.parametrize("cut", [200, 777, 1499])
def test_prefix_invariance(cut: int) -> None:
    bars = random_minutes()
    full = sr01_signals(bars, CFG).slice(0, cut + 1)
    pref = sr01_signals(bars.slice(0, cut + 1), CFG)
    assert _same(full, pref) == []


def test_future_perturbation() -> None:
    bars = random_minutes()
    k = 900
    shocked = bars.with_columns(
        [
            pl.when(pl.int_range(pl.len()) > k).then(pl.col(c) * 0.9).otherwise(pl.col(c)).alias(c)
            for c in ("close", "low", "high")
        ]
    )
    assert (
        _same(sr01_signals(bars, CFG).slice(0, k + 1), sr01_signals(shocked, CFG).slice(0, k + 1))
        == []
    )


def test_injected_lookahead_is_detected() -> None:
    """Las mismas comprobaciones deben fallar ante una variante con anticipación de 1 vela."""

    def leaky(b: pl.DataFrame, cfg: SR01Config) -> pl.DataFrame:
        return sr01_signals(
            b.with_columns(pl.col("close").shift(-1).fill_null(pl.col("close"))), cfg
        )

    bars = random_minutes()
    assert _same(leaky(bars, CFG).slice(0, 801), leaky(bars.slice(0, 801), CFG)) != []


def test_benchmarks() -> None:
    bars = random_minutes()
    sig = sr01_signals(bars, CFG)
    rev = simple_reversal_directions(sig)
    mom = momentum5_directions(sig, bars.select("close"))
    sr = sig.get_column("direction")
    # Toda señal SR-01 es también una señal de reversión simple con la misma dirección.
    both = sr.is_not_null()
    assert (rev.filter(both) == sr.filter(both)).all()
    assert mom.filter(~sig.get_column("valid")).null_count() == (~sig.get_column("valid")).sum()


# --------------------------------------------------------------------------- 1 s y contratos
def seconds_frame(
    spec: Sequence[tuple[int, float, float, float]], start: datetime = T0
) -> pl.DataFrame:
    """spec: (segundo, open, close, n_trades); high/low derivados; volumen = 1 por operación."""
    rows = []
    for s, o, c, n in spec:
        rows.append(
            {
                "ts_open": start + timedelta(seconds=s),
                "open": o,
                "high": max(o, c),
                "low": min(o, c),
                "close": c,
                "volume_base": float(n),
                "volume_quote": float(n) * (o + c) / 2,
                "n_trades": int(n),
                "taker_buy_base": 0.0,
                "taker_buy_quote": 0.0,
            }
        )
    df = pl.DataFrame(rows).with_columns(pl.col("ts_open").cast(pl.Datetime("us", "UTC")))
    return df.with_columns(
        (pl.col("ts_open") + pl.duration(seconds=1) - pl.duration(microseconds=1)).alias(
            "ts_close"
        ),
        pl.lit(1, dtype=pl.Int32).alias("interval_seconds"),
        pl.lit("REAL").alias("market"),
        pl.lit("test_fixture").alias("source"),
        pl.lit("TEST").alias("venue"),
        pl.lit("BTCUSDT").alias("asset"),
        pl.lit("LAST_TRADE").alias("price_type"),
        pl.lit("EXCHANGE_TRADED_BASE").alias("volume_type"),
    ).select(list(REAL_BARS.columns))


def test_second_prices_strict_conventions() -> None:
    e = int(T0.timestamp())
    sp = SecondPrices.from_klines(
        seconds_frame(
            [(0, 10.0, 11.0, 1), (1, 50.0, 50.0, 0), (3, 12.0, 13.0, 2), (9, 14.0, 15.0, 1)]
        )
    )
    tq = np.array([e + 0, e + 1, e + 3, e + 4, e + 5, e + 10])
    # ventana válida [T, T+4]: desde e+4 la siguiente operación (e+9) llega tarde → NaN
    np.testing.assert_array_equal(
        sp.first_at_or_after(tq, 5), [10.0, 12.0, 12.0, np.nan, 14.0, np.nan]
    )
    # última operación ESTRICTAMENTE anterior: el segundo que empieza en T no cuenta
    np.testing.assert_array_equal(
        sp.last_strictly_before(np.array([e + 3, e + 4, e + 8, e + 9, e + 30]), 5),
        [11.0, 13.0, 13.0, np.nan, np.nan],  # en e+9 la última (segundo 3) es demasiado antigua
    )
    assert sp.vwap(np.array([e]), np.array([e + 4]))[0] == pytest.approx((1 * 10.5 + 2 * 12.5) / 3)
    assert np.isnan(sp.vwap(np.array([e + 4]), np.array([e + 9]))[0])  # sin operaciones


def test_minute_bars_ignore_empty_seconds() -> None:
    spec = [
        (0, 99.0, 99.0, 0),
        (1, 100.0, 101.0, 1),
        (30, 102.0, 98.0, 3),
        (59, 97.0, 97.5, 0),
        (65, 105.0, 106.0, 1),
    ]
    mb = minute_bars_from_seconds(seconds_frame(spec))
    first = mb.row(0, named=True)
    assert (first["open"], first["high"], first["low"], first["close"]) == (
        100.0,
        102.0,
        98.0,
        98.0,
    )
    assert first["n_seconds"] == 2 and first["n_trades"] == 4
    assert mb.height == 2


def test_contract_timestamps_and_ties() -> None:
    e = int(T0.timestamp())
    sp = SecondPrices.from_klines(
        seconds_frame(
            [
                (0, 100.0, 100.0, 1),
                (61, 100.004, 100.0, 1),
                (120, 101.0, 101.0, 1),
                (360, 100.0, 100.0, 1),
                (365, 99.0, 99.0, 1),
            ]
        )
    )
    timing = TimingSpec((1,), (60, 300), 5, {60: 5, 300: 10}, 2)
    tab = contract_table(sp, np.array([e + 60]), timing)  # decisión al cierre del minuto 0
    # entrada: primera operación >= e+61 → 100.004; liquidación 60 s: última < e+121 → 101.0
    assert tab.entry_price[1][0] == pytest.approx(100.004)
    assert tab.outcome[(1, 60, "STRICT")][0] == "CALL_WIN"
    # 300 s: vencimiento e+361 → última < e+361 en [e+351, e+361): 100.0 → empate (100.00 = 100.00)
    assert tab.outcome[(1, 300, "STRICT")][0] == "TIE"


def test_outcome_ignores_data_after_expiry_and_signal_ignores_seconds_after_close() -> None:
    e = int(T0.timestamp())
    # decisión e+60, latencia 1 → T_e = e+61; T_x = e+121: cuenta el segundo 120, no el 121
    base = [
        (0, 100.0, 100.0, 1),
        (61, 100.0, 100.0, 1),
        (120, 102.0, 102.0, 1),
        (121, 50.0, 50.0, 1),
    ]
    sp = SecondPrices.from_klines(seconds_frame(base))
    timing = TimingSpec((1,), (60,), 5, {60: 5}, 2)
    o1 = contract_table(sp, np.array([e + 60]), timing).outcome[(1, 60, "STRICT")][0]
    sp2 = SecondPrices.from_klines(
        seconds_frame([*base[:-1], (121, 500.0, 500.0, 1), (200, 1.0, 1.0, 9)])
    )
    o2 = contract_table(sp2, np.array([e + 60]), timing).outcome[(1, 60, "STRICT")][0]
    assert o1 == o2 == "CALL_WIN"  # la operación en T_x = e+121 o posteriores no cuentan


def test_selection_policy() -> None:
    entry = np.array([0, 100, 250, 300, 600, 900])
    expiry = entry + 300
    avail = np.array([True, True, True, True, False, True])
    sel = select_non_overlapping(entry, expiry, avail)
    # 0 aceptado (activo hasta 300); 100 y 250 solapan; 300 toca el vencimiento → aceptado;
    # 600 no tiene entrada posible y NO bloquea; 900 aceptado
    assert sel.tolist() == [True, False, False, True, False, True]
    with pytest.raises(ValueError):
        select_non_overlapping(entry[::-1], expiry[::-1], avail)


def test_select_trades_full_frequency_vs_non_overlap() -> None:
    e = int(T0.timestamp())
    secs = [(s, 100.0 + s / 1000, 100.0 + s / 1000, 1) for s in range(0, 2000, 1)]
    sp = SecondPrices.from_klines(seconds_frame(secs))
    dts = np.array([e + 60 * k for k in range(1, 10)])
    tab = contract_table(sp, dts, TimingSpec((1,), (300,), 5, {300: 10}, 2))
    dirs = np.array(["CALL"] * 9, dtype=object)
    non = select_trades(dirs, tab, 1, 300)
    full = select_trades(dirs, tab, 1, 300, full_frequency=True)
    assert full.tolist() == list(range(9)) and non.tolist() == [0, 5]


def test_metrics_and_holm() -> None:
    cls_ = classify(
        np.array(["CALL_WIN", "PUT_WIN", "TIE", "NOT_EVALUABLE", "PUT_WIN"]),
        np.array(["CALL", "CALL", "PUT", "CALL", "PUT"]),
    )
    assert cls_[:3].tolist() == [1.0, -1.0, 0.0] and np.isnan(cls_[3]) and cls_[4] == 1.0
    assert returns(cls_, 0.8, "REFUND").tolist() == [0.8, -1.0, 0.0, 0.8]
    assert returns(cls_, 0.8, "LOSS").tolist() == [0.8, -1.0, -1.0, 0.8]
    assert max_drawdown(np.array([1.0, -2.0, -1.0, 3.0])) == 3.0
    adj = holm({"a": 0.01, "b": 0.04, "c": 0.03})
    assert adj == pytest.approx({"a": 0.03, "c": 0.06, "b": 0.06})
    spec = CellSpec((0.8,), 0.8, 0.05, 500, 7)
    rng = np.random.default_rng(0)
    c = rng.choice([1.0, -1.0, 0.0], size=400, p=[0.56, 0.43, 0.01])
    day = np.repeat(np.arange(40), 10)
    s1, s2 = summarize(c, day, spec), summarize(c, day, spec)
    assert s1 == s2  # determinista con semilla
    w, lo, t = int((c == 1).sum()), int((c == -1).sum()), int((c == 0).sum())
    assert s1["by_payout"]["0.80"]["ev_refund"] == pytest.approx((w * 0.8 - lo) / (w + lo + t))
    lo95, hi95 = s1["ev_refund_ci95_day_bootstrap"]["0.80"]
    assert lo95 < s1["by_payout"]["0.80"]["ev_refund"] < hi95


def test_causal_regime_percentiles() -> None:
    t = np.arange(0, 100 * 60, 60)
    v = np.arange(100, dtype=float)
    pct = causal_percentiles(t, v, np.array([50, 99, 5]), window_s=30 * 60, min_count=10)
    assert pct[0] == pytest.approx(100.0)  # mayor que todos los anteriores de la ventana
    assert np.isnan(pct[2])  # menos de 10 observaciones anteriores
    v2 = v.copy()
    v2[51:] = -1.0  # cambiar el futuro no altera el percentil de q = 50
    assert causal_percentiles(t, v2, np.array([50]), 30 * 60, 10)[0] == pct[0]
    assert regime_labels(np.array([10, 50, 90, 99, np.nan]), 20, 80, 95).tolist() == [
        "LOW",
        "NORMAL",
        "HIGH",
        "EXTREME",
        "UNKNOWN",
    ]


def test_end_to_end_determinism() -> None:
    bars = random_minutes()
    sig = sr01_signals(bars, CFG)
    h = hashlib.sha256(sig.write_ipc(None).getvalue()).hexdigest()
    h2 = hashlib.sha256(sr01_signals(bars, CFG).write_ipc(None).getvalue()).hexdigest()
    assert h == h2

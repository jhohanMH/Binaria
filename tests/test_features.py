"""Pruebas del motor de variables. Datos SINTÉTICOS (paseo aleatorio con semilla fija).

La prueba central es la invariancia de prefijo: el valor de cualquier variable en la vela k
debe ser idéntico si se calcula con la serie completa o solo con las velas 0..k.
"""

from __future__ import annotations

from datetime import timedelta

import numpy as np
import polars as pl
import pytest

from oracle.features.candles import CandleParams, anatomy, patterns
from oracle.features.engine import FeatureParams, compute_features, join_features
from oracle.features.recovery import RecoveryParams, recovery_features
from oracle.features.volatility_momentum import VolMomParams, log_return, momentum
from oracle.schemas import REAL_BARS
from tests.conftest import make_bars, utc

N = 900


def random_bars(n: int = N, seed: int = 11) -> pl.DataFrame:
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.002, n)))
    open_ = np.concatenate([[100.0], close[:-1]]) * np.exp(rng.normal(0, 0.0005, n))
    high = np.maximum(open_, close) * np.exp(np.abs(rng.normal(0, 0.001, n)))
    low = np.minimum(open_, close) * np.exp(-np.abs(rng.normal(0, 0.001, n)))
    base = make_bars(n)
    return base.with_columns(
        pl.Series("open", open_),
        pl.Series("high", high),
        pl.Series("low", low),
        pl.Series("close", close),
    ).select(list(REAL_BARS.columns))


def _frames_equal(a: pl.DataFrame, b: pl.DataFrame) -> list[str]:
    bad = []
    for c in a.columns:
        x, y = a[c], b[c]
        if x.dtype in (pl.Float64, pl.Float32):
            xv, yv = x.to_numpy(), y.to_numpy()
            same = (np.isnan(xv) & np.isnan(yv)) | np.isclose(xv, yv, rtol=1e-12, atol=1e-15)
            if not same.all():
                bad.append(c)
        elif not x.equals(y):
            bad.append(c)
    return bad


@pytest.mark.parametrize("cut", [360, 500, 777, N - 1])
def test_prefix_invariance_all_features(cut: int) -> None:
    bars = random_bars()
    full = compute_features(bars).slice(0, cut + 1)
    prefix = compute_features(bars.slice(0, cut + 1))
    assert _frames_equal(full, prefix) == []


def test_future_perturbation_does_not_change_past() -> None:
    bars = random_bars()
    k = 600
    shocked = bars.with_columns(
        [
            pl.when(pl.int_range(pl.len()) > k).then(pl.col(c) * 1.5).otherwise(pl.col(c)).alias(c)
            for c in ("open", "high", "low", "close")
        ]
    )
    a = compute_features(bars).slice(0, k + 1)
    b = compute_features(shocked).slice(0, k + 1)
    assert _frames_equal(a, b) == []
    assert not compute_features(bars).slice(k + 1).equals(compute_features(shocked).slice(k + 1))


def test_warmup_rows_are_null() -> None:
    p = FeatureParams()
    f = compute_features(random_bars())
    assert f["v_rv_60"].slice(0, p.warmup).null_count() == p.warmup
    assert f["v_rv_60"].slice(p.warmup).null_count() == 0


def _bars(rows: list[tuple[float, float, float, float]]) -> pl.DataFrame:
    o, h, lo, c = zip(*rows, strict=True)
    return pl.DataFrame({"open": o, "high": h, "low": lo, "close": c})


def test_candle_pattern_definitions() -> None:
    df = (
        _bars(
            [
                (101.0, 101.1, 99.9, 100.0),  # bajista
                (99.9, 101.3, 99.8, 101.2),  # envolvente alcista de la anterior
                (100.0, 100.6, 98.0, 100.5),  # martillo: mecha inferior 2,0 ≥ 2·0,5; superior 0,1
                (100.0, 100.05, 99.95, 100.0),  # doji
            ]
        )
        .with_columns(anatomy())
        .with_columns(patterns(CandleParams()))
    )
    assert df["p_bullish_engulfing"].to_list() == [False, True, False, False]
    assert df["p_hammer_shape"].to_list() == [False, False, True, False]
    assert df["p_doji"].to_list()[3] is True
    assert df["c_lower_wick"][2] == pytest.approx(2.0)


def test_rsi_extremes() -> None:
    up = pl.DataFrame({"close": [100.0 + i for i in range(60)]})
    r = up.with_columns(log_return()).with_columns(momentum(VolMomParams()))
    assert r["m_rsi_14"][-1] == pytest.approx(100.0)
    alt = pl.DataFrame({"close": [100.0 + (i % 2) for i in range(400)]})
    r2 = alt.with_columns(log_return()).with_columns(momentum(VolMomParams()))
    assert r2["m_rsi_14"][-1] == pytest.approx(50.0, abs=3.0)


def test_recovery_definitions_on_v_shape() -> None:
    # Máximo 110 en la vela 2, mínimo 100 en la vela 6, cierre final 105 → recupera la mitad.
    highs = [105, 108, 110, 107, 104, 102, 101, 103, 105]
    lows = [h - 1 for h in highs]
    lows[6] = 100
    closes = [h - 0.5 for h in highs]
    closes[-1] = 105
    df = pl.DataFrame(
        {
            "open": closes,
            "high": [float(x) for x in highs],
            "low": [float(x) for x in lows],
            "close": [float(x) for x in closes],
        }
    )
    r = recovery_features(df, RecoveryParams(window=9))
    last = r.row(-1, named=True)
    assert last["r_drop_depth"] == pytest.approx(10 / 110)
    assert last["r_drop_bars"] == 4
    assert last["r_recovery_frac"] == pytest.approx(0.5)
    assert last["r_recovery_bars"] == 2
    assert last["r_speed_ratio"] == pytest.approx((0.5 * 10 / 110 / 2) / (10 / 110 / 4))
    assert np.isnan(r["r_drop_depth"][0])  # sin ventana completa


def test_join_uses_only_closed_bars() -> None:
    f = compute_features(random_bars())
    k = 500
    close_time = f["available_at"][k]
    dec = pl.DataFrame(
        {"decision_ts": [close_time - timedelta(microseconds=1), close_time]}
    ).with_columns(pl.col("decision_ts").cast(pl.Datetime("us", "UTC")))
    j = join_features(dec, f)
    assert j["ts_open"].to_list() == [f["ts_open"][k - 1], f["ts_open"][k]]


def test_engine_rejects_unsorted_or_mixed() -> None:
    bars = random_bars(400)
    with pytest.raises(ValueError, match="ordenadas"):
        compute_features(pl.concat([bars.slice(200), bars.slice(0, 200)]))
    other = make_bars(10, start=utc(2025, 1, 1), asset="ETHUSDT")
    with pytest.raises(ValueError, match="único activo"):
        compute_features(pl.concat([bars, other]))

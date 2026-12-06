"""Pruebas del laboratorio de descubrimiento: datos, etiquetas MA0, causalidad de variables."""

from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
import polars as pl
import pytest

from oracle.lab import features as F  # noqa: N812
from oracle.lab.cv import EMBARGO_S, FOLDS, fold_index
from oracle.lab.data import ma0_outcomes, minute_frame
from oracle.lab.evaluate import Market, classify_idx, quick, select
from oracle.lab.models import FilteredHMM
from oracle.lab.rules import all_rules
from oracle.simulation.bars import minute_bars_from_seconds
from tests.conftest import utc
from tests.test_exp_0004_pipeline import synthetic_seconds

T0 = utc(2023, 1, 1)


def synthetic_minutes(n: int = 3000, seed: int = 1, skip: set[int] | None = None) -> pl.DataFrame:
    rng = np.random.default_rng(seed)
    lr = rng.standard_t(4, n) * 0.0008
    c = 20000 * np.exp(np.cumsum(lr))
    o = np.concatenate([[c[0]], c[:-1]]) * np.exp(rng.normal(0, 0.0001, n))
    hi = np.maximum(o, c) * np.exp(np.abs(rng.normal(0, 0.0005, n)))
    lo = np.minimum(o, c) * np.exp(-np.abs(rng.normal(0, 0.0005, n)))
    v = rng.gamma(2.0, 5.0, n)
    tb = v * rng.beta(5, 5, n)
    rows = [i for i in range(n) if not skip or i not in skip]
    return pl.DataFrame(
        {
            "ts_open": [T0 + timedelta(minutes=i) for i in rows],
            "open": o[rows],
            "high": hi[rows],
            "low": lo[rows],
            "close": c[rows],
            "volume_base": v[rows],
            "volume_quote": (v * c)[rows],
            "n_trades": rng.integers(1, 500, n)[rows],
            "taker_buy_base": tb[rows],
            "taker_buy_quote": (tb * c)[rows],
        }
    ).with_columns(pl.col("ts_open").cast(pl.Datetime("us", "UTC")))


def _equal(a: pl.DataFrame, b: pl.DataFrame, cols: list[str]) -> list[str]:
    bad = []
    for col in cols:
        x = a.get_column(col).to_numpy().astype(float)
        y = b.get_column(col).to_numpy().astype(float)
        if not np.array_equal(x, y, equal_nan=True):
            bad.append(col)
    return bad


def test_minute_frame_matches_frozen_bars_and_sums_taker_volume() -> None:
    sec = synthetic_seconds(utc(2023, 3, 1), 3 * 3600, seed=4)
    mf = minute_frame(sec)
    ref = minute_bars_from_seconds(sec)
    assert mf.height == ref.height
    assert not _equal(mf, ref, ["open", "high", "low", "close", "volume_base", "n_trades"])
    tb = (
        sec.filter(pl.col("n_trades") > 0)
        .group_by_dynamic("ts_open", every="1m")
        .agg(pl.col("taker_buy_base").sum())
    )
    assert np.allclose(mf.get_column("taker_buy_base"), tb.get_column("taker_buy_base"))


def test_ma0_outcomes() -> None:
    ts = pl.Series([T0 + timedelta(minutes=i) for i in (0, 1, 2, 3, 5, 6)]).cast(
        pl.Datetime("us", "UTC")
    )
    o = np.array([100.0, 101.0, 102.0, 103.0, 105.0, 106.0])
    c = np.array([100.5, 101.5, 101.999, 103.5, 105.5, 106.004])
    out = ma0_outcomes(ts, o, c, 60)
    # decisión al cierre de 0: entrada = open(1)=101, salida = close(1)=101.5 → CALL_WIN
    # cierre de 1: open(2)=102 vs close(2)=101.999 → redondeo 102.00 = 102.00 → TIE
    # cierre de 3: el minuto 4 no existe → NOT_EVALUABLE; cierre de 5: 106.00 = round(106.004)
    # → TIE; cierre de 6: sin futuro
    assert list(out) == ["CALL_WIN", "TIE", "CALL_WIN", "NOT_EVALUABLE", "TIE", "NOT_EVALUABLE"]
    out5 = ma0_outcomes(ts, o, c, 300)  # necesita las velas t+1 … t+5 por sus extremos
    assert out5[0] == "CALL_WIN" and out5[1] == "CALL_WIN"  # open(2)=102 → close(6)=106.004
    assert (out5[2:] == "NOT_EVALUABLE").all()
    with pytest.raises(ValueError):
        ma0_outcomes(ts, o, c, 90)


@pytest.fixture(scope="module")
def frames() -> tuple[pl.DataFrame, pl.DataFrame]:
    a = synthetic_minutes(3000, seed=1, skip={700, 701, 1500})
    b = synthetic_minutes(3000, seed=2, skip={1200})
    return a, b


def test_feature_set_is_rich_and_masked(frames: tuple[pl.DataFrame, pl.DataFrame]) -> None:
    f = F.build(*frames)
    cols = F.feature_columns(f)
    assert len(cols) >= 85 and "feat_ok" not in cols
    ok = f.get_column("feat_ok").to_numpy()
    # Calentamiento de LOOKBACK velas al inicio y tras cada hueco (propio o del otro activo).
    assert 0.5 < ok.mean() < 1.0
    minute = (f.get_column("ts_open").dt.epoch("s") // 60).to_numpy()
    after_gap = np.flatnonzero(np.diff(minute) > 1) + 1
    for g in after_gap:
        assert not ok[g : g + F.LOOKBACK].any()
    # vol_pct30d necesita 15 días de referencia: en este marco corto es NaN por diseño.
    vals = f.filter(pl.col("feat_ok")).select(c for c in cols if c != "vol_pct30d")
    assert np.isfinite(vals.to_numpy().astype(float)).all()


@pytest.mark.parametrize("cut", [900, 1777, 2600])
def test_prefix_invariance_all_features(
    frames: tuple[pl.DataFrame, pl.DataFrame], cut: int
) -> None:
    a, b = frames
    full = F.build(a, b)
    pref = F.build(a.head(cut), b)  # el otro activo completo: solo importa su minuto t
    cols = [*F.feature_columns(full), "feat_ok"]
    assert not _equal(full.head(cut), pref, cols)


def test_future_perturbation_and_injected_lookahead(
    frames: tuple[pl.DataFrame, pl.DataFrame],
) -> None:
    a, b = frames
    i = 2000
    pert = a.with_columns(
        pl.when(pl.int_range(pl.len()) > i).then(pl.col(c) * 1.37).otherwise(pl.col(c)).alias(c)
        for c in ("open", "high", "low", "close", "volume_base", "taker_buy_base")
    )
    f0, f1 = F.build(a, b), F.build(pert, b)
    cols = F.feature_columns(f0)
    assert not _equal(f0.head(i + 1), f1.head(i + 1), cols)
    # Mutación: una variable con anticipación debe ser detectada por la misma comprobación.
    leak = f0.with_columns((pl.col("close").shift(-1) / pl.col("close")).alias("leak"))
    leak1 = f1.with_columns((pl.col("close").shift(-1) / pl.col("close")).alias("leak"))
    assert _equal(leak.head(i + 1), leak1.head(i + 1), ["leak"]) == ["leak"]


def test_causal_daily_percentile_uses_only_previous_days() -> None:
    n = 40 * 1440
    ts = pl.Series([datetime(2023, 1, 1) + timedelta(minutes=i) for i in range(n)]).cast(
        pl.Datetime("us", "UTC")
    )
    v = np.random.default_rng(0).random(n)
    p = F.causal_daily_percentile(ts, v)
    assert np.isnan(p[: 15 * 1440]).all()  # menos de la mitad de la referencia
    v2 = v.copy()
    v2[35 * 1440 :] = 99.0  # cambiar el día 35 y posteriores
    p2 = F.causal_daily_percentile(ts, v2)
    assert np.array_equal(p[: 35 * 1440], p2[: 35 * 1440], equal_nan=True)
    assert (p2[35 * 1440 : 36 * 1440] == 100.0).all()  # 99 > toda la referencia previa


def test_cross_features_use_same_minute_only(frames: tuple[pl.DataFrame, pl.DataFrame]) -> None:
    a, b = frames
    f = F.build(a, b)
    bb = F.base_features(b).select("ts_open", "z_r5")
    j = f.select("ts_open", "x_z_r5").join(bb, on="ts_open", how="inner")
    assert np.array_equal(
        j.get_column("x_z_r5").to_numpy(), j.get_column("z_r5").to_numpy(), equal_nan=True
    )


# ------------------------------------------------------------- reglas, pliegues, evaluación, HMM
def test_every_rule_family_is_causal(frames: tuple[pl.DataFrame, pl.DataFrame]) -> None:
    a, b = frames
    full, pref = F.build(a, b), F.build(a.head(2200), b)
    seen: set[str] = set()
    for r in all_rules():
        if r.name in seen:
            continue
        seen.add(r.name)
        d_full, d_pref = r.direction(full), r.direction(pref)
        assert np.array_equal(d_full[:2200], d_pref), r.key
        assert set(np.unique(d_full)) <= {-1, 0, 1}
        assert (d_full[~full.get_column("feat_ok").to_numpy()] == 0).all()
    assert len(seen) == 19


def test_folds_purge_and_cover_discovery() -> None:
    assert [f.name for f in FOLDS] == ["2022Q3", "2022Q4", "2023Q1", "2023Q2", "2023Q3", "2023Q4"]
    for f in FOLDS:
        t = np.arange(f.test_start - 3 * 86_400, f.test_start + 86_400, 60)
        tr = f.train_mask(t, 900)
        assert (t[tr] + 900 < f.test_start - EMBARGO_S).all()
        assert not (tr & f.test_mask(t)).any()
    t = np.array([FOLDS[0].test_start - 1, FOLDS[0].test_start, FOLDS[-1].test_end])
    assert list(fold_index(t)) == [-1, 0, -1]


def test_select_and_quick_metrics() -> None:
    st = np.arange(10, dtype=np.int64) * 60 + 1_700_000_040
    out = np.array(["CALL_WIN", "PUT_WIN", "TIE", "CALL_WIN", "PUT_WIN"] * 2)
    m = Market(st, np.ones(10, bool), {("ma0", 300): out}, st // 86_400)
    d = np.array([1, 1, 0, -1, 1, 1, 0, 0, -1, 1], dtype=np.int8)
    idx = select(d, m, 300)
    assert list(idx) == [0, 5]  # vencimiento a 300 s: bloquea las 4 decisiones siguientes
    c = classify_idx(d, m, 300, idx, "ma0")
    q = quick(c)
    assert q["n"] == 2 and q["wins"] == 2 and q["losses"] == 0  # índices 0 y 5: CALL_WIN
    assert q["ev"]["0.80"] == pytest.approx(0.8)


def test_filtered_hmm_is_causal() -> None:
    rng = np.random.default_rng(3)
    x = np.column_stack([rng.normal(0, np.repeat([1, 3, 1], 400)), rng.normal(0, 1, 1200)])
    hmm = FilteredHMM.fit(x[:600])
    p = hmm.filter(x)
    assert np.allclose(p.sum(axis=1), 1)
    assert np.array_equal(hmm.filter(x[:700]), p[:700])


def test_missing_values_are_null_and_never_fire_rules() -> None:
    """En polars NaN >= x es True: las variables deben llevar null y las reglas no dispararse."""
    a = synthetic_minutes(45 * 1440, seed=5)
    b = synthetic_minutes(45 * 1440, seed=6)
    f = F.build(a, b)
    vp = f.get_column("vol_pct30d")
    assert vp.is_nan().sum() == 0 and vp.null_count() > 0  # primeros 15 días sin referencia
    assert vp.drop_nulls().is_between(0, 100).all()
    r = next(x for x in all_rules() if x.name == "REV_Z_HIVOL" and x.params["q"] == 95.0)
    d = r.direction(f)
    assert (d[vp.is_null().to_numpy()] == 0).all()
    assert (d != 0).sum() > 0

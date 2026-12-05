"""Regresiones de la auditoría adversarial previa al congelamiento de SR-01.

Cubren: VWAP exacto independiente de la partición, finitud de precios (NaN en polars), p robusto
por conglomerados de día, correspondencia criterios→veredicto (incluidos valores ausentes),
etiquetas de periodo y semana sandbox, validación de insumos y equivalencia de ``load_asset``
(frontera de mes y hora siguiente) frente al cálculo de una sola vez.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np
import polars as pl
import pytest

from oracle.simulation.bars import minute_bars_from_seconds
from oracle.simulation.engine import contract_table
from oracle.simulation.metrics import cluster_robust_pvalue, exact_pvalue
from oracle.simulation.second_prices import SecondPrices
from oracle.strategies.oracle_sr01 import sr01_signals
from tests.conftest import utc
from tests.test_exp_0004_pipeline import _load_script, synthetic_seconds
from tests.test_oracle_sr01 import CFG, minute_bars, shock_series

MOD = _load_script()


def _ep(d: datetime) -> int:
    return int(d.timestamp())


# ------------------------------------------------------------------------- VWAP (hallazgo 6)
def test_vwap_is_exact_and_partition_independent() -> None:
    n = 200_000
    t = np.arange(n, dtype=np.int64)
    base = np.where(t < n - 10, 1_000.0, 0.001)
    price = np.where(t < n - 10, 60_000.0, 60_000.37)
    full = SecondPrices(t=t, open=price, close=price, base=base, quote=base * price)
    w = full.vwap(np.array([n - 5]), np.array([n]))[0]
    assert abs(w - 60_000.37) < 1e-6
    tail = slice(n - 100, n)
    part = SecondPrices(
        t=t[tail], open=price[tail], close=price[tail], base=base[tail], quote=(base * price)[tail]
    )
    assert part.vwap(np.array([n - 5]), np.array([n]))[0] == w
    assert np.isnan(full.vwap(np.array([n + 5]), np.array([n + 10]))[0])  # sin datos
    with pytest.raises(ValueError):
        full.vwap(np.array([0]), np.array([10_000]))


# --------------------------------------------------------------- finitud (hallazgo 5)
@pytest.mark.parametrize("field", ["close", "low"])
def test_nan_prices_never_produce_a_signal(field: str) -> None:
    closes, lows, highs = shock_series("down")
    ok = sr01_signals(minute_bars(closes, lows, highs), CFG).row(-1, named=True)
    assert ok["direction"] == "CALL"
    if field == "close":
        closes[-1] = float("nan")
    else:
        lows[-1] = float("nan")
    last = sr01_signals(minute_bars(closes, lows, highs), CFG).row(-1, named=True)
    assert last["direction"] is None and last["status"] == "INVALID_DATA"


# ------------------------------------------------- p robusto por conglomerados (hallazgo 1)
def test_cluster_robust_pvalue() -> None:
    rng = np.random.default_rng(5)
    days = np.repeat(np.arange(200), 10)
    cls = np.where(rng.random(days.size) < 0.6, 1.0, -1.0)
    p0 = 5 / 9
    p_cl = cluster_robust_pvalue(cls, days, p0)
    w = int((cls == 1).sum())
    p_ex = exact_pvalue(w, cls.size, p0)
    assert 0 < p_cl < 0.05 and 0 < p_ex < 0.05
    assert p_cl == pytest.approx(p_ex, rel=1.0)  # mismo orden con independencia
    # Duplicar cada operación 10 veces dentro de su día: la binomial "gana" significación
    # espuria; el p por conglomerados no cambia.
    cls10, days10 = np.repeat(cls, 10), np.repeat(days, 10)
    assert cluster_robust_pvalue(cls10, days10, p0) == pytest.approx(p_cl, rel=1e-9)
    assert exact_pvalue(int((cls10 == 1).sum()), cls10.size, p0) < p_ex * 1e-6
    assert cluster_robust_pvalue(cls[:10], days[:10], p0) == 1.0  # un solo día
    assert cluster_robust_pvalue(np.array([]), np.array([]), p0) == 1.0
    with pytest.raises(ValueError):
        cluster_robust_pvalue(np.array([1.0, 0.0]), np.array([1, 2]), p0)


# ------------------------------------------- criterios → veredicto (hallazgos 3 y 4)
def _cell(wr: float | None = 0.62, ev: float = 0.1, ci: tuple[float, float] = (0.02, 0.18)) -> Any:
    return {
        "evaluable": 1000,
        "win_rate_nontie": wr,
        "by_payout": {
            "0.80": {
                "ev_refund": ev,
                "p_exact_one_sided": 1e-7,
                "p_cluster_day_one_sided": 1e-6,
                "p_one_sided_conservative": 1e-6,
            }
        },
        "ev_refund_ci95_day_bootstrap": {"0.80": list(ci)},
    }


def _results(**over: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for a in CFG.assets:
        sr: dict[str, Any] = {}
        rev: dict[str, Any] = {}
        for h in CFG.horizons_seconds:
            hres: dict[str, Any] = {
                f"lat{x}_STRICT_NON_OVERLAP": {"VALIDATION": _cell()} for x in MOD.TIMING.latencies
            }
            hres["lat1_STRICT_NON_OVERLAP"].update(DEVELOPMENT=_cell(), ADDITIONAL=_cell())
            hres["lat1_VWAP5_NON_OVERLAP"] = {"VALIDATION": _cell()}
            hres["diagnostics"] = {
                "random_direction_benchmark": {"VALIDATION": {"win_rate_p97_5": 0.58}}
            }
            sr[str(h)] = hres
            rev[str(h)] = {"lat1_STRICT_NON_OVERLAP": {"VALIDATION": {"win_rate_nontie": 0.57}}}
        out[a] = {"strategies": {"SR01": sr, "SIMPLE_REVERSAL": rev}}
    for path, value in over.items():
        node = out["BTCUSDT"]["strategies"]
        keys = path.split("__")
        for k in keys[:-1]:
            node = node[k]
        node[keys[-1]] = value
    return out


def test_confirmatory_all_criteria_supported() -> None:
    conf = MOD.confirmatory(_results())
    assert {v["verdict"] for v in conf["verdicts"].values()} == {"SUPPORTED"}
    assert conf["decision_p"].startswith("max(")


@pytest.mark.parametrize(
    "override",
    [
        {"SR01__300__lat1_STRICT_NON_OVERLAP__DEVELOPMENT": _cell(ev=-0.01)},
        {"SR01__300__lat1_STRICT_NON_OVERLAP__ADDITIONAL": _cell(ev=-0.01)},
        {"SR01__300__lat2_STRICT_NON_OVERLAP__VALIDATION": _cell(ev=-0.01)},
        {"SR01__300__lat1_VWAP5_NON_OVERLAP__VALIDATION": _cell(ev=-0.01)},
        {"SR01__300__lat1_STRICT_NON_OVERLAP__VALIDATION": _cell(ci=(-0.01, 0.2))},
        {"SR01__300__lat1_STRICT_NON_OVERLAP__VALIDATION": _cell(wr=0.575)},  # < p97,5
        {"SR01__300__lat1_STRICT_NON_OVERLAP__VALIDATION": _cell(wr=None)},  # sin dato
        {"SIMPLE_REVERSAL__300__lat1_STRICT_NON_OVERLAP__VALIDATION": {"win_rate_nontie": 0.7}},
        {"SIMPLE_REVERSAL__300__lat1_STRICT_NON_OVERLAP__VALIDATION": {"win_rate_nontie": None}},
    ],
)
def test_each_failed_criterion_blocks_support(override: dict[str, Any]) -> None:
    v = MOD.confirmatory(_results(**override))["verdicts"]["BTCUSDT_300"]
    assert v["verdict"] == "INCONCLUSIVE"


def test_refuted_and_holm_uses_conservative_p() -> None:
    res = _results(SR01__300__lat1_STRICT_NON_OVERLAP__VALIDATION=_cell(ev=-0.2, ci=(-0.3, -0.1)))
    assert MOD.confirmatory(res)["verdicts"]["BTCUSDT_300"]["verdict"] == "REFUTED"
    bad = _cell()
    bad["by_payout"]["0.80"]["p_one_sided_conservative"] = 0.2  # el p de conglomerados manda
    conf = MOD.confirmatory(_results(SR01__300__lat1_STRICT_NON_OVERLAP__VALIDATION=bad))
    v = conf["verdicts"]["BTCUSDT_300"]
    assert not v["criteria"]["holm_p_lt_alpha"] and v["verdict"] == "INCONCLUSIVE"
    assert v["p_holm_exact_only"] < 0.05  # con solo la binomial habría pasado


# --------------------------------------------- periodos, sandbox e insumos (hallazgo 7)
def test_period_labels_exclude_sandbox() -> None:
    ts = np.array(
        [
            _ep(utc(2023, 12, 31, 23, 59)),
            _ep(utc(2024, 1, 1)),  # vela 23:59 → señal 00:00 del sandbox
            _ep(utc(2024, 1, 3, 12)),
            _ep(utc(2024, 1, 8)),
            _ep(utc(2025, 1, 1)),
            _ep(utc(2025, 2, 19)),
        ],
        dtype=np.int64,
    )
    assert list(MOD.period_labels(ts)) == [
        "DEVELOPMENT",
        "",
        "",
        "VALIDATION",
        "ADDITIONAL",
        "",
    ]
    assert (_ep(utc(2024, 1, 1)), _ep(utc(2024, 1, 8))) == MOD.SANDBOX


def _inputs() -> dict[str, Any]:
    months = [str(m) for m in np.arange(np.datetime64("2022-01"), np.datetime64("2025-03"))]
    return {
        "assets": {
            a: [{"first": f"{m}-01T00:00:00+00:00", "quality": "WARN"} for m in months]
            for a in CFG.assets
        }
    }


def test_check_inputs() -> None:
    MOD.check_inputs(_inputs())
    missing = _inputs()
    del missing["assets"]["ETHUSDT"][14]
    with pytest.raises(RuntimeError):
        MOD.check_inputs(missing)
    failed = _inputs()
    failed["assets"]["BTCUSDT"][3]["quality"] = "FAIL"
    with pytest.raises(RuntimeError):
        MOD.check_inputs(failed)
    extra = _inputs()
    extra["assets"]["SOLUSDT"] = extra["assets"]["BTCUSDT"]
    with pytest.raises(RuntimeError):
        MOD.check_inputs(extra)


class _FakeDatasets:
    def __init__(self, frames: dict[str, pl.DataFrame]) -> None:
        self.frames = frames

    def load(self, i: str, **_: Any) -> pl.DataFrame:
        return self.frames[i]


class _FakeWorkspace:
    def __init__(self, frames: dict[str, pl.DataFrame]) -> None:
        self.datasets = _FakeDatasets(frames)


def test_load_asset_month_split_equals_single_pass() -> None:
    sec = synthetic_seconds(utc(2023, 1, 31, 20), 6 * 3600, seed=11)
    cut = utc(2023, 2, 1)
    frames = {
        "a": sec.filter(pl.col("ts_open") < cut),
        "b": sec.filter(pl.col("ts_open") >= cut),
    }
    bars, tab, st = MOD.load_asset(_FakeWorkspace(frames), ["a", "b"])
    ref_bars = minute_bars_from_seconds(sec)
    decision = (ref_bars.get_column("ts_open").dt.epoch("s") + 60).to_numpy().astype(np.int64)
    ref = contract_table(SecondPrices.from_klines(sec), decision, MOD.TIMING)
    assert bars.equals(ref_bars)
    assert st["seconds_total"] == sec.height
    assert np.array_equal(tab.decision_ts, ref.decision_ts)
    for ko in ref.outcome:
        assert np.array_equal(tab.outcome[ko], ref.outcome[ko]), ko
    for lat in ref.entry_price:
        assert np.array_equal(tab.entry_price[lat], ref.entry_price[lat], equal_nan=True)
        assert np.array_equal(tab.entry_available[lat], ref.entry_available[lat])
    for ks in ref.settle_price:
        assert np.array_equal(tab.settle_price[ks], ref.settle_price[ks], equal_nan=True)
    # La hora siguiente se usó: hay contratos de antes de medianoche que vencen después.
    near = (tab.decision_ts >= _ep(cut) - 600) & (tab.decision_ts < _ep(cut))
    assert (tab.outcome[(1, 900, "STRICT")][near] != "NOT_EVALUABLE").any()


def test_load_asset_rejects_sandbox_rows() -> None:
    sec = synthetic_seconds(utc(2024, 1, 2), 2 * 3600, seed=2)
    with pytest.raises(RuntimeError, match="sandbox"):
        MOD.load_asset(_FakeWorkspace({"a": sec}), ["a"])

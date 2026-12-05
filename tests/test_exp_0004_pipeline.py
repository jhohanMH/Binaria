"""Ejecución de extremo a extremo del pipeline de EXP-0004 sobre un mercado SINTÉTICO de 1 s.

Comprueba que el script congelado funciona (estructura de resultados, veredictos, informe) sin
tocar datos reales. Los números producidos aquí no tienen ningún significado empírico.
"""

from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timedelta
from pathlib import Path
from types import ModuleType

import numpy as np
import polars as pl
import pytest

from oracle.schemas import REAL_BARS
from oracle.simulation.bars import minute_bars_from_seconds
from oracle.simulation.engine import contract_table
from oracle.simulation.second_prices import SecondPrices
from tests.conftest import PROJECT_ROOT, utc


def _load_script() -> ModuleType:
    path = PROJECT_ROOT / "experiments" / "exp_0004_oracle_sr01.py"
    spec = importlib.util.spec_from_file_location("exp_0004", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def synthetic_seconds(start: datetime, n_sec: int, seed: int) -> pl.DataFrame:
    rng = np.random.default_rng(seed)
    steps = rng.normal(0, 0.00015, n_sec)
    shocks = rng.choice(np.arange(3600, n_sec - 600), 12, replace=False)
    for s0 in shocks:  # caída rápida y recuperación parcial
        steps[s0 : s0 + 120] -= 0.00012
        steps[s0 + 120 : s0 + 200] += 0.0001
    price = np.round(30000 * np.exp(np.cumsum(steps)), 2)
    trades = rng.poisson(3, n_sec)
    df = pl.DataFrame(
        {
            "ts_open": [start + timedelta(seconds=i) for i in range(n_sec)],
            "open": price,
            "high": price + 0.5,
            "low": price - 0.5,
            "close": price,
            "volume_base": trades * 0.01,
            "volume_quote": trades * 0.01 * price,
            "n_trades": trades.astype(np.int64),
            "taker_buy_base": trades * 0.005,
            "taker_buy_quote": trades * 0.005 * price,
        }
    ).with_columns(pl.col("ts_open").cast(pl.Datetime("us", "UTC")))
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


@pytest.mark.parametrize("start", [utc(2023, 3, 1), utc(2024, 3, 1)])
def test_exp_0004_pipeline_runs_on_synthetic_market(
    start: datetime, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mod = _load_script()
    sec = synthetic_seconds(start, 2 * 86_400, seed=5)
    bars = minute_bars_from_seconds(sec)
    decision = (bars.get_column("ts_open").dt.epoch("s") + 60).to_numpy().astype(np.int64)
    tab = contract_table(SecondPrices.from_klines(sec), decision, mod.TIMING)
    res = mod.evaluate_asset("BTCUSDT", bars, tab)
    assert set(res["strategies"]) == {"SR01", "SIMPLE_REVERSAL", "MOMENTUM_5M"}
    sr = res["strategies"]["SR01"]["300"]
    assert {
        "lat1_STRICT_NON_OVERLAP",
        "lat0_STRICT_NON_OVERLAP",
        "lat1_VWAP5_NON_OVERLAP",
        "lat1_STRICT_FULL_FREQUENCY",
        "diagnostics",
    } <= set(sr)
    conf = mod.confirmatory({"BTCUSDT": res, "ETHUSDT": res})
    assert len(conf["p_holm"]) == 6
    assert all(
        v["verdict"] in {"SUPPORTED", "REFUTED", "INCONCLUSIVE"} for v in conf["verdicts"].values()
    )
    monkeypatch.setattr(mod, "OUT_MD", tmp_path / "r.md")
    mod.write_report(
        {
            "run_at": "x",
            "code_version": "x",
            "config_version": "x",
            "confirmatory": conf,
            "results": {"BTCUSDT": res},
            "constraints": ["sintético"],
        }
    )
    assert (tmp_path / "r.md").read_text().startswith("# ORACLE-SR-01")
    # Determinismo: misma entrada → mismos resultados, incluidos los bootstrap (JSON canónico:
    # la igualdad directa de diccionarios falla con NaN porque NaN != NaN)
    again = mod.evaluate_asset("BTCUSDT", bars, tab)
    assert json.dumps(again, sort_keys=True, default=float) == json.dumps(
        res, sort_keys=True, default=float
    )

"""M010.1: evaluador C25 con el meta-modelo congelado — hashes, identidad con el canal original,
invariancia de prefijo y estado DATOS_INSUFICIENTES. Se omite si los artefactos locales no están."""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
import exp_0007_confirmation as C7  # noqa: E402, N812
from m010_c25 import C25Evaluator  # noqa: E402

MODELS = ROOT / "data" / "derived" / "models" / "EXP-0006_META_REV_Z_k5_900.joblib"
pytestmark = pytest.mark.skipif(not MODELS.exists(), reason="artefactos congelados no disponibles")


def candles(
    n: int, seed: int, jumps: dict[int, float], gap: tuple[int, int] | None = None
) -> pl.DataFrame:
    rng = np.random.default_rng(seed)
    r = 0.0008 * rng.standard_normal(n)
    for i, j in jumps.items():
        r[i] += j
    c = 2000 * np.exp(np.cumsum(r))
    o = np.r_[c[0], c[:-1]]
    t0 = datetime(2026, 1, 5, tzinfo=UTC)
    v = 50 + 10 * rng.random(n)
    df = pl.DataFrame(
        {
            "ts_open": pl.Series(
                [t0 + timedelta(minutes=i) for i in range(n)], dtype=pl.Datetime("us", "UTC")
            ),
            "open": o,
            "high": np.maximum(o, c) * 1.0003,
            "low": np.minimum(o, c) * 0.9997,
            "close": c,
            "volume_base": v,
            "volume_quote": v * c,
            "n_trades": np.full(n, 100, dtype=np.int64),
            "taker_buy_base": v * (0.4 + 0.2 * rng.random(n)),
            "taker_buy_quote": v * c * 0.5,
        }
    )
    if gap:
        df = df.filter((pl.int_range(pl.len()) < gap[0]) | (pl.int_range(pl.len()) >= gap[1]))
    return df


@pytest.fixture(scope="module")
def ev() -> C25Evaluator:
    return C25Evaluator()


def test_hash_mismatch_is_refused() -> None:
    with pytest.raises(RuntimeError, match="SHA-256"):
        C25Evaluator(expected_sha256="0" * 64)


def test_identical_to_frozen_direction_and_prefix_invariant(ev: C25Evaluator) -> None:
    n = 1500
    jumps = {k: (0.012 if k % 2 else -0.012) for k in range(500, 1400, 37)}
    eth, btc = candles(n, 1, jumps), candles(n, 2, {})
    fs = ev.frames(eth, btc)
    dec = ev.decide(fs)
    x, names = ev.matrix(fs)
    d0, _ = C7.direction(ev.c, fs["ETHUSDT"], x, ev.spec, names)
    assert np.array_equal(dec.get_column("decision").to_numpy(), d0)
    assert set(dec.get_column("status").unique().to_list()) <= {
        "ACEPTADA",
        "RECHAZADA",
        "DATOS_INSUFICIENTES",
        "SIN_EVENTO",
    }
    evs = dec.filter(pl.col("status").is_in(["ACEPTADA", "RECHAZADA"]))
    assert evs.height > 5
    for t in evs.get_column("signal_ts").to_list()[:4]:
        cut = {
            a: df.filter(pl.col("ts_open").dt.epoch("s") < t) for a, df in (("e", eth), ("b", btc))
        }
        d2 = (
            ev.decide(ev.frames(cut["e"], cut["b"]))
            .filter(pl.col("signal_ts") == t)
            .row(0, named=True)
        )
        d1 = dec.filter(pl.col("signal_ts") == t).row(0, named=True)
        assert d1["status"] == d2["status"] and d1["p"] == d2["p"]


def test_gap_gives_insufficient_data(ev: C25Evaluator) -> None:
    n = 1200
    eth = candles(n, 3, {705: 0.03}, gap=(690, 700))  # salto fuerte poco después de un hueco
    btc = candles(n, 4, {})
    dec = ev.decide(ev.frames(eth, btc))
    assert (dec.get_column("status") == "DATOS_INSUFICIENTES").any()

"""M009: motor independiente ETH TREND — sin anticipación (invariancia de prefijo), stop intravela,
signo del funding y filtro BTC."""

from __future__ import annotations

import numpy as np
import pytest

from oracle.futures.ethtrend import V8, V81, simulate

T0 = 1_577_836_800  # 2020-01-01


def bars(
    n_h: int,
    drift: float,
    seed: int,
    shock: tuple[int, float] | None = None,
    noise: float = 0.004,
) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(drift + noise * rng.standard_normal(n_h)))
    if shock:
        c[shock[0] :] *= shock[1]
    o = np.r_[c[0], c[:-1]]
    return {
        "t": T0 + 3600 * np.arange(n_h),
        "o": o,
        "h": np.maximum(o, c) * 1.001,
        "l": np.minimum(o, c) * 0.999,
        "c": c,
    }


def btc8(n_h: int, up: bool) -> dict[str, np.ndarray]:
    t = T0 + 3600 * np.arange(0, n_h, 8)
    c = np.linspace(100, 200, t.size) if up else np.linspace(200, 100, t.size)
    return {"t": t, "c": c}


def test_prefix_invariance_no_lookahead() -> None:
    n = 24 * 400
    e = bars(n, 0.0004, 1)
    b = btc8(n, True)
    full = simulate(V81, e, b, {}, T0 + 86400 * 60, T0 + 3600 * n)
    cut = T0 + 3600 * (n - 24 * 120)
    e2 = {k: v[: n - 24 * 120] for k, v in e.items()}
    part = simulate(V81, e2, b, {}, T0 + 86400 * 60, cut)
    done = [t for t in part["trades"] if t["exit_ts"] < cut - 8 * 3600]
    assert done and done == full["trades"][: len(done)]


def test_stop_fills_intrabar_and_btc_filter_blocks() -> None:
    n = 24 * 300
    e = bars(n, 0.0003, 2, shock=(24 * 250 + 3, 0.80), noise=0.0005)  # caída del 20 % en una hora
    res = simulate(V8, e, btc8(n, True), {}, T0 + 86400 * 60, T0 + 3600 * n)
    i = 24 * 250 + 3
    hit = [t for t in res["trades"] if t["reason"] == "stop" and t["exit_ts"] == int(e["t"][i])]
    assert hit and hit[0]["exit_px"] < e["o"][i]  # se llena en el stop, por debajo de la apertura
    none = simulate(V8, e, btc8(n, False), {}, T0 + 86400 * 60, T0 + 3600 * n)
    assert none["trades"] == [] and none["final"] == pytest.approx(100.0)


def test_long_pays_positive_funding() -> None:
    n = 24 * 200
    e = bars(n, 0.0006, 3)
    fund = {int(t): 0.001 for t in e["t"] if int(t) % (8 * 3600) == 0}
    a = simulate(V8, e, btc8(n, True), fund, T0 + 86400 * 60, T0 + 3600 * n)
    z = simulate(V8, e, btc8(n, True), {}, T0 + 86400 * 60, T0 + 3600 * n)
    assert sum(t["funding"] for t in a["trades"]) > 0 and a["final"] < z["final"]

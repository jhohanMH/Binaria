"""M009: análisis secuencial siempre válido y libro prospectivo con cadena de hashes."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from oracle.binary import ledger
from oracle.binary.sequential import breakeven, confidence_sequence, e_value, monitor


def test_breakeven_payout_080() -> None:
    assert breakeven(0.80) == pytest.approx(1 / 1.8)


def test_e_value_is_supermartingale_under_null_by_simulation() -> None:
    """Con p = p0, la frecuencia de cruzar 1/α en algún momento (hasta n = 400) es ≤ α."""
    rng = np.random.default_rng(1)
    p0, alpha, hits = breakeven(0.80), 0.10, 0
    for _ in range(300):
        x = rng.random(400) < p0
        w = np.cumsum(x)
        n = np.arange(1, 401)
        if any(
            e_value(int(a), int(b - a), p0) >= 1 / alpha
            for a, b in zip(w[::20], n[::20], strict=True)
        ):
            hits += 1
    assert hits / 300 <= alpha + 0.03


def test_e_value_grows_with_a_real_edge_and_cs_covers() -> None:
    p0 = breakeven(0.80)
    assert e_value(700, 300, p0) > 1e6
    lo, hi = confidence_sequence(620, 380, 0.05)
    assert lo < 0.62 < hi and hi - lo < 0.15
    m = monitor(40, 60)
    assert m["state"] in ("EN_CURSO", "SIN_VENTAJA_SECUENCIAL")


def test_ledger_chain_detects_tampering(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    assert ledger.append(p, [{"key": "a", "v": 1}, {"key": "b", "v": 2}]) == 2
    assert ledger.append(p, [{"key": "a", "v": 9}]) == 0  # nunca se reescribe
    ledger.verify(p)
    rows = [json.loads(x) for x in p.read_text().splitlines()]
    rows[0]["v"] = 5
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    with pytest.raises(ledger.LedgerError):
        ledger.verify(p)

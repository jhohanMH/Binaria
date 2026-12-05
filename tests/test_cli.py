from __future__ import annotations

import json
from pathlib import Path

import pytest

from oracle.cli import main


def test_doctor(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--root", str(project), "doctor"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["live_trading_enabled"] is False
    assert out["assets"]["OTC"] == {"EURUSD_OTC": "BLOCKED"}
    assert out["protected_windows"]["OTC"] is None
    assert out["protected_windows"]["REAL"]["HISTORICAL_BLIND_HOLDOUT"][3] == 0  # sin accesos
    assert out["licensed_sources"]["binance_vision"] == ["METHODOLOGY", "HISTORICAL_RESEARCH"]


def test_sample_size(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        main(
            [
                "--root",
                str(project),
                "sample-size",
                "--payout",
                "0.8",
                "--edge",
                "0.02",
                "--tests",
                "100",
            ]
        )
        == 0
    )
    out = json.loads(capsys.readouterr().out)
    assert out["breakeven_win_probability"] == pytest.approx(0.555556, abs=1e-6)
    assert out["independent_trades_required"] > 10_000


def test_hypotheses_seed_is_idempotent(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    seed = str(project / "knowledge/hypotheses/initial_hypotheses.yaml")
    assert main(["--root", str(project), "hypotheses", "seed", "--file", seed]) == 0
    assert "añadidas: 15" in capsys.readouterr().out
    assert main(["--root", str(project), "hypotheses", "seed", "--file", seed]) == 0
    assert "añadidas: 0" in capsys.readouterr().out
    assert main(["--root", str(project), "hypotheses", "list"]) == 0
    assert capsys.readouterr().out.count("PROPUESTA") == 15

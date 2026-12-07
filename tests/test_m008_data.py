"""M008: tramos de archivos diarios para los meses sin archivo mensual publicado todavía."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))
import m008_data as d8


def test_day_runs_splits_on_missing_days() -> None:
    days = ["2026-11-01", "2026-11-02", "2026-11-04", "2026-11-05", "2026-11-30"]
    assert d8.day_runs(days) == [
        ("2026-11-01", "2026-11-02"),
        ("2026-11-04", "2026-11-05"),
        ("2026-11-30", "2026-11-30"),
    ]
    assert d8.day_runs([]) == []
    assert d8.day_runs(["2026-10-31", "2026-11-01"]) == [("2026-10-31", "2026-11-01")]


def test_months_inclusive() -> None:
    assert d8._months("2024-11", "2025-02") == ["2024-11", "2024-12", "2025-01", "2025-02"]

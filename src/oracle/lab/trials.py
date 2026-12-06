"""Registro de ensayos (multiplicidad): toda configuración evaluada se anota, guste o no."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class TrialLedger:
    def __init__(self, path: Path, experiment: str) -> None:
        self.path = path
        self.experiment = experiment
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._n = sum(1 for _ in self.path.open(encoding="utf-8")) if self.path.exists() else 0

    @property
    def count(self) -> int:
        return self._n

    def log(self, **fields: Any) -> int:
        self._n += 1
        rec = {
            "trial": self._n,
            "experiment": self.experiment,
            "ts": datetime.now(UTC).isoformat(),
            **fields,
        }
        with self.path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False, default=float) + "\n")
        return self._n

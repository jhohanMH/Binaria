"""AUD-0007 — Velas de 1 min construidas desde velas de 1 s frente a velas de 1 min publicadas por
Binance. Solo semana sandbox (propósito metodológico). Verifica minute_bars_from_seconds.

Uso: uv run python audits/scripts/aud0007_minute_from_seconds.py
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import polars as pl

from oracle.domain import UseCase
from oracle.simulation.bars import minute_bars_from_seconds
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[2]
SEC = json.loads((ROOT / "experiments/results/EXP-0003_inputs.json").read_text())
MIN = {
    "BTCUSDT": "real_bars.BTCUSDT.a8b84e2188a27755",
    "ETHUSDT": "real_bars.ETHUSDT.68b1e788548817c8",
}
OUT = ROOT / "audits" / "evidence" / "AUD-0007_minute_from_seconds.json"


def main() -> None:
    ws = Workspace.open(ROOT)
    res = {}
    for sym in ("BTCUSDT", "ETHUSDT"):
        sec = ws.datasets.load(SEC[sym], purpose="methodology", use=UseCase.METHODOLOGY)
        pub = ws.datasets.load(MIN[sym], purpose="methodology", use=UseCase.METHODOLOGY)
        mine = minute_bars_from_seconds(sec)
        j = pub.join(mine, on="ts_open", how="full", suffix="_1s", coalesce=True)
        both = j.filter(pl.col("open").is_not_null() & pl.col("open_1s").is_not_null())
        r = {
            "published_minutes": pub.height,
            "built_minutes": mine.height,
            "compared": both.height,
            "published_without_built": int(j["open_1s"].null_count()),
            "built_without_published": int(j["open"].null_count()),
        }
        for c in ("open", "high", "low", "close", "n_trades"):
            r[f"{c}_mismatches"] = both.filter(pl.col(c) != pl.col(f"{c}_1s")).height
        r["volume_max_abs_diff"] = float(
            both.select((pl.col("volume_base") - pl.col("volume_base_1s")).abs().max()).item()
        )
        zero = pub.filter(pl.col("n_trades") == 0).height
        r["published_minutes_with_zero_trades"] = zero
        res[sym] = r
    OUT.write_text(
        json.dumps(
            {
                "audit": "AUD-0007",
                "run_at": datetime.now(UTC).isoformat(),
                "code_version": code_version(ROOT),
                "results": res,
            },
            indent=2,
        )
    )
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()

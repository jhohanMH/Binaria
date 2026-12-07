"""M009 — Ingesta auditada de ETHUSDT y BTCUSDT (perpetuo: velas 1 h, funding, prima; spot: velas 1 h)
para la auditoría ETH TREND (docs/research/PROTOCOL_M009_ETH_TREND_AUDIT.md).
Registro propio: experiments/results/M009_eth_inputs.json (no toca los de M007/M008).
Uso: uv run --no-sync python experiments/m009_eth_data.py [--start 2025-02 --end 2026-11]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m007_data as d7
import m008_data as d8

from oracle.ingestion.pipeline import ingest_binance, ingest_binance_um
from oracle.storage.raw_store import IntegrityError
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / "experiments" / "results" / "M009_eth_inputs.json"
WINDOWS = ("CONFIRMATION_RESERVE_2025", "HISTORICAL_BLIND_HOLDOUT")
REASON = "M009: auditoría/reproducción ETH TREND (PROTOCOL_M009_ETH_TREND_AUDIT); ETH/BTC ya usados"


def _last(hi: str) -> date:
    y, m = int(hi[:4]), int(hi[5:])
    return date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2025-02")
    ap.add_argument("--end", default="2026-11")
    a = ap.parse_args()
    done = json.loads(REG.read_text()) if REG.exists() else {}

    def save(key: str, man: object) -> None:
        done[key] = {"dataset_id": man.dataset_id, "rows": man.n_rows}  # type: ignore[attr-defined]
        REG.write_text(json.dumps(done, indent=1, sort_keys=True) + "\n")
        print(key, "→", done[key], flush=True)

    for sym in ("ETHUSDT", "BTCUSDT"):
        for kind in ("klines", "funding", "premium"):
            for lo, hi in d7.ranges(d7.months_available(sym, kind), a.start, a.end):
                key = f"{sym}_PERP|{kind}|{lo}|{hi}"
                if key in done:
                    continue
                man = ingest_binance_um(
                    Workspace.open(ROOT),
                    asset=f"{sym}_PERP",
                    kind=d7.KINDS[kind][0],  # type: ignore[arg-type]
                    start=date(int(lo[:4]), int(lo[5:]), 1),
                    end=_last(hi),
                    interval="1h",
                    allow_windows=WINDOWS,
                    reason=REASON,
                )
                save(key, man)
        monthly = d8.months_available(sym)

        def spot(lo: str, hi: str, sym: str = sym) -> None:
            key = f"{sym}|spot_klines|{lo}|{hi}"
            if key not in done:
                save(
                    key,
                    ingest_binance(
                        Workspace.open(ROOT),
                        symbol=sym,
                        data_type="klines",
                        start=date(int(lo[:4]), int(lo[5:]), 1),
                        end=_last(hi),
                        interval="1h",
                        allow_windows=WINDOWS,
                        reason=REASON,
                        monthly=True,
                    ),
                )

        for lo, hi in d7.ranges(monthly, a.start, a.end):
            try:
                spot(lo, hi)
            except IntegrityError as e:  # regla M008: mes a mes; los meses defectuosos se excluyen
                for m in d8._months(lo, hi):
                    try:
                        spot(m, m)
                    except IntegrityError as e2:
                        done[f"{sym}|spot_klines|{m}|{m}"] = {
                            "dataset_id": None,
                            "excluded": str(e2),
                        }
                        REG.write_text(json.dumps(done, indent=1, sort_keys=True) + "\n")
                        print(sym, m, "EXCLUIDO", e2, "(rango:", e, ")", flush=True)
        for m in d8._months(a.start, a.end):
            if m in monthly:
                continue
            for lo, hi in d8.day_runs(d8.days_available(sym, m)):
                key = f"{sym}|spot_klines|{lo}|{hi}"
                if key not in done:
                    save(
                        key,
                        ingest_binance(
                            Workspace.open(ROOT),
                            symbol=sym,
                            data_type="klines",
                            start=date.fromisoformat(lo),
                            end=date.fromisoformat(hi),
                            interval="1h",
                            allow_windows=WINDOWS,
                            reason=REASON,
                        ),
                    )


if __name__ == "__main__":
    main()

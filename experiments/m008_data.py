"""M008 — Ingesta gobernada de velas SPOT de 1 h (Binance Vision, solo investigación) para la pata
larga del carry cubierto. Reanudable y apta para varios procesos (registro con candado).

Uso: uv run python experiments/m008_data.py --symbols A,B --start 2022-01 --end 2025-01
     [--allow VENTANAS --reason TEXTO]
Registro: experiments/results/M008_inputs.json (clave "SYM|spot_klines|desde|hasta").
"""

from __future__ import annotations

import argparse
import fcntl
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m007_data as d7

from oracle.ingestion.pipeline import ingest_binance
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "experiments" / "results" / "M008_inputs.json"
LOCK = INPUTS.with_suffix(".lock")
MARKETS = ROOT / "config" / "markets.yaml"


def ensure_spot(sym: str) -> None:
    text = MARKETS.read_text(encoding="utf-8")
    if re.search(rf"^\s*- asset: {sym}\s*$", text, re.M):
        return
    block = (
        f"  - asset: {sym}\n"
        f"    display: {sym[:-4]}/USDT spot (cobertura del carry M008)\n"
        "    source: binance_vision\n"
        "    venue: BINANCE_SPOT\n"
        "    price_type: LAST_TRADE\n"
        "    volume_type: EXCHANGE_TRADED_BASE\n"
        "    price_decimals: 8\n"
        "    verification: VERIFIED\n"
        f"    license: {d7.LICENSE}\n"
    )
    with LOCK.open("w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        text = MARKETS.read_text(encoding="utf-8")
        if not re.search(rf"^\s*- asset: {sym}\s*$", text, re.M):
            MARKETS.write_text(text.replace("\nOTC:", "\n" + block + "\nOTC:", 1), encoding="utf-8")
        fcntl.flock(lk, fcntl.LOCK_UN)


def months_available(sym: str) -> list[str]:
    q = urllib.parse.urlencode({"prefix": f"data/spot/monthly/klines/{sym}/1h/"})
    time.sleep(1.0)
    req = urllib.request.Request(
        f"{d7.LIST_URL}?{q}", headers={"User-Agent": "ORACLE-research/0.1"}
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read().decode()
    return sorted(set(re.findall(r"-(\d{4}-\d{2})\.zip</Key>", body)))


def load_done() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(INPUTS.read_text()) if INPUTS.exists() else {}
    return data


def record(key: str, value: dict[str, Any]) -> None:
    with LOCK.open("w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        done = load_done()
        done[key] = value
        tmp = INPUTS.with_suffix(".tmp")
        tmp.write_text(json.dumps(done, indent=1, sort_keys=True) + "\n")
        tmp.replace(INPUTS)
        fcntl.flock(lk, fcntl.LOCK_UN)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", required=True)
    ap.add_argument("--start", default="2022-01")
    ap.add_argument("--end", default="2025-01")
    ap.add_argument("--allow", default="")
    ap.add_argument("--reason", default="")
    a = ap.parse_args()
    allow = tuple(w for w in a.allow.split(",") if w)
    for sym in [s for s in a.symbols.split(",") if s]:
        ensure_spot(sym)
        for lo, hi in d7.ranges(months_available(sym), a.start, a.end):
            key = f"{sym}|spot_klines|{lo}|{hi}"
            if key in load_done():
                continue
            ws = Workspace.open(ROOT)
            y1, m1 = int(hi[:4]), int(hi[5:])
            last = date(y1 + (m1 == 12), m1 % 12 + 1, 1).toordinal() - 1
            man = ingest_binance(
                ws,
                symbol=sym,
                data_type="klines",
                start=date(int(lo[:4]), int(lo[5:]), 1),
                end=date.fromordinal(last),
                interval="1h",
                allow_windows=allow,
                reason=a.reason or None,
            )
            record(key, {"dataset_id": man.dataset_id, "rows": man.n_rows})
            print(f"{key} → {man.dataset_id} ({man.n_rows} filas)", flush=True)


if __name__ == "__main__":
    main()

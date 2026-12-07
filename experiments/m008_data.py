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
from oracle.storage.raw_store import IntegrityError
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


def days_available(sym: str, month: str) -> list[str]:
    """Días con archivo DIARIO de velas spot de 1 h en ``month`` (AAAA-MM)."""
    q = urllib.parse.urlencode({"prefix": f"data/spot/daily/klines/{sym}/1h/{sym}-1h-{month}-"})
    time.sleep(1.0)
    req = urllib.request.Request(
        f"{d7.LIST_URL}?{q}", headers={"User-Agent": "ORACLE-research/0.1"}
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read().decode()
    return sorted(set(re.findall(r"-(\d{4}-\d{2}-\d{2})\.zip</Key>", body)))


def day_runs(days: list[str]) -> list[tuple[str, str]]:
    """Tramos de días consecutivos (AAAA-MM-DD) → [(primero, último), ...]."""
    out: list[tuple[str, str]] = []
    for d in sorted(days):
        if (
            out
            and date.fromisoformat(d).toordinal() == date.fromisoformat(out[-1][1]).toordinal() + 1
        ):
            out[-1] = (out[-1][0], d)
        else:
            out.append((d, d))
    return out


def _ingest_days(sym: str, lo: str, hi: str, allow: tuple[str, ...], reason: str) -> None:
    key = f"{sym}|spot_klines|{lo}|{hi}"
    if key in load_done():
        return
    man = ingest_binance(
        Workspace.open(ROOT),
        symbol=sym,
        data_type="klines",
        start=date.fromisoformat(lo),
        end=date.fromisoformat(hi),
        interval="1h",
        allow_windows=allow,
        reason=reason or None,
    )
    record(key, {"dataset_id": man.dataset_id, "rows": man.n_rows, "files": "diarios"})
    print(f"{key} → {man.dataset_id} ({man.n_rows} filas, diarios)", flush=True)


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


def _months(lo: str, hi: str) -> list[str]:
    out, (y, m) = [], (int(lo[:4]), int(lo[5:]))
    while f"{y:04d}-{m:02d}" <= hi:
        out.append(f"{y:04d}-{m:02d}")
        y, m = y + (m == 12), m % 12 + 1
    return out


def _ingest(sym: str, lo: str, hi: str, allow: tuple[str, ...], reason: str) -> None:
    key = f"{sym}|spot_klines|{lo}|{hi}"
    if key in load_done():
        return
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
        reason=reason or None,
        monthly=True,
    )
    record(key, {"dataset_id": man.dataset_id, "rows": man.n_rows})
    print(f"{key} → {man.dataset_id} ({man.n_rows} filas)", flush=True)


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
        monthly = months_available(sym)
        # Regla M008: un mes del rango sin archivo MENSUAL todavía (Vision lo publica días después
        # de cerrar el mes) se ingiere con sus archivos DIARIOS, por tramos de días consecutivos.
        if monthly:
            for m in _months(max(a.start, monthly[0]), a.end):
                if m not in monthly:
                    for lo, hi in day_runs(days_available(sym, m)):
                        _ingest_days(sym, lo, hi, allow, a.reason)
        for lo, hi in d7.ranges(monthly, a.start, a.end):
            try:
                _ingest(sym, lo, hi, allow, a.reason)
            except IntegrityError as e:
                # Regla M008: un rango que no supera la verificación de integridad se ingiere mes
                # a mes; los meses defectuosos se registran y se EXCLUYEN (no se reparan).
                print(f"{sym} {lo}…{hi}: {e} → mes a mes", flush=True)
                for m in _months(lo, hi):
                    try:
                        _ingest(sym, m, m, allow, a.reason)
                    except IntegrityError as e2:
                        record(
                            f"{sym}|spot_klines|{m}|{m}",
                            {"dataset_id": None, "rows": 0, "excluded": f"integridad: {e2}"},
                        )
                        print(f"{sym} {m}: EXCLUIDO ({e2})", flush=True)


if __name__ == "__main__":
    main()

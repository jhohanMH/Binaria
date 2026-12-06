"""M007 — Ingesta gobernada (RAW inmutable, SHA-256, manifiestos, validadores) del universo multiactivo.

Para cada símbolo: velas de 1 h, funding y prima horaria de Binance Vision en [desde, hasta] por
meses, solo con los meses que existen (los retirados terminan antes). Por defecto el tramo es
DEV + SELECCIÓN: 2022-01 … 2025-01 (sin ventanas protegidas salvo la semana sandbox 2024-W01,
que la carga excluye). La confirmación usa otro tramo, con acceso auditado, solo tras el congelamiento.

Uso: uv run python experiments/m007_data.py [--symbols A,B] [--kinds klines,funding,premium]
     [--start 2022-01] [--end 2025-01] [--allow WINDOW --reason TEXTO]
Reanudable: experiments/results/M007_inputs.json guarda lo ya ingerido y no se repite.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

from oracle.ingestion.pipeline import ingest_binance_um
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "experiments" / "results" / "M007_inputs.json"
UNIVERSE = ROOT / "experiments" / "results" / "M007_universe.json"
MARKETS = ROOT / "config" / "markets.yaml"
LIST_URL = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
KINDS = {
    "klines": ("klines_monthly", "monthly/klines/{s}/1h/"),
    "funding": ("fundingRate_monthly", "monthly/fundingRate/{s}/"),
    "premium": ("premiumIndexKlines_monthly", "monthly/premiumIndexKlines/{s}/1h/"),
}
LICENSE = (
    '"Binance Vision Dataset Terms (CC BY-NC-SA 4.0): solo investigación no comercial; §4.2 '
    'prohíbe ejecución en vivo"'
)


def ensure_market(sym: str) -> None:
    asset = f"{sym}_PERP"
    text = MARKETS.read_text(encoding="utf-8")
    if re.search(rf"^\s*- asset: {asset}\s*$", text, re.M):
        return
    block = (
        f"  - asset: {asset}\n"
        f"    display: {sym[:-4]}/USDT perpetuo USD-M (universo M007)\n"
        "    source: binance_vision\n"
        "    venue: BINANCE_USDM_FUTURES\n"
        "    price_type: LAST_TRADE\n"
        "    volume_type: EXCHANGE_TRADED_BASE\n"
        "    price_decimals: 8\n"
        "    verification: VERIFIED\n"
        f"    license: {LICENSE}\n"
    )
    marker = "\nOTC:"
    if marker not in text:
        raise SystemExit("markets.yaml sin sección OTC: no sé dónde insertar")
    text = text.replace(marker, "\n" + block + marker, 1)
    MARKETS.write_text(text, encoding="utf-8")


def months_available(sym: str, kind: str) -> list[str]:
    prefix = "data/futures/um/" + KINDS[kind][1].format(s=sym)
    q = urllib.parse.urlencode({"prefix": prefix})
    time.sleep(1.0)
    req = urllib.request.Request(f"{LIST_URL}?{q}", headers={"User-Agent": "ORACLE-research/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read().decode()
    return sorted(set(re.findall(r"-(\d{4}-\d{2})\.zip</Key>", body)))


def ranges(months: list[str], lo: str, hi: str) -> list[tuple[str, str]]:
    ms = [m for m in months if lo <= m <= hi]
    out: list[tuple[str, str]] = []
    for m in ms:
        y, mo = int(m[:4]), int(m[5:])
        if out:
            py, pm = int(out[-1][1][:4]), int(out[-1][1][5:])
            if (py * 12 + pm) + 1 == y * 12 + mo:
                out[-1] = (out[-1][0], m)
                continue
        out.append((m, m))
    return out


LOCK = INPUTS.with_suffix(".lock")


def load_done() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(INPUTS.read_text()) if INPUTS.exists() else {}
    return data


def record(key: str, value: dict[str, Any]) -> None:
    """Añade una entrada al registro con candado: varios procesos de ingesta pueden convivir."""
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
    ap.add_argument("--symbols", default="")
    ap.add_argument("--kinds", default="klines,funding,premium")
    ap.add_argument("--start", default="2022-01")
    ap.add_argument("--end", default="2025-01")
    ap.add_argument("--allow", default="")
    ap.add_argument("--reason", default="")
    a = ap.parse_args()
    syms = (
        [s for s in a.symbols.split(",") if s]
        if a.symbols
        else json.loads(UNIVERSE.read_text())["universe"]
    )
    ws = Workspace.open(ROOT)
    allow = tuple(w for w in a.allow.split(",") if w)
    for sym in syms:
        ensure_market(sym)
        for kind in a.kinds.split(","):
            avail = months_available(sym, kind)
            for lo, hi in ranges(avail, a.start, a.end):
                key = f"{sym}_PERP|{kind}|{lo}|{hi}"
                if key in load_done():
                    continue
                y0, m0 = int(lo[:4]), int(lo[5:])
                y1, m1 = int(hi[:4]), int(hi[5:])
                ws = Workspace.open(ROOT)  # recarga markets.yaml
                man = ingest_binance_um(
                    ws,
                    asset=f"{sym}_PERP",
                    kind=KINDS[kind][0],  # type: ignore[arg-type]
                    start=date(y0, m0, 1),
                    end=date(y1, m1, 28),
                    interval="1h",
                    allow_windows=allow,
                    reason=a.reason or None,
                )
                record(key, {"dataset_id": man.dataset_id, "rows": man.n_rows})
                print(f"{key} → {man.dataset_id} ({man.n_rows} filas)", flush=True)


if __name__ == "__main__":
    main()

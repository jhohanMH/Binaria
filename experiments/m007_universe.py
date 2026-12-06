"""M007 — Universo multiactivo SIN sesgo de supervivencia, definido con datos ANTERIORES al periodo DEV.

Regla (prerregistro M007 §2; se fija antes de ver ningún rendimiento):
1. Candidatos: todos los símbolos USDⓈ-M de Binance Vision (incluidos los ya retirados) que terminan
   en USDT, salvo bases estables (USDC, BUSD, TUSD, USDP, DAI, FDUSD, USDE, PYUSD, EUR, GBP) y
   contratos índice (BTCDOMUSDT, DEFIUSDT).
2. Deben tener el archivo mensual de velas de 1 h de 2021-12 (cotizaban antes de empezar DEV) con
   ≥ 700 de 744 velas.
3. Se ordenan por volumen en USDT de 2021-12 y entran los 30 primeros.
Solo se leen velas de 2021-12: precio y volumen previos a la muestra, ningún resultado de estrategia.

Los archivos se guardan sin modificar en data/raw/m007_universe_scan/ con su SHA-256. Escribe
experiments/results/M007_universe.json. Reanudable: no repite lo ya descargado.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "m007_universe_scan"
OUT = ROOT / "experiments" / "results" / "M007_universe.json"
LIST_URL = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
FILE_URL = "https://data.binance.vision/data/futures/um/monthly/klines/{s}/1h/{s}-1h-2021-12.zip"
UA = "ORACLE-research/0.1"
STABLE = ("USDC", "BUSD", "TUSD", "USDP", "DAI", "FDUSD", "USDE", "PYUSD", "EUR", "GBP")
INDEX = {"BTCDOMUSDT", "DEFIUSDT"}
TOP_N, MIN_BARS = 30, 700


def http_get(url: str) -> bytes | None:
    for attempt in range(5):
        time.sleep(1.0)  # cortesía: ≥ 1 s entre peticiones
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                data: bytes = r.read()
                return data
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code in (418, 429):
                raise SystemExit(f"límite de peticiones: {url}") from e
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(2**attempt)
    raise SystemExit(f"no se pudo descargar {url}")


def list_symbols() -> list[str]:
    syms, marker = [], ""
    while True:
        q = {"delimiter": "/", "prefix": "data/futures/um/monthly/klines/"}
        if marker:
            q["marker"] = marker
        body = http_get(LIST_URL + "?" + urllib.parse.urlencode(q))
        assert body is not None
        text = body.decode()
        found = re.findall(r"<Prefix>data/futures/um/monthly/klines/([^/<]+)/</Prefix>", text)
        syms += found
        if "<IsTruncated>true</IsTruncated>" not in text or not found:
            break
        marker = f"data/futures/um/monthly/klines/{found[-1]}/"
    return sorted(set(syms))


def eligible(sym: str) -> bool:
    # Los símbolos con caracteres no ASCII (memes listados en 2025) no pueden tener datos de
    # 2021-12; se descartan aquí porque su URL no es ASCII.
    if not (sym.isascii() and sym.isalnum()) or not sym.endswith("USDT") or sym in INDEX:
        return False
    base = sym[: -len("USDT")]
    return base not in STABLE and base != ""


def scan(sym: str) -> dict[str, Any] | None:
    path = RAW / f"{sym}-1h-2021-12.zip"
    miss = RAW / f"{sym}.missing"
    if miss.exists():
        return None
    if not path.exists():
        data = http_get(FILE_URL.format(s=sym))
        if data is None:
            miss.write_text("404\n")
            return None
        path.write_bytes(data)
    data = path.read_bytes()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        rows = list(csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8")))
    if rows and not rows[0][0].isdigit():
        rows = rows[1:]  # cabecera
    qv = sum(float(r[7]) for r in rows)
    return {
        "symbol": sym,
        "bars": len(rows),
        "quote_volume_2021_12": qv,
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    lst = RAW / "symbols_listing.json"
    if lst.exists():
        syms = json.loads(lst.read_text())
    else:
        syms = list_symbols()
        lst.write_text(json.dumps(syms))
    cands = [s for s in syms if eligible(s)]
    print(f"{len(syms)} símbolos en Vision; {len(cands)} candidatos USDT no estables", flush=True)
    rows = []
    for k, s in enumerate(cands):
        r = scan(s)
        if r:
            rows.append(r)
        if k % 50 == 0:
            print(f"  {k}/{len(cands)} revisados, {len(rows)} con 2021-12", flush=True)
    ok = sorted(
        (r for r in rows if r["bars"] >= MIN_BARS),
        key=lambda r: r["quote_volume_2021_12"],
        reverse=True,
    )
    out = {
        "rule": "Top 30 por volumen USDT de 2021-12 entre perpetuos USDT de Vision (con retirados), "
        "sin estables ni índices, con ≥ 700 velas de 1 h en 2021-12",
        "listing_symbols": len(syms),
        "candidates_checked": len(cands),
        "with_2021_12": len(rows),
        "universe": [r["symbol"] for r in ok[:TOP_N]],
        "table": ok,
        "excluded_low_bars": [r for r in rows if r["bars"] < MIN_BARS],
        "written_at": datetime.now(UTC).isoformat(),
    }
    OUT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print("UNIVERSO:", out["universe"])


if __name__ == "__main__":
    main()

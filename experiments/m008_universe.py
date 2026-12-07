"""M008 — Universo NUEVO para la confirmación del carry cubierto (regla fijada antes de ver
rendimientos; solo usa existencia de archivos y volumen de 2024-12, previo a la confirmación).

Regla:
1. Perpetuos USDT de Binance Vision (incluidos los retirados después), sin bases estables ni índices,
   sin contratos multiplicados (prefijo 1000…: su par spot tiene otra escala) y FUERA del universo
   M007 (sus datos 2025-2026 ya se usaron) y sin BTC/ETH.
2. Con archivo mensual de velas de 1 h del perpetuo en 2023-12 (cotizaba antes de 2024) y en 2024-12.
3. Con par SPOT USDT en Binance Vision con velas de 1 h en 2024-12 (para la cobertura).
4. Los 20 de mayor volumen en USDT del perpetuo en 2024-12.
Escribe experiments/results/M008_universe.json; archivos sin modificar en data/raw/m008_universe_scan/.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sys
import urllib.parse
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m007_universe as u7

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "m008_universe_scan"
OUT = ROOT / "experiments" / "results" / "M008_universe.json"
UM = "https://data.binance.vision/data/futures/um/monthly/klines/{s}/1h/{s}-1h-{m}.zip"
TOP_N = 20


def spot_symbols() -> set[str]:
    cache = RAW / "spot_listing.json"
    if cache.exists():
        return set(json.loads(cache.read_text()))
    syms: list[str] = []
    marker = ""
    while True:
        q = {"delimiter": "/", "prefix": "data/spot/monthly/klines/"}
        if marker:
            q["marker"] = marker
        body = u7.http_get(u7.LIST_URL + "?" + urllib.parse.urlencode(q))
        assert body is not None
        text = body.decode()
        found = re.findall(r"<Prefix>data/spot/monthly/klines/([^/<]+)/</Prefix>", text)
        syms += found
        if "<IsTruncated>true</IsTruncated>" not in text or not found:
            break
        marker = f"data/spot/monthly/klines/{found[-1]}/"
    cache.write_text(json.dumps(sorted(set(syms))))
    return set(syms)


def get(path: Path, url: str) -> bytes | None:
    miss = path.with_suffix(".missing")
    if miss.exists():
        return None
    if path.exists():
        return path.read_bytes()
    data = u7.http_get(url)
    if data is None:
        miss.write_text("404\n")
        return None
    path.write_bytes(data)
    return data


def quote_volume(data: bytes) -> tuple[float, int]:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        rows = list(csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8")))
    if rows and not rows[0][0].isdigit():
        rows = rows[1:]
    return sum(float(r[7]) for r in rows), len(rows)


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    um = json.loads((ROOT / "data/raw/m007_universe_scan/symbols_listing.json").read_text())
    m007 = set(
        json.loads((ROOT / "experiments/results/M007_universe.json").read_text())["universe"]
    )
    spot = spot_symbols()
    cands = [
        s for s in um if u7.eligible(s) and not s.startswith("1000") and s not in m007 and s in spot
    ]
    print(f"{len(cands)} candidatos con par spot", flush=True)
    rows: list[dict[str, Any]] = []
    for k, s in enumerate(cands):
        old = get(RAW / f"{s}-1h-2023-12.zip", UM.format(s=s, m="2023-12"))
        if old is None:
            continue
        new = get(RAW / f"{s}-1h-2024-12.zip", UM.format(s=s, m="2024-12"))
        if new is None:
            continue
        qv, bars = quote_volume(new)
        rows.append(
            {
                "symbol": s,
                "quote_volume_2024_12": qv,
                "bars_2024_12": bars,
                "sha256_2024_12": hashlib.sha256(new).hexdigest(),
            }
        )
        if k % 50 == 0:
            print(f"  {k}/{len(cands)}", flush=True)
    ok = sorted(
        (r for r in rows if r["bars_2024_12"] >= 700),
        key=lambda r: r["quote_volume_2024_12"],
        reverse=True,
    )
    out = {
        "rule": "Top 20 por volumen USDT del perpetuo en 2024-12; perpetuo con datos en 2023-12 y "
        "2024-12, par spot USDT con datos en 2024-12; fuera de M007, sin BTC/ETH, sin "
        "estables, índices ni contratos 1000x",
        "candidates_with_spot": len(cands),
        "eligible": len(ok),
        "universe": [r["symbol"] for r in ok[:TOP_N]],
        "table": ok,
        "written_at": datetime.now(UTC).isoformat(),
    }
    OUT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print("UNIVERSO M008:", out["universe"])


if __name__ == "__main__":
    main()

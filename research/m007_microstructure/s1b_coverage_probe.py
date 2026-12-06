"""M007 · Agente 2 — Paso 1b: cobertura 2024-2026 por sondeo HEAD (sin descargar datos).

Motivo: el listado S3 (s3-ap-northeast-1…/data.binance.vision) está TRUNCADO hacia el 2025-02-18,
pero data.binance.vision sirve archivos posteriores (comprobado: aggTrades ETHUSDT 2025-06-15 → 200).
Por eso la cobertura posterior se comprueba con peticiones HEAD a fechas de muestra.
- Solo se registra el código HTTP (existe / no existe). No se registra el tamaño ni se lee el
  contenido: ninguna información de las ventanas reservadas entra en el análisis.

Salida: data/derived/m007_microstructure/coverage_probe.json
Ejecutar: cd /home/user/ORACLE && uv run --no-sync python research/m007_microstructure/s1b_coverage_probe.py
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DERIVED, UA, _polite_wait  # noqa: E402

BASE = "https://data.binance.vision/data/futures/um"
SYMBOLS = ["ETHUSDT", "SOLUSDT", "BTCUSDT"]
Q = ["2025-03", "2025-06", "2025-09", "2025-12", "2026-03", "2026-06", "2026-09", "2026-11"]
MONTHS_2025_26 = [f"{y}-{m:02d}" for y in (2025, 2026) for m in range(1, 13)
                  if (y, m) >= (2025, 3) and (y, m) <= (2026, 11)]
PLAN: dict[str, list[str]] = {
    "daily/bookTicker": ["2024-03-31", "2024-04-15", "2024-06-15", "2024-09-15", "2024-12-15",
                         "2025-03-15", "2025-06-15", "2025-09-15", "2025-12-15", "2026-03-15",
                         "2026-06-15", "2026-09-15", "2026-11-15"],
    "monthly/bookTicker": ["2024-05", "2024-12", "2025-06", "2025-12", "2026-06", "2026-10"],
    "daily/bookDepth": [f"{m}-15" for m in MONTHS_2025_26] + ["2026-11-30"],
    "daily/aggTrades": [f"{m}-15" for m in Q] + ["2026-11-30"],
    "monthly/aggTrades": ["2025-06", "2025-12", "2026-06", "2026-10"],
    "daily/trades": ["2025-06-15", "2025-12-15", "2026-06-15", "2026-11-15"],
    "monthly/klines/1m": [*Q[:-1], "2026-10", "2026-11"],
    "daily/klines/1m": ["2026-11-30"],
}


def url_for(ds: str, sym: str, period: str) -> str:
    freq, kind, *sub = ds.split("/")
    if kind == "klines":
        iv = sub[0]
        return f"{BASE}/{freq}/klines/{sym}/{iv}/{sym}-{iv}-{period}.zip"
    return f"{BASE}/{freq}/{kind}/{sym}/{sym}-{kind}-{period}.zip"


def head(url: str) -> int:
    for attempt in range(4):
        _polite_wait()
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return int(r.status)
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return int(e.code)
            if e.code in (418, 429):
                raise SystemExit("límite de peticiones") from e
        except (urllib.error.URLError, TimeoutError, OSError):
            pass
        time.sleep(2**attempt)
    return -1


def main() -> None:
    out: dict[str, object] = {
        "method": "HEAD a data.binance.vision; solo código HTTP (sin tamaños ni contenido)",
        "probed_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "results": {},
    }
    res: dict[str, dict[str, dict[str, int]]] = {}
    for sym in SYMBOLS:
        res[sym] = {}
        for ds, periods in PLAN.items():
            res[sym][ds] = {p: head(url_for(ds, sym, p)) for p in periods}
            ok = [p for p, c in res[sym][ds].items() if c == 200]
            print(sym, ds, f"{len(ok)}/{len(periods)} existen", flush=True)
    # nota lateral para el proyecto: velas spot de 1 s después del 2025-02-18
    spot = {}
    for d in ("2025-06-15", "2026-11-15"):
        u = f"https://data.binance.vision/data/spot/daily/klines/BTCUSDT/1s/BTCUSDT-1s-{d}.zip"
        spot[d] = head(u)
    out["results"] = res
    out["spot_klines_1s_BTCUSDT"] = spot
    DERIVED.mkdir(parents=True, exist_ok=True)
    (DERIVED / "coverage_probe.json").write_text(json.dumps(out, indent=1) + "\n", "utf-8")
    print("spot 1s:", spot)


if __name__ == "__main__":
    main()

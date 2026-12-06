"""M007 · Agente 2 — Paso 1: inventario de datos de microestructura de Binance Vision (USDⓈ-M).

Solo lee LISTADOS del bucket (nombres, fechas y tamaños de archivo). No descarga datos.
- Tamaños: solo se usan para archivos del periodo DEV (≤ 2023-12-31), que es donde se descarga.
- 2024-2026: solo se registran fechas (cobertura), nunca tamaños, para no extraer información
  de actividad de las ventanas reservadas a selección/confirmación.

Salida: data/derived/m007_microstructure/inventory.json
Ejecutar: cd /home/user/ORACLE && uv run --no-sync python research/m007_microstructure/s1_inventory.py
"""

from __future__ import annotations

import json
import statistics
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DERIVED, file_period, list_prefix, load_manifest, save_manifest  # noqa: E402

SYMBOLS = ["ETHUSDT", "SOLUSDT", "BTCUSDT"]
DATASETS = [  # (frecuencia, dataset, subcarpeta)
    ("daily", "bookTicker", ""),
    ("monthly", "bookTicker", ""),
    ("daily", "bookDepth", ""),
    ("daily", "aggTrades", ""),
    ("monthly", "aggTrades", ""),
    ("daily", "trades", ""),
    ("monthly", "trades", ""),
    ("daily", "klines", "1m"),
    ("monthly", "klines", "1m"),
]
WINDOWS = {
    "pre_DEV": (date(2019, 1, 1), date(2021, 12, 31)),
    "DEV_2022_2023": (date(2022, 1, 1), date(2023, 12, 31)),
    "Y2024": (date(2024, 1, 1), date(2024, 12, 31)),
    "Y2025": (date(2025, 1, 1), date(2025, 12, 31)),
    "Y2026": (date(2026, 1, 1), date(2026, 12, 31)),
}


def summarize(files: list[tuple[str, int]], freq: str) -> dict[str, object]:
    """files: (nombre, tamaño). Tamaños solo dentro de DEV."""
    per: list[tuple[date, date, int, str]] = []
    unparsed: list[str] = []
    for name, size in files:
        try:
            a, b = file_period(name)
        except ValueError:
            unparsed.append(name)  # p. ej. «SOLUSDT-aggTrades-2021-03-unsort.zip»
            continue
        per.append((a, b, size, name))
    per.sort()
    out: dict[str, object] = {"n_files": len(per)}
    if unparsed:
        out["nonstandard_names"] = unparsed
    if not per:
        return out
    out["first"] = per[0][0].isoformat()
    out["last"] = per[-1][1].isoformat()
    for wname, (w0, w1) in WINDOWS.items():
        inw = [p for p in per if p[0] >= w0 and p[1] <= w1]
        d: dict[str, object] = {"n_files": len(inw)}
        if inw:
            d["first"] = inw[0][0].isoformat()
            d["last"] = inw[-1][1].isoformat()
            if freq == "daily":
                have = {p[0] for p in inw}
                span = (inw[-1][0] - inw[0][0]).days + 1
                missing = [
                    (inw[0][0] + timedelta(days=i)).isoformat()
                    for i in range(span)
                    if inw[0][0] + timedelta(days=i) not in have
                ]
                d["missing_days_inside_span"] = len(missing)
                d["missing_examples"] = missing[:10]
            if wname in ("DEV_2022_2023", "pre_DEV"):
                sizes = [p[2] for p in inw]
                d["total_mb"] = round(sum(sizes) / 1e6, 1)
                d["median_mb_per_file"] = round(statistics.median(sizes) / 1e6, 2)
                d["max_mb_per_file"] = round(max(sizes) / 1e6, 2)
                if wname == "DEV_2022_2023":
                    d["sizes_by_file"] = {p[3]: p[2] for p in inw}
        out[wname] = d
    return out


def main() -> None:
    m = load_manifest()
    inv: dict[str, object] = {"datasets_daily": [], "datasets_monthly": [], "symbols": {}}
    _, pd_ = list_prefix(m, "data/futures/um/daily/", store_as="um_daily_root")
    _, pm_ = list_prefix(m, "data/futures/um/monthly/", store_as="um_monthly_root")
    inv["datasets_daily"] = [p.rstrip("/").rsplit("/", 1)[-1] for p in pd_]
    inv["datasets_monthly"] = [p.rstrip("/").rsplit("/", 1)[-1] for p in pm_]
    # nº de símbolos con libro (bookTicker / bookDepth)
    for ds in ("bookTicker", "bookDepth"):
        _, sp = list_prefix(m, f"data/futures/um/daily/{ds}/", store_as=f"um_daily_{ds}_symbols")
        inv[f"n_symbols_daily_{ds}"] = len(sp)
    for sym in SYMBOLS:
        inv["symbols"][sym] = {}  # type: ignore[index]
        for freq, ds, sub in DATASETS:
            pref = f"data/futures/um/{freq}/{ds}/{sym}/" + (f"{sub}/" if sub else "")
            tag = f"um_{freq}_{ds}{'_' + sub if sub else ''}_{sym}"
            cache = DERIVED / "listing_cache" / f"{tag}.json"
            if cache.exists():
                objs = [tuple(o) for o in json.loads(cache.read_text())]
            else:
                objs, _ = list_prefix(m, pref, store_as=tag)
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_text(json.dumps(objs))
            files = [(k.rsplit("/", 1)[-1], s) for k, _, s in objs if k.endswith(".zip")]
            inv["symbols"][sym][f"{freq}/{ds}{'/' + sub if sub else ''}"] = summarize(  # type: ignore[index]
                files, freq
            )
            print(sym, freq, ds, sub, len(files), flush=True)
    save_manifest(m)
    DERIVED.mkdir(parents=True, exist_ok=True)
    (DERIVED / "inventory.json").write_text(json.dumps(inv, indent=1) + "\n", encoding="utf-8")
    print("ok", DERIVED / "inventory.json")


if __name__ == "__main__":
    main()

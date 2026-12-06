"""M007 · Agente 2 — Paso 2: descarga de los archivos DEV necesarios (Binance Vision, USDⓈ-M).

Selección fijada ANTES de ver ningún dato (solo con el inventario de nombres y tamaños):
- klines 1m mensuales, ETHUSDT y SOLUSDT, 2022-01 … 2023-12 (flujo tomador real, paso 3);
- bookTicker y aggTrades diarios, ETHUSDT y SOLUSDT, 4 semanas completas 2023-10-02 (lunes) …
  2023-10-29 (domingo): 4,41 GB según el listado, dentro del tope de 6 GB (paso 2);
- bookDepth diario, ETHUSDT y SOLUSDT, todo 2023 (señal de profundidad, paso 2b).

Guarda DEV en common.download_data_file (rechaza cualquier archivo fuera de 2022-2023) y
verificación del SHA-256 contra el «.CHECKSUM» publicado. Reanudable.
Ejecutar: cd /home/user/ORACLE && uv run --no-sync python research/m007_microstructure/s2_download.py [grupo…]
Grupos: klines, hf, depth (por defecto, todos en ese orden).
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import download_data_file, load_manifest, save_manifest  # noqa: E402

SYMBOLS = ["ETHUSDT", "SOLUSDT"]
HF_START, HF_END = date(2023, 10, 2), date(2023, 10, 29)
DEPTH_START, DEPTH_END = date(2023, 1, 1), date(2023, 12, 31)
DEPTH_MISSING = {  # ausentes en el origen según el inventario (no se piden)
    "ETHUSDT": {"2023-02-08", "2023-02-09"},
    "SOLUSDT": {"2023-02-08", "2023-02-09", "2023-11-13"},
}


def days(a: date, b: date) -> list[date]:
    return [a + timedelta(days=i) for i in range((b - a).days + 1)]


def keys_klines() -> list[str]:
    out = []
    for s in SYMBOLS:
        for y in (2022, 2023):
            for mo in range(1, 13):
                out.append(f"data/futures/um/monthly/klines/{s}/1m/{s}-1m-{y}-{mo:02d}.zip")
    return out


def keys_hf() -> list[str]:
    out = []
    for d in days(HF_START, HF_END):
        for s in SYMBOLS:
            out.append(f"data/futures/um/daily/bookTicker/{s}/{s}-bookTicker-{d:%Y-%m-%d}.zip")
            out.append(f"data/futures/um/daily/aggTrades/{s}/{s}-aggTrades-{d:%Y-%m-%d}.zip")
    return out


def keys_depth() -> list[str]:
    out = []
    for s in SYMBOLS:
        for d in days(DEPTH_START, DEPTH_END):
            if d.isoformat() in DEPTH_MISSING[s]:
                continue
            out.append(f"data/futures/um/daily/bookDepth/{s}/{s}-bookDepth-{d:%Y-%m-%d}.zip")
    return out


def main() -> None:
    groups = sys.argv[1:] or ["klines", "hf", "depth"]
    m = load_manifest()
    for g in groups:
        keys = {"klines": keys_klines, "hf": keys_hf, "depth": keys_depth}[g]()
        for i, k in enumerate(keys):
            p = download_data_file(m, k)
            if i % 10 == 0 or i == len(keys) - 1:
                gb = sum(f["size"] for f in m["files"]) / 1e9
                print(f"[{g}] {i + 1}/{len(keys)} {p.name} · total {gb:.2f} GB", flush=True)
    save_manifest(m)


if __name__ == "__main__":
    main()

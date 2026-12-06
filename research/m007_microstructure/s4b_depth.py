"""M007 · Agente 2 — Paso 4b: desequilibrio de PROFUNDIDAD (bookDepth, ±1/2/5 %) a 15 min, 1 h
y 4 h. Es el único dataset de libro de Vision con cobertura 2023 → 2026 (selección y confirmación).

- bookDepth: instantáneas cada ~30 s de la profundidad acumulada (nocional) a ±1 … ±5 % del precio.
  DI_k = (bid_k − ask_k)/(bid_k + ask_k), k = 1, 2, 5; dDI1_60 = DI_1 − DI_1 de hace 60 min.
- Decisión cada 15 min al cierre del minuto; se usa la última instantánea ANTERIOR al cierre y no
  más antigua de 120 s. Objetivo: cierre de la vela de 1 min (precio negociado; a ≥ 15 min la
  diferencia con el mid es despreciable: diferencial ≈ 0,06 pb en ETH).
- AJUSTE 2023-01 … 06 / EVALUACIÓN 2023-07 … 12 (purga de h). Umbrales del AJUSTE. Bootstrap de
  bloques semanales. Coste taker ida y vuelta: 12 pb.

Salida: data/derived/m007_microstructure/depth_eval.json
Ejecutar: cd /home/user/ORACLE && uv run --no-sync python research/m007_microstructure/s4b_depth.py
"""

from __future__ import annotations

import io
import json
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DERIVED, RAW  # noqa: E402
from s6_klines_taker import load as load_klines  # noqa: E402
from s6_klines_taker import one  # noqa: E402

SYMBOLS = ["ETHUSDT", "SOLUSDT"]
HORIZONS = [15, 60, 240]
SPLIT = int(datetime(2023, 7, 1, tzinfo=UTC).timestamp())
Y0 = int(datetime(2023, 1, 1, tzinfo=UTC).timestamp())


def load_depth(sym: str) -> tuple[pl.DataFrame, int]:
    files = sorted((RAW / "daily" / "bookDepth" / sym).glob("*.zip"))
    parts = []
    for p in files:
        with zipfile.ZipFile(p) as z:
            raw = z.read(z.namelist()[0])
        parts.append(pl.read_csv(io.BytesIO(raw), schema_overrides={"percentage": pl.Float64}))
    df = pl.concat(parts).with_columns(
        pl.col("timestamp").str.to_datetime("%Y-%m-%d %H:%M:%S", time_zone="UTC")
        .dt.epoch("s").alias("ts"))
    wide = df.pivot(on="percentage", index="ts", values="notional", aggregate_function="last")
    cols = {c: float(c) for c in wide.columns if c != "ts"}
    get = {v: k for k, v in cols.items()}
    out = wide.select(
        "ts",
        *[((pl.col(get[-k]) - pl.col(get[k])) / (pl.col(get[-k]) + pl.col(get[k]))).alias(f"DI_{k}")
          for k in (1, 2, 5)],
    ).sort("ts")
    return out, len(files)


def main() -> None:
    res: dict[str, object] = {"fit": "2023-01-01…2023-06-30", "eval": "2023-07-01…2023-12-31"}
    for sym in SYMBOLS:
        snaps, nfiles = load_depth(sym)
        if nfiles < 300:
            res[sym] = {"skipped": f"solo {nfiles} días de bookDepth descargados"}
            continue
        kl, _ = load_klines(sym)
        ot = kl["open_time"].to_numpy() // 1000
        lc = np.log(kl["close"].to_numpy())
        miss = kl["missing"].to_numpy()
        t_close = ot + 60  # fin del minuto
        dec = np.where((t_close >= Y0 + 3600) & ((t_close // 60) % 15 == 0) & ~miss)[0]
        ts = snaps["ts"].to_numpy()
        k = np.searchsorted(ts, t_close[dec], side="left") - 1  # última instantánea < cierre
        ok = (k >= 0) & (t_close[dec] - ts[np.maximum(k, 0)] <= 120)
        F: dict[str, np.ndarray] = {}
        for c in ("DI_1", "DI_2", "DI_5"):
            v = snaps[c].to_numpy()
            F[c] = np.where(ok, v[np.maximum(k, 0)], np.nan)
        F["dDI1_60"] = F["DI_1"] - np.concatenate([np.full(4, np.nan), F["DI_1"][:-4]])
        Y = {}
        for h in HORIZONS:
            j = dec + h
            y = np.full(dec.size, np.nan)
            g = j < lc.size
            y[g] = (lc[j[g]] - lc[dec[g]]) * 1e4
            Y[h] = y
        week = (t_close[dec] - Y0) // (7 * 86400)
        ev = t_close[dec] >= SPLIT
        out: dict[str, object] = {"bookdepth_days": nfiles, "decisions": int(dec.size),
                                  "share_with_snapshot": float(ok.mean()),
                                  "target_std_bps": {h: float(np.nanstd(Y[h])) for h in HORIZONS}}
        out["univariate"] = {
            c: {h: one(F[c], Y[h], ~ev & (t_close[dec] + 60 * h <= SPLIT), ev, week)
                for h in HORIZONS} for c in F}
        res[sym] = out
        print(sym, "ok", nfiles, flush=True)
    (DERIVED / "depth_eval.json").write_text(json.dumps(res, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    main()

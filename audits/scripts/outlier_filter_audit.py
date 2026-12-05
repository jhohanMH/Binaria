"""AUD-0004 — Auditoría del filtro de impresiones atípicas (outlier_prints) con datos reales.

Diseño (fijado antes de ejecutar; sandbox 2024-01-01..07, BTCUSDT y ETHUSDT spot aggTrades):
1. Marcas por activo y día; tasa de marcas dentro y fuera del desplome del 2024-01-03
   11:50–12:30 UTC (movimiento real abrupto).
2. Tamaño de las operaciones marcadas: cuantiles del nocional (precio·cantidad) frente al total.
3. Inyección de errores aislados en una copia del día BTCUSDT 2024-01-02 (no se almacena):
   200 posiciones separadas >= 500 observaciones, signo aleatorio, magnitudes
   {1, 2, 5, 10, 25, 50, 100, 500} pb y factores ×10 y ÷10 → sensibilidad y marcas nuevas fuera
   de las posiciones inyectadas.
4. Excursiones de L observaciones consecutivas desplazadas 50 pb, L ∈ {1,5,10,20,25,26,30,50,100}
   (50 excursiones por L) → fracción de puntos marcados (límite de la ventana de 51).
5. Cambio de régimen: +1 % persistente desde la mitad del día → marcas nuevas.
6. Desorden y duplicados sobre una muestra real → estado de calidad.
Semilla 20261205. Las marcas nunca eliminan filas.

Uso: uv run python audits/scripts/outlier_filter_audit.py
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from oracle.domain import UseCase
from oracle.quality.validators import QualityParams, assess, outlier_mask
from oracle.schemas import REAL_TRADES
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "audits" / "evidence" / "AUD-0004_outlier_filter.json"
DATASETS = json.loads((ROOT / "audits/evidence/AUD-0002_datasets.json").read_text(encoding="utf-8"))
P = QualityParams()
rng = np.random.default_rng(20261205)


def q(x: np.ndarray) -> dict[str, float]:
    return {f"p{int(k * 100)}": float(np.quantile(x, k)) for k in (0.05, 0.25, 0.5, 0.75, 0.95)}


def flags(prices: np.ndarray) -> np.ndarray:
    return outlier_mask(pl.Series(prices), P).to_numpy()


def main() -> None:
    ws = Workspace.open(ROOT)
    res: dict[str, Any] = {"params": P.__dict__}
    for sym in ("BTCUSDT", "ETHUSDT"):
        df = ws.datasets.load(
            DATASETS[f"spot_aggTrades_{sym}_2024W01"]["dataset_id"],
            purpose="methodology",
            use=UseCase.METHODOLOGY,
        )
        m = flags(df["price"].to_numpy())
        d = df.with_columns(
            pl.Series("flag", m), (pl.col("price") * pl.col("qty")).alias("notional")
        )
        per_day = (
            d.group_by(pl.col("ts").dt.date().alias("day"))
            .agg(pl.len().alias("trades"), pl.col("flag").sum().alias("flags"))
            .sort("day")
        )
        crash = (pl.col("ts") >= datetime(2024, 1, 3, 11, 50, tzinfo=UTC)) & (
            pl.col("ts") < datetime(2024, 1, 3, 12, 30, tzinfo=UTC)
        )
        inside, outside = d.filter(crash), d.filter(~crash)
        fl = d.filter(pl.col("flag"))
        res[sym] = {
            "trades": d.height,
            "flags": int(m.sum()),
            "flag_rate": float(m.mean()),
            "per_day": [
                {"day": str(r["day"]), "trades": r["trades"], "flags": r["flags"]}
                for r in per_day.iter_rows(named=True)
            ],
            "crash_2024_01_03_1150_1230": {
                "trades": inside.height,
                "flags": int(inside["flag"].sum()),
                "flag_rate": float(inside["flag"].mean()),
                "price_range_pct": float((inside["price"].max() / inside["price"].min() - 1) * 100),  # type: ignore[operator]
            },
            "outside_crash_flag_rate": float(outside["flag"].mean()),
            "notional_all_usdt": q(d["notional"].to_numpy()),
            "notional_flagged_usdt": q(fl["notional"].to_numpy()) if fl.height else None,
            "share_notional_lt_100_all": float((d["notional"] < 100).mean()),
            "share_notional_lt_100_flagged": float((fl["notional"] < 100).mean())
            if fl.height
            else None,
            "flagged_buyer_maker_share": float(fl["is_buyer_maker"].mean()) if fl.height else None,
        }
        print(sym, res[sym]["flags"], flush=True)

    # Inyecciones sobre una copia de BTCUSDT 2024-01-02.
    day = ws.datasets.load(
        DATASETS["spot_aggTrades_BTCUSDT_2024W01"]["dataset_id"],
        purpose="methodology",
        use=UseCase.METHODOLOGY,
    ).filter(pl.col("ts").dt.date() == datetime(2024, 1, 2).date())
    base = day["price"].to_numpy()
    base_flags = flags(base)
    n = base.size
    pos = np.sort(rng.choice(np.arange(1000, n - 1000, 500), size=200, replace=False))
    inj: dict[str, Any] = {}
    for label, f in [
        *[(f"{b}bp", 1 + b / 1e4) for b in (1, 2, 5, 10, 25, 50, 100, 500)],
        ("x10", 10.0),
        ("div10", 0.1),
    ]:
        x = base.copy()
        if label.endswith("bp"):
            sign = rng.choice([-1.0, 1.0], size=pos.size)
            x[pos] = np.round(x[pos] * (1 + sign * (f - 1)), 2)
        else:
            x[pos] = np.round(x[pos] * f, 2)
        fx = flags(x)
        other = np.ones(n, bool)
        other[pos] = False
        inj[label] = {
            "recall": float(fx[pos].mean()),
            "new_flags_elsewhere": int((fx & other & ~base_flags).sum()),
            "lost_baseline_flags": int((base_flags & ~fx & other).sum()),
        }
    exc: dict[str, Any] = {}
    for length in (1, 5, 10, 20, 25, 26, 30, 50, 100):
        x = base.copy()
        starts = np.sort(rng.choice(np.arange(1000, n - 1000, 1000), size=50, replace=False))
        idx = (starts[:, None] + np.arange(length)).ravel()
        x[idx] = np.round(x[idx] * 0.995, 2)
        fx = flags(x)
        exc[str(length)] = {"fraction_of_excursion_points_flagged": float(fx[idx].mean())}
    shifted = base.copy()
    shifted[n // 2 :] = np.round(shifted[n // 2 :] * 1.01, 2)
    fs = flags(shifted)
    sample = day.slice(0, 20_000)
    disordered = pl.concat([sample.slice(10_000), sample.slice(0, 10_000)])
    duplicated = pl.concat([sample, sample.slice(5_000, 10)]).sort("ts", maintain_order=True)
    res["injection_BTCUSDT_2024-01-02"] = {
        "n_trades": int(n),
        "baseline_flags": int(base_flags.sum()),
        "isolated_errors": inj,
        "excursions_50bp": exc,
        "level_shift_plus1pct_new_flags": int((fs & ~base_flags).sum()),
        "disordered_sample_status": assess(disordered, REAL_TRADES).status.value,
        "duplicated_sample_status": assess(duplicated, REAL_TRADES).status.value,
        "duplicated_unique_key_count": assess(duplicated, REAL_TRADES).check("unique_key").count,
    }
    payload = {
        "audit": "AUD-0004",
        "run_at": datetime.now(UTC).isoformat(),
        "code_version": code_version(ROOT),
        "results": res,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()

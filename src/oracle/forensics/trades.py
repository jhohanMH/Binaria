"""Base forense de operaciones (M009, ORACLE DISCOVERY).

Esquema unificado para operaciones de cualquier experimento:
- ``PRE_ENTRY``: variables conocidas ANTES de entrar; las únicas que una regla puede usar.
- ``POST_HOC``: diagnósticos retrospectivos (MAE, MFE, resultado); prohibidos como predictores.
- Cada columna lleva su procedencia (OBSERVED / RECONSTRUCTED / INFERRED / MISSING).

La evaluación de un filtro compara lo que evita y lo que sacrifica, nunca solo la tasa de acierto,
frente a filtros aleatorios equiparados en frecuencia y, si se pide, por estratos (dirección,
régimen).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import polars as pl

REQUIRED = {
    "experiment": pl.String,
    "strategy_version": pl.String,
    "instrument": pl.String,
    "side": pl.Int8,  # +1 largo, −1 corto
    "signal_ts": pl.Datetime("us", "UTC"),
    "entry_ts": pl.Datetime("us", "UTC"),
    "exit_ts": pl.Datetime("us", "UTC"),
    "ret_gross": pl.Float64,  # fracción del nocional
    "ret_net": pl.Float64,
    "provenance": pl.String,  # OBSERVED | RECONSTRUCTED | INFERRED
}
POST_HOC = {"ret_gross", "ret_net", "mae", "mfe", "exit_ts", "duration_h", "exit_reason", "pnl"}
PROVENANCE = {"OBSERVED", "RECONSTRUCTED", "INFERRED", "MISSING"}


def validate(df: pl.DataFrame) -> pl.DataFrame:
    """Comprueba columnas, tipos y procedencias; ordena por instante de señal."""
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"faltan columnas: {missing}")
    bad = set(df.get_column("provenance").unique().to_list()) - PROVENANCE
    if bad:
        raise ValueError(f"procedencias desconocidas: {bad}")
    if (df.get_column("entry_ts") < df.get_column("signal_ts")).any():
        raise ValueError("entrada anterior a la señal")
    return df.sort("signal_ts")


def assert_pre_entry(features: Sequence[str]) -> None:
    """Una regla de filtro solo puede usar variables previas a la entrada."""
    leak = [f for f in features if f in POST_HOC or f.startswith("post_")]
    if leak:
        raise ValueError(f"variables retrospectivas usadas como predictor: {leak}")


@dataclass
class FilterReport:
    kept: int
    removed: int
    losers_avoided: int
    winners_sacrificed: int
    net_kept: float
    net_removed: float
    ev_before: float
    ev_after: float
    dd_before: float
    dd_after: float
    random_pct_net: float  # percentil del neto conservado frente a filtros aleatorios
    random_pct_dd: float  # percentil de la caída máxima (más bajo = mejor)

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def _max_dd(r: np.ndarray) -> float:
    eq = np.concatenate([[0.0], np.cumsum(r)])
    return float(np.max(np.maximum.accumulate(eq) - eq))


def evaluate_filter(
    ret: np.ndarray,
    keep: np.ndarray,
    strata: np.ndarray | None = None,
    reps: int = 2000,
    seed: int = 0,
) -> FilterReport:
    """Efecto de quitar las operaciones con ``keep = False`` frente a quitar al azar el MISMO número
    de operaciones (dentro de cada estrato si se da ``strata``). ``ret``: neto por operación en
    orden temporal."""
    ret = np.asarray(ret, dtype=float)
    keep = np.asarray(keep, dtype=bool)
    rng = np.random.default_rng(seed)
    st = np.zeros(ret.size, dtype=int) if strata is None else np.asarray(strata)
    rand_net, rand_dd = [], []
    for _ in range(reps):
        m = np.ones(ret.size, dtype=bool)
        for s in np.unique(st):
            idx = np.flatnonzero(st == s)
            k_out = int((~keep[idx]).sum())
            if k_out:
                m[rng.choice(idx, size=k_out, replace=False)] = False
        rand_net.append(ret[m].sum())
        rand_dd.append(_max_dd(ret[m]))
    rn, rd = np.array(rand_net), np.array(rand_dd)
    kept = ret[keep]
    return FilterReport(
        kept=int(keep.sum()),
        removed=int((~keep).sum()),
        losers_avoided=int(((~keep) & (ret < 0)).sum()),
        winners_sacrificed=int(((~keep) & (ret > 0)).sum()),
        net_kept=float(kept.sum()),
        net_removed=float(ret[~keep].sum()),
        ev_before=float(ret.mean()) if ret.size else float("nan"),
        ev_after=float(kept.mean()) if kept.size else float("nan"),
        dd_before=_max_dd(ret),
        dd_after=_max_dd(kept),
        random_pct_net=float((rn < kept.sum()).mean()),
        random_pct_dd=float((rd < _max_dd(kept)).mean()),
    )


def concentration(ret: np.ndarray, top: int = 10) -> dict[str, float]:
    """Cuánto del neto total aportan las ``top`` mejores operaciones."""
    r = np.sort(np.asarray(ret, dtype=float))[::-1]
    return {
        "total": float(r.sum()),
        "top": float(r[:top].sum()),
        "rest": float(r[top:].sum()),
        "share_top": float(r[:top].sum() / r.sum()) if r.sum() else float("nan"),
    }

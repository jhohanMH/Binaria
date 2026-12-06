"""M007 — Carga común del panel multiactivo (para el director y los especialistas).

``load_panel(end=...)`` construye un ``MultiPanel`` del universo M007 con velas de 1 h, funding y
prima, en modo ``exclude``: las ventanas protegidas se recortan y nunca se abren desde aquí.
El panel se guarda en ``data/derived/m007/`` para que las cargas repetidas sean rápidas.

Ventanas del prerregistro (docs/research/PREREGISTRATION_M007.md §3):
  DEV = [2022-01-01, 2024-01-01); SELECCIÓN = [2024-01-08, 2025-02-01).
Los especialistas exploran SOLO con ``end=DEV_END``.
"""

from __future__ import annotations

import hashlib
import json
import pickle
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import polars as pl

from oracle.futures.lab import build_panel
from oracle.futures.multi import MultiPanel, from_panels
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "experiments" / "results"
CACHE = ROOT / "data" / "derived" / "m007"
DEV_START, DEV_END = "2022-01-01", "2024-01-01"
SEL_START, SEL_END = "2024-01-08", "2025-02-01"


def ts(s: str) -> int:
    return int(datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp())


CODE_FILES = (
    "src/oracle/futures/lab.py",
    "src/oracle/futures/multi.py",
    "src/oracle/futures/multi_families.py",
    "src/oracle/futures/multi_families_extra.py",
    "experiments/m007_common.py",
)


def code_hash(files: tuple[str, ...] = CODE_FILES) -> str:
    h = hashlib.sha256()
    for f in files:
        h.update((ROOT / f).read_bytes())
    return h.hexdigest()[:16]


def tick_array(symbols: list[str]) -> Any:
    """Tick de producción por símbolo (M007_production_specs.json); NaN si ya no cotiza."""
    import numpy as np  # noqa: PLC0415

    specs = json.loads((RES / "M007_production_specs.json").read_text()).get("symbols", {})
    return np.array([float(specs[s]["tickSize"]) if s in specs else np.nan for s in symbols])


def universe() -> list[str]:
    data: list[str] = json.loads((RES / "M007_universe.json").read_text())["universe"]
    return data


def dataset_ids(sym: str) -> dict[str, list[str]]:
    """Conjuntos por tipo para un símbolo: los de M007 y, para ETH/BTC, los de EXP-0008/0009."""
    out: dict[str, list[str]] = {"klines": [], "funding": [], "premium": []}
    inputs = (
        json.loads((RES / "M007_inputs.json").read_text())
        if (RES / "M007_inputs.json").exists()
        else {}
    )
    for key, v in sorted(inputs.items()):
        s, kind, _lo, _hi = key.split("|")
        if s == f"{sym}_PERP":
            out[kind].append(v["dataset_id"])
    if not out["klines"] and sym in ("ETHUSDT", "BTCUSDT"):
        in8 = json.loads((RES / "EXP-0008_inputs.json").read_text())["datasets"]
        in9 = json.loads((RES / "EXP-0009_inputs.json").read_text())["datasets"]
        out["klines"] = [in8[f"{sym}_PERP|klines_monthly"]["dataset_id"]]
        out["funding"] = [in8[f"{sym}_PERP|fundingRate_monthly"]["dataset_id"]]
        out["premium"] = [in9[f"{sym}_PERP|premiumIndexKlines_monthly"]["dataset_id"]]
    return out


def _load(ws: Workspace, ids: list[str], col: str, lo: int, hi: int) -> pl.DataFrame | None:
    if not ids:
        return None
    frames = [ws.datasets.load(i, holdout="exclude") for i in ids]
    df = pl.concat(frames, how="vertical").unique(subset=[col]).sort(col)
    e = df.get_column(col).dt.epoch("s")
    return df.filter((e >= lo) & (e < hi))


def load_panel(
    ws: Workspace | None = None,
    symbols: list[str] | None = None,
    start: str = DEV_START,
    end: str = DEV_END,
    exclude: tuple[str, ...] = (),
) -> MultiPanel:
    syms = [s for s in (symbols or universe()) if s not in exclude]
    lo, hi = ts(start), ts(end)
    ids = {s: dataset_ids(s) for s in syms}
    key = hashlib.sha256(json.dumps([syms, start, end, ids], sort_keys=True).encode()).hexdigest()[
        :16
    ]
    path = CACHE / f"panel_{key}.pkl"
    if path.exists():
        mp: MultiPanel = pickle.loads(path.read_bytes())  # archivo propio y local
        return mp
    ws = ws or Workspace.open(ROOT)
    panels = {}
    missing: list[str] = []
    for s in syms:
        kl = _load(ws, ids[s]["klines"], "ts_open", lo, hi)
        fu = _load(ws, ids[s]["funding"], "ts", lo, hi)
        if kl is None or fu is None or kl.height == 0:
            missing.append(s)
            continue
        pr = _load(ws, ids[s]["premium"], "ts_open", lo, hi)
        panels[s] = build_panel(f"{s}_PERP", kl, fu, premium=pr)
    mp = from_panels(panels, start=lo, end=hi)
    mp.meta = {"start": start, "end": end, "missing": missing, "datasets": ids}
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pickle.dumps(mp))
    return mp


def describe_panel(mp: MultiPanel) -> dict[str, Any]:
    import numpy as np  # noqa: PLC0415

    has = np.isfinite(mp.c)
    cov = has.mean(axis=0)
    fcov = np.where(
        has.sum(axis=0) > 0,
        (has & np.isfinite(mp.fund_rate)).sum(axis=0) / np.maximum(has.sum(axis=0), 1),
        0.0,
    )
    pcov = (
        np.where(
            has.sum(axis=0) > 0,
            (has & np.isfinite(mp.premium)).sum(axis=0) / np.maximum(has.sum(axis=0), 1),
            0.0,
        )
        if mp.premium is not None
        else np.zeros(mp.N)
    )
    return {
        "symbols": mp.symbols,
        "hours": mp.T,
        "coverage": {s: round(float(c), 4) for s, c in zip(mp.symbols, cov, strict=True)},
        "funding_coverage": {s: round(float(c), 4) for s, c in zip(mp.symbols, fcov, strict=True)},
        "premium_coverage": {s: round(float(c), 4) for s, c in zip(mp.symbols, pcov, strict=True)},
        "missing_symbols": mp.meta.get("missing", []),
    }

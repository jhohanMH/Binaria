"""EXP-0011 (Misión 006) — Confirmación ÚNICA de la estrategia CONGELADA en el holdout 2026.

Protocolo: docs/research/PREREGISTRATION_EXP-0009.md §5. Se ejecuta UNA vez, después de publicar en
GitHub la estrategia congelada (config/strategies/m006_frozen.json con sus huellas).

- Datos: velas de 1 h, funding y prima (y metrics si la estrategia los usa) del perpetuo, desde
  2025-01-01 (calentamiento de variables; la reserva 2025 ya está abierta) hasta 2026-12-01. El tramo
  2026-01-01 … 2026-12-01 es HISTORICAL_BLIND_HOLDOUT: se descarga y se lee con acceso auditado
  (modo allow_only; ninguna otra ventana se abre).
- Evaluación: la regla congelada, sin ningún ajuste, con los mismos costes; operaciones con entrada
  en [2026-01-01, 2026-12-01).
- Veredicto: CONFIRMADA si la media neta por operación es > 0 y p < 0,05 (unilateral, bootstrap de
  bloques de 7 días del PnL diario). Se informan aparte 2026-H1 (posible conocimiento previo del
  investigador) y 2026-H2 (posterior al corte de conocimiento del modelo).
Escribe experiments/results/EXP-0011_confirmation.json.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from oracle.futures.hypotheses import families
from oracle.futures.lab import Costs, build_panel, simulate, summarize
from oracle.ingestion.pipeline import ingest_binance_um
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
FROZEN = ROOT / "config" / "strategies" / "m006_frozen.json"
OUT = ROOT / "experiments" / "results" / "EXP-0011_confirmation.json"
HOLDOUT = "HISTORICAL_BLIND_HOLDOUT"
RESERVE = "CONFIRMATION_RESERVE_2025"
REASON = (
    "EXP-0011 (Misión 006): confirmación ÚNICA de la estrategia congelada y publicada; el usuario "
    "indicó proteger el holdout 2026 hasta congelar la estrategia y el protocolo"
)
H_LO, H_MID, H_HI = "2026-01-01", "2026-07-01", "2026-12-01"


def ts(s: str) -> int:
    return int(datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp())


def ingest(
    ws: Workspace, asset: str, need_positioning: bool, only_klines: bool = False
) -> dict[str, str]:
    ids: dict[str, str] = {}
    kinds = [("klines_monthly", "1h")]
    if not only_klines:
        kinds += [("fundingRate_monthly", "1h"), ("premiumIndexKlines_monthly", "1h")]
    if need_positioning:
        kinds.append(("metrics_daily", "5m"))
    for kind, interval in kinds:
        m = ingest_binance_um(
            ws,
            asset=asset,
            kind=kind,  # type: ignore[arg-type]
            start=date(2026, 1, 1),
            end=date(2026, 11, 30),
            interval=interval,
            allow_windows=(HOLDOUT,),
            reason=REASON,
        )
        ids[kind] = m.dataset_id
    return ids


def load(ws: Workspace, dataset_id: str) -> pl.DataFrame:
    return ws.datasets.load(
        dataset_id,
        holdout="allow_only",
        allow_windows=(HOLDOUT, RESERVE),
        reason=REASON,
        purpose="research",
    )


NEEDS_POSITIONING = {"H020_OI_PRICE", "H021_LIQ_CASCADE"}


def validate(frozen: dict[str, Any], reference: str = "EXP-0010") -> None:
    """Todo se comprueba ANTES de tocar el holdout (auditoría D, hallazgo 7).

    ``reference``: «EXP-0010» (principal seleccionada) o «EXP-0012» (mejor candidata, prerregistro
    EXP-0012); el archivo congelado debe coincidir con lo que congeló ese experimento.
    """
    if reference == "EXP-0012":
        sel = {
            "frozen_principal": json.loads(
                (ROOT / "experiments/results/EXP-0012_freeze.json").read_text()
            ).get("frozen")
        }
    else:
        sel = json.loads((ROOT / "experiments/results/EXP-0010_selection.json").read_text())
    ref = sel.get("frozen_principal")
    if not ref:
        raise SystemExit(f"{reference} no congeló ninguna estrategia: no hay nada que confirmar")
    for k in ("asset", "family", "params", "stop_k"):
        if frozen.get(k) != ref.get(k):
            raise SystemExit(f"m006_frozen.json no coincide con EXP-0010 en {k!r}")
    if frozen.get("costs", {}) not in ({}, Costs().__dict__):
        raise SystemExit(
            "los costes de la confirmación son los del protocolo (Costs()), no configurables"
        )
    if not any(f.name == frozen["family"] for f in families()):
        raise SystemExit(f"familia desconocida: {frozen['family']}")
    if "h" not in frozen["params"]:
        raise SystemExit("falta el horizonte h")


def main() -> None:
    import argparse  # noqa: PLC0415

    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", choices=("EXP-0010", "EXP-0012"), default="EXP-0010")
    args = ap.parse_args()
    out_path = OUT if args.reference == "EXP-0010" else OUT.with_name("EXP-0012_confirmation.json")
    frozen = json.loads(FROZEN.read_text())
    validate(frozen, args.reference)
    asset, fam_name, params = frozen["asset"], frozen["family"], frozen["params"]
    fam = next(f for f in families() if f.name == fam_name)
    h = int(params["h"])
    stop_k = float(frozen["stop_k"])
    need_pos = fam_name in NEEDS_POSITIONING
    ws = Workspace.open(ROOT)
    in8 = json.loads((ROOT / "experiments/results/EXP-0008_inputs.json").read_text())
    in9 = json.loads((ROOT / "experiments/results/EXP-0009_inputs.json").read_text())
    ref = "BTCUSDT_PERP" if asset.startswith("ETH") else "ETHUSDT_PERP"
    new = {asset: ingest(ws, asset, need_pos), ref: ingest(ws, ref, False, only_klines=True)}
    lo25 = datetime(2025, 1, 1, tzinfo=UTC)

    def both(
        old_key: str, inputs: dict[str, Any], new_id: str | None, col: str, a: str
    ) -> pl.DataFrame | None:
        parts = []
        old = inputs["datasets"].get(f"{a}|{old_key}")
        if old is not None:
            parts.append(load(ws, old["dataset_id"]).filter(pl.col(col) >= lo25))
        if new_id is not None:
            parts.append(load(ws, new_id))
        return pl.concat(parts, how="vertical").sort(col) if parts else None

    def bars(a: str) -> pl.DataFrame:
        df = both("klines_monthly", in8, new[a]["klines_monthly"], "ts_open", a)
        assert df is not None
        return df

    panel = build_panel(
        asset,
        bars(asset),
        both("fundingRate_monthly", in8, new[asset]["fundingRate_monthly"], "ts", asset),
        premium=both(
            "premiumIndexKlines_monthly",
            in9,
            new[asset]["premiumIndexKlines_monthly"],
            "ts_open",
            asset,
        ),
        positioning=both("metrics_daily", in9, new[asset].get("metrics_daily"), "ts", asset)
        if need_pos
        else None,
        ref_bars=bars(ref),
    )
    side = fam.fn(panel, {k: float(v) for k, v in params.items() if k != "h"})
    tr = simulate(panel, side, h, Costs(), stop_k=stop_k)
    out: dict[str, Any] = {
        "code_version": code_version(ROOT),
        "frozen_sha256": hashlib.sha256(FROZEN.read_bytes()).hexdigest(),
        "frozen": frozen,
        "new_datasets": new,
        "periods": {},
    }
    for name, a, b in (
        ("2026_FULL", H_LO, H_HI),
        ("2026_H1", H_LO, H_MID),
        ("2026_H2", H_MID, H_HI),
    ):
        m = (panel.t[tr.entry_i] >= ts(a)) & (panel.t[tr.entry_i] < ts(b))
        lo = int(np.searchsorted(panel.t, ts(a)))
        hi = min(
            panel.size, int(np.searchsorted(panel.t, ts(b))) + h + 1
        )  # incluye salidas tras el corte
        out["periods"][name] = summarize(panel, tr.select(m), lo, hi)
    bl = simulate(panel, np.ones(panel.size), h, Costs())
    m_bl = (panel.t[bl.entry_i] >= ts(H_LO)) & (panel.t[bl.entry_i] < ts(H_HI))
    lo_b = int(np.searchsorted(panel.t, ts(H_LO)))
    hi_b = min(panel.size, int(np.searchsorted(panel.t, ts(H_HI))) + h + 1)
    out["benchmark_always_long_same_h"] = summarize(panel, bl.select(m_bl), lo_b, hi_b)
    full = out["periods"]["2026_FULL"]
    out["verdict"] = (
        "CONFIRMADA"
        if full["trades"] > 0
        and (full["mean_net_bps"] or 0) > 0
        and np.isfinite(full["p_mean_le_0"])
        and full["p_mean_le_0"] < 0.05
        else "NO_CONFIRMADA"
    )
    out["written_at"] = datetime.now(UTC).isoformat()
    out["reference"] = args.reference
    out_path.write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
    print(json.dumps({k: out["periods"][k] for k in out["periods"]}, indent=1, default=float))
    print("VEREDICTO:", out["verdict"])


if __name__ == "__main__":
    main()

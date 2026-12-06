"""EXP-0012d (Misión 006) — Diagnóstico POST HOC del holdout 2026 ya usado (no cambia el veredicto).

La confirmación única EXP-0012 dio NO CONFIRMADA. Este script explica por qué, sin elegir ni
ajustar nada: el holdout 2026 ya no sirve para confirmar ninguna estrategia (DEC-041).

1. Descomposición de las operaciones de la estrategia congelada en 2026: bruto, costes y funding;
   largos frente a cortos; salidas por tiempo o por stop; resultado por mes.
2. Familia completa en 2026: media neta de las 18 variantes de H-023 (¿falló solo la variante
   elegida o toda la familia?).
3. Contexto del mercado: rendimiento y volatilidad de ETH, y frecuencia de la señal, en 2026
   frente a DEV (2022-2023) y selección (2024-2025).
Escribe experiments/results/EXP-0012_diagnostics.json.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import exp_0010_selection as sel  # noqa: E402

from oracle.futures.hypotheses import families  # noqa: E402
from oracle.futures.lab import Costs, Panel, build_panel, efficiency, simulate  # noqa: E402
from oracle.storage.datasets import code_version  # noqa: E402
from oracle.workspace import Workspace  # noqa: E402

OUT = ROOT / "experiments" / "results" / "EXP-0012_diagnostics.json"
CONF = ROOT / "experiments" / "results" / "EXP-0012_confirmation.json"
HOLDOUT, RESERVE = "HISTORICAL_BLIND_HOLDOUT", "CONFIRMATION_RESERVE_2025"
REASON = (
    "EXP-0012d (Misión 006): diagnóstico post hoc del holdout 2026 ya usado por la confirmación "
    "única EXP-0012 (NO CONFIRMADA); no se elige ni ajusta nada"
)
PERIODS = {
    "DEV": ("2022-01-01", "2024-01-01"),
    "SELECCION": ("2024-01-08", "2026-01-01"),
    "HOLDOUT_2026": ("2026-01-01", "2026-12-01"),
}


def ts(s: str) -> int:
    return int(datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp())


def load(ws: Workspace, dataset_id: str) -> pl.DataFrame:
    return ws.datasets.load(
        dataset_id,
        holdout="allow_only",
        allow_windows=(HOLDOUT, RESERVE),
        reason=REASON,
        purpose="research",
    )


def holdout_panel(ws: Workspace, asset: str, new: dict[str, dict[str, str]]) -> Panel:
    """El mismo panel que construyó EXP-0012 (2025-01-01 … 2026-12-01), sin volver a descargar."""
    in8 = json.loads((ROOT / "experiments/results/EXP-0008_inputs.json").read_text())
    in9 = json.loads((ROOT / "experiments/results/EXP-0009_inputs.json").read_text())
    lo25 = datetime(2025, 1, 1, tzinfo=UTC)

    def both(key: str, inputs: dict[str, Any], new_id: str | None, col: str, a: str) -> Any:
        parts = []
        old = inputs["datasets"].get(f"{a}|{key}")
        if old is not None:
            parts.append(load(ws, old["dataset_id"]).filter(pl.col(col) >= lo25))
        if new_id is not None:
            parts.append(load(ws, new_id))
        return pl.concat(parts, how="vertical").sort(col) if parts else None

    ref = "BTCUSDT_PERP" if asset.startswith("ETH") else "ETHUSDT_PERP"
    return build_panel(
        asset,
        both("klines_monthly", in8, new[asset]["klines_monthly"], "ts_open", asset),
        both("fundingRate_monthly", in8, new[asset]["fundingRate_monthly"], "ts", asset),
        premium=both(
            "premiumIndexKlines_monthly",
            in9,
            new[asset].get("premiumIndexKlines_monthly"),
            "ts_open",
            asset,
        ),
        ref_bars=both("klines_monthly", in8, new[ref]["klines_monthly"], "ts_open", ref),
    )


def in_period(p: Panel, idx: np.ndarray, a: str, b: str) -> np.ndarray:
    return np.asarray((p.t[idx] >= ts(a)) & (p.t[idx] < ts(b)))


def decompose(p: Panel, tr: Any, m: np.ndarray, costs: Costs) -> dict[str, Any]:
    if not m.any():
        return {"trades": 0}
    net, gross, fund = tr.net[m], tr.gross[m], tr.funding[m]
    cost = gross + fund - net  # comisiones + deslizamiento (lo que no es bruto ni funding)
    out: dict[str, Any] = {
        "trades": int(m.sum()),
        "mean_gross_bps": float(gross.mean() * 1e4),
        "mean_costs_bps": float(cost.mean() * 1e4),
        "mean_funding_bps": float(fund.mean() * 1e4),
        "mean_net_bps": float(net.mean() * 1e4),
        "hit_rate_net": float((net > 0).mean()),
        "hit_rate_gross": float((gross > 0).mean()),
        "stopped": int(tr.stopped[m].sum()),
    }
    for sd, name in ((1, "LARGO"), (-1, "CORTO")):
        mm = m & (tr.side == sd)
        out[name] = (
            {
                "trades": int(mm.sum()),
                "mean_net_bps": float(tr.net[mm].mean() * 1e4),
                "hit_rate": float((tr.net[mm] > 0).mean()),
            }
            if mm.any()
            else {"trades": 0}
        )
    return out


def market(p: Panel, a: str, b: str, er_thr: float, L: int) -> dict[str, Any]:
    lo, hi = int(np.searchsorted(p.t, ts(a))), int(np.searchsorted(p.t, ts(b)))
    c = p.c[lo:hi]
    c = c[np.isfinite(c)]
    r = np.diff(np.log(c))
    er = efficiency(p, L)[lo:hi]
    er = er[np.isfinite(er)]
    days = (p.t[hi - 1] - p.t[lo]) / 86400 if hi > lo else 0
    return {
        "eth_return": float(c[-1] / c[0] - 1) if c.size > 1 else None,
        "eth_vol_ann": float(r.std(ddof=1) * np.sqrt(24 * 365)) if r.size > 2 else None,
        "share_hours_er_ge_thr": float((er >= er_thr).mean()) if er.size else None,
        "er_median": float(np.median(er)) if er.size else None,
        "days": float(days),
    }


def main() -> None:
    conf = json.loads(CONF.read_text())
    if conf.get("verdict") != "NO_CONFIRMADA":
        raise SystemExit("este diagnóstico es para la confirmación EXP-0012 ya ejecutada")
    frozen = conf["frozen"]
    asset, fam_name = frozen["asset"], frozen["family"]
    params = {k: float(v) for k, v in frozen["params"].items()}
    h, stop_k = int(params.pop("h")), float(frozen["stop_k"])
    fam = next(f for f in families() if f.name == fam_name)
    costs = Costs()
    ws = Workspace.open(ROOT)
    ph = holdout_panel(ws, asset, conf["new_datasets"])
    pd_ = sel.panels(ws)[asset]  # DEV + selección (2022-2025), mismo acceso que EXP-0010
    out: dict[str, Any] = {
        "code_version": code_version(ROOT),
        "note": "Diagnóstico POST HOC; no altera el veredicto de EXP-0012 ni se usa para elegir.",
        "frozen_variant": frozen["variant"],
        "strategy": {},
        "monthly_2026_net_bps_sum": {},
        "family_2026_mean_net_bps": {},
        "family_selection_mean_net_bps": {},
        "market": {},
    }
    for name, (a, b) in PERIODS.items():
        p = ph if name == "HOLDOUT_2026" else pd_
        tr = simulate(p, fam.fn(p, params), h, costs, stop_k=stop_k)
        out["strategy"][name] = decompose(p, tr, in_period(p, tr.entry_i, a, b), costs)
        out["market"][name] = market(p, a, b, params["er"], int(params["L"]))
        n_years = out["market"][name]["days"] / 365.25
        out["strategy"][name]["trades_per_year"] = (
            out["strategy"][name]["trades"] / n_years if n_years else None
        )
    tr = simulate(ph, fam.fn(ph, params), h, costs, stop_k=stop_k)
    m26 = in_period(ph, tr.entry_i, *PERIODS["HOLDOUT_2026"])
    months = [datetime.fromtimestamp(int(x), UTC).strftime("%Y-%m") for x in ph.t[tr.entry_i]]
    for mo in sorted({mo for mo, ok in zip(months, m26, strict=True) if ok}):
        mm = m26 & np.array([x == mo for x in months])
        out["monthly_2026_net_bps_sum"][mo] = {
            "trades": int(mm.sum()),
            "sum_net_bps": float(tr.net[mm].sum() * 1e4),
        }
    for v, hz in fam.variants():
        for name, p, key in (
            ("HOLDOUT_2026", ph, "family_2026_mean_net_bps"),
            ("SELECCION", pd_, "family_selection_mean_net_bps"),
        ):
            t2 = simulate(p, fam.fn(p, v.kw()), hz, costs, stop_k=stop_k)
            mm = in_period(p, t2.entry_i, *PERIODS[name])
            out[key][v.key] = {
                "trades": int(mm.sum()),
                "mean_net_bps": float(t2.net[mm].mean() * 1e4) if mm.any() else None,
            }
    fam26 = [x["mean_net_bps"] for x in out["family_2026_mean_net_bps"].values() if x["trades"]]
    out["family_2026_summary"] = {
        "variants": len(fam26),
        "positive": int(sum(1 for x in fam26 if x is not None and x > 0)),
        "median_mean_net_bps": float(np.median([x for x in fam26 if x is not None])),
    }
    out["written_at"] = datetime.now(UTC).isoformat()
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {k: out[k] for k in ("strategy", "family_2026_summary", "market")},
            indent=1,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()

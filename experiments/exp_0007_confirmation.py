"""EXP-0007 — Confirmación en la reserva 2025 de las candidatas que avanzaron en EXP-0006.

Prerregistro vinculante: docs/PREREGISTRATION_EXP-0006.md §5. Solo se evalúan las candidatas que
AVANZARON (experiments/results/EXP-0006.json), con su especificación y artefactos congelados.
Datos: velas de 1 min PUBLICADAS de CONFIRMATION_RESERVE_2025 [2025-02-19, 2026-01-01), cargadas con
autorización auditada; calentamiento con los minutos de ADDITIONAL (2025-01-01 … 2025-02-18).
Contrato MA0 (no hay velas de 1 s en la reserva). Veredicto por candidata:
  CONFIRMADA  ⇔ p conservador ajustado por Holm (sobre las candidatas avanzadas) < 0,05 y límite
                inferior del IC 95 % (bootstrap por días) de EV(0,80) > 0;
  REFUTADA    ⇔ límite superior del IC 95 % de EV(0,80) < 0;
  NO CONCLUYENTE en otro caso.

Uso: uv run python experiments/exp_0007_confirmation.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exp_0005_discovery as X  # noqa: N812
import exp_0006_screening as S  # noqa: N812

from oracle.domain import UseCase
from oracle.lab import features as F  # noqa: N812
from oracle.lab.artifacts import load_verified
from oracle.lab.data import HORIZONS, MINUTE_COLUMNS, lab_frame, with_ma0
from oracle.lab.evaluate import Market, classify_idx, full_summary, quick, select
from oracle.lab.rules import all_rules
from oracle.simulation.metrics import holm
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = X.ROOT
CANDS = ROOT / "experiments" / "candidates" / "EXP-0006_candidates.json"
SCREEN = ROOT / "experiments" / "results" / "EXP-0006.json"
INPUTS = ROOT / "experiments" / "results" / "EXP-0007_inputs.json"
OUT_JSON = ROOT / "experiments" / "results" / "EXP-0007.json"
OUT_MD = ROOT / "docs" / "research" / "EXP-0007_CONFIRMATION.md"
WINDOW = "CONFIRMATION_RESERVE_2025"
REASON = "EXP-0007: confirmación prerregistrada (docs/PREREGISTRATION_EXP-0006.md §5)"
RESERVE = (S._ep("2025-02-19"), S._ep("2026-01-01"))
WARM = (S._ep("2025-01-01"), S._ep("2025-02-19"))
ALPHA = 0.05


def reserve_minutes(ws: Workspace, ids: list[str]) -> pl.DataFrame:
    parts = []
    for i in ids:
        df = ws.datasets.load(
            i,
            holdout="allow",
            allow_windows=(WINDOW,),
            reason=REASON,
            purpose="research",
            use=UseCase.HISTORICAL_RESEARCH,
        )
        if set(df.get_column("interval_seconds").unique().to_list()) != {60}:
            raise RuntimeError(f"{i}: no son velas de 1 min")
        parts.append(df.filter(pl.col("n_trades") > 0).select(MINUTE_COLUMNS))
    out = pl.concat(parts).sort("ts_open")
    if out.get_column("ts_open").n_unique() != out.height:
        raise RuntimeError("minutos duplicados en la reserva")
    return out


def frames(ws: Workspace, inputs: dict[str, Any], spec: dict[str, Any]) -> dict[str, pl.DataFrame]:
    raw = {}
    for a in X.ASSETS:
        warm = (
            lab_frame(ws, ROOT, a, "SCREENING")
            .filter(
                (pl.col("ts_open").dt.epoch("s") >= WARM[0])
                & (pl.col("ts_open").dt.epoch("s") < WARM[1])
            )
            .select(MINUTE_COLUMNS)
        )
        res = reserve_minutes(ws, [m["dataset_id"] for m in inputs["assets"][a]])
        mf = with_ma0(pl.concat([warm, res]))
        # L1 no existe en la reserva (sin velas de 1 s): se marca como no evaluable.
        raw[a] = mf.with_columns(pl.lit("NOT_EVALUABLE").alias(f"out_l1_{h}") for h in HORIZONS)
    out = {}
    for a in X.ASSETS:
        other = raw["ETHUSDT" if a == "BTCUSDT" else "BTCUSDT"]
        hmm = load_verified(ROOT, f"EXP-0006_HMM_{a}", spec["hmm_artifacts"][a]["sha256"])
        out[a] = S.apply_hmm(F.build(raw[a], other), hmm)
        X.log("variables", a, out[a].height)
    return out


def direction(
    c: dict[str, Any], f: pl.DataFrame, x: np.ndarray, spec: dict[str, Any], names: list[str]
) -> tuple[np.ndarray, str]:
    rules = {r.key: r for r in all_rules()}
    h = int(c["horizon"])
    if c["kind"] == "rule":
        return rules[c["key"]].direction(f), c["key"]
    key = f"{c['model']}_{h}" if c["kind"] == "model" else f"META_{c['base']}_{h}"
    art = spec["model_artifacts"][key]
    obj = load_verified(ROOT, Path(art["file"]).stem, art["sha256"])
    if obj["features"] != names:
        raise RuntimeError(f"{key}: variables distintas de las congeladas")
    ok = f.get_column("feat_ok").to_numpy()
    p = np.full(f.height, np.nan)
    p[ok] = np.mean([mm.predict(x[ok]) for mm in obj["models"].values()], axis=0)
    tau = float(c["tau"])
    if c["kind"] == "model":
        return np.where(p >= tau, 1, np.where(p <= 1 - tau, -1, 0)).astype(
            np.int8
        ), f"{c['model']}(tau={tau:g})"
    base = rules[c["base"]].direction(f)
    return np.where(np.isfinite(p) & (p >= tau), base, 0).astype(
        np.int8
    ), f"META[{c['base']}](tau={tau:g})"


def evaluate(d: np.ndarray, m: Market, h: int, seed: int) -> dict[str, Any]:
    in_res = (m.signal_ts >= RESERVE[0]) & (m.signal_ts < RESERVE[1])
    dd = np.where(in_res, d, 0).astype(np.int8)
    i = select(dd, m, h)
    c = classify_idx(dd, m, h, i, "ma0")
    full = full_summary(c, m.day[i], boot=2000, seed=seed)
    months = m.signal_ts[i].astype("datetime64[s]").astype("datetime64[M]").astype(str)
    by_month = {mo: quick(c[months == mo]) for mo in np.unique(months)}
    return {
        "ma0": X._compact(full),
        "p_cons_0.80": full.get("by_payout", {}).get("0.80", {}).get("p_one_sided_conservative"),
        "p_exact_0.80": full.get("by_payout", {}).get("0.80", {}).get("p_exact_one_sided"),
        "by_month": by_month,
        "trades_per_day": float(i.size / max(np.unique(m.day[i]).size, 1)),
    }


def main() -> None:
    started = code_version(ROOT)
    if started.endswith("+dirty") or started == "unknown":
        raise SystemExit(
            f"árbol no limpio ({started}): la confirmación se ejecuta sobre un commit publicado"
        )
    raw_spec = CANDS.read_bytes()
    spec = json.loads(raw_spec)
    screen = json.loads(SCREEN.read_text())
    if screen["candidates_sha256"] != hashlib.sha256(raw_spec).hexdigest():
        raise SystemExit("las candidatas no coinciden con las del cribado")
    advanced = screen["advanced"]
    inputs = json.loads(INPUTS.read_text())
    ws = Workspace.open(ROOT)
    fs = frames(ws, inputs, spec)
    cols = F.feature_columns(fs["BTCUSDT"])
    names = [*cols, "asset_eth"]
    ms = {a: X.market(f) for a, f in fs.items()}
    mats = {}
    for k, a in enumerate(X.ASSETS):
        xm = fs[a].select(cols).to_numpy().astype(np.float32)
        mats[a] = np.column_stack([xm, np.full(xm.shape[0], float(k), dtype=np.float32)])
    results = []
    for cid in advanced:
        n = int(cid[1:])
        c = spec["candidates"][n - 1]
        a, h = c["asset"], int(c["horizon"])
        d, label = direction(c, fs[a], mats[a], spec, names)
        r = {
            "id": cid,
            "kind": c["kind"],
            "label": label,
            "asset": a,
            "horizon": h,
            **evaluate(d, ms[a], h, X.SEED + 7000 + n),
        }
        results.append(r)
        X.log(
            "confirmación",
            cid,
            label,
            a,
            h,
            r["ma0"].get("evaluable"),
            r["ma0"].get("win_rate_nontie"),
        )
    adj = holm({r["id"]: float(r["p_cons_0.80"] or 1.0) for r in results})
    for r in results:
        ci = r["ma0"].get("ev_ci95_0.80") or [np.nan, np.nan]
        r["p_holm"] = adj[r["id"]]
        if adj[r["id"]] < ALPHA and ci[0] > 0:
            r["verdict"] = "CONFIRMADA"
        elif ci[1] < 0:
            r["verdict"] = "REFUTADA"
        else:
            r["verdict"] = "NO CONCLUYENTE"
    payload = {
        "experiment": "EXP-0007",
        "code_version": started,
        "candidates_sha256": hashlib.sha256(raw_spec).hexdigest(),
        "reserve": [
            datetime.fromtimestamp(RESERVE[0], UTC).isoformat(),
            datetime.fromtimestamp(RESERVE[1], UTC).isoformat(),
        ],
        "run_at": datetime.now(UTC).isoformat(),
        "advanced": advanced,
        "results": results,
    }
    OUT_JSON.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, default=float), encoding="utf-8"
    )
    lines = [
        "# EXP-0007 — Confirmación en la reserva 2025 (generado automáticamente)\n",
        f"Ejecución {payload['run_at']} · código `{started}` · reserva {payload['reserve'][0]} … {payload['reserve'][1]} · contrato MA0 · velas de 1 min publicadas.\n",
        "| Id | Candidata | Activo | h | n | Acierto | EV(0,80) [IC 95 %] | EV(0,85) | p cons. | p Holm | Ops/día | Veredicto |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        m = r["ma0"]
        ci = m.get("ev_ci95_0.80") or [np.nan, np.nan]
        ev = m.get("ev") or {}
        lines.append(
            f"| {r['id']} | {r['label']} | {r['asset']} | {r['horizon']} | {m.get('evaluable')} | {S_fmt(m.get('win_rate_nontie'))} | "
            f"{S_fmt(ev.get('0.80'))} [{S_fmt(ci[0])}, {S_fmt(ci[1])}] | {S_fmt(ev.get('0.85'))} | {S_fmt(r['p_cons_0.80'])} | {S_fmt(r['p_holm'])} | "
            f"{r['trades_per_day']:.2f} | **{r['verdict']}** |"
        )
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    X.log("veredictos", {r["id"]: r["verdict"] for r in results})


def S_fmt(x: Any, nd: int = 4) -> str:  # noqa: N802
    return "—" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{nd}f}"


if __name__ == "__main__":
    main()

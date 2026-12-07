"""M010.1 — Prueba de fidelidad del evaluador C25 con el canal congelado.

1. **Igualdad con el canal original** (`exp_0006_screening.load_frames` + `exp_0007.direction`)
   sobre todo VALIDATION 2024 (datos no protegidos): decisiones idénticas y |Δp| = 0.
2. **Reproducción del resultado publicado de EXP-0006** para C25 en VALIDATION: 2.415 evaluables,
   1.400 ganadas, 1.012 perdidas y 3 empates.
3. **Solo información ≤ t:** invariancia de prefijo en 30 eventos base (recalculando con los datos
   cortados en t).
4. **Sensibilidad al historial del HMM:** coincidencia de estado si solo se ven los últimos W
   minutos. Es la limitación de cualquier ejecución en vivo con historial corto.
5. **Coherencia con el libro prospectivo de M009:** las C25 operadas desde el congelamiento deben
   coincidir con las del libro.

Escribe experiments/results/M010_c25_fidelity.json y M010_c25_prospective.json.
Uso diario (T+1, solo el estado prospectivo): `... m010_c25_fidelity.py --prospective-only`.
"""

from __future__ import annotations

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
import exp_0007_confirmation as C7  # noqa: N812
import m009_binary_prospective as P9  # noqa: N812
from m010_c25 import CANDS_SHA256, C25Evaluator

from oracle.domain import UseCase
from oracle.lab.data import HORIZONS, MINUTE_COLUMNS, lab_frame, with_ma0
from oracle.lab.evaluate import classify_idx, select
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = X.ROOT
RES = ROOT / "experiments" / "results"
OUT = RES / "M010_c25_fidelity.json"
OUT_P = RES / "M010_c25_prospective.json"
REASON = "M010.1: estado detallado de C25 en la prospectiva (addendum PREREGISTRATION_M009_BINARY)"
EXPECTED = {"evaluable": 2415, "wins": 1400, "losses": 1012, "ties": 3}


def raw_minutes(ws: Workspace) -> dict[str, pl.DataFrame]:
    """Los mismos minutos que EXP-0006 (calentamiento desde 2023-12-01 + SCREENING)."""
    out = {}
    for a in X.ASSETS:
        dev = lab_frame(ws, ROOT, a, "DISCOVERY")
        warm = dev.filter(pl.col("ts_open").dt.epoch("s") >= S.WARMUP_FROM)
        out[a] = pl.concat([warm, lab_frame(ws, ROOT, a, "SCREENING")])
    return out


def counts(d: np.ndarray, f: pl.DataFrame) -> dict[str, int]:
    m = X.market(f)
    dd = np.where(S.period_mask(m, "VALIDATION"), d, 0).astype(np.int8)
    i = select(dd, m, 900)
    c = classify_idx(dd, m, 900, i, "ma0")
    return {
        "evaluable": int(np.isfinite(c).sum()),
        "wins": int((c == 1).sum()),
        "losses": int((c == -1).sum()),
        "ties": int((c == 0).sum()),
    }


def sub(raw: dict[str, pl.DataFrame], lo: int, hi: int) -> dict[str, pl.DataFrame]:
    """Minutos con apertura en [lo, hi) de ambos activos (``hi`` excluido)."""
    return {
        a: df.filter(
            (pl.col("ts_open").dt.epoch("s") >= lo) & (pl.col("ts_open").dt.epoch("s") < hi)
        )
        for a, df in raw.items()
    }


def at(dec: pl.DataFrame, t: int) -> dict[str, Any]:
    r = dec.filter(pl.col("signal_ts") == t).row(0, named=True)
    return {"status": r["status"], "p": r["p"], "decision": r["decision"]}


def prefix_and_windows(
    ev: C25Evaluator, raw: dict[str, pl.DataFrame], full: pl.DataFrame
) -> dict[str, Any]:
    """(a) Invariancia de prefijo: historial desde el inicio del canal (2023-12-01) cortado en t.
    (b) Suficiencia del historial: solo los últimos W minutos antes de t, frente al canal completo.
    La variable de régimen (`causal_daily_percentile`) necesita ≥ 15 de los 30 días UTC previos."""
    cand = full.filter(
        pl.col("status").is_in(["ACEPTADA", "RECHAZADA"])
        & (pl.col("signal_ts") >= S._ep("2024-02-15"))
        & (pl.col("signal_ts") < S._ep("2025-01-01"))
    )
    rng = np.random.default_rng(20261207)
    pick = sorted(
        rng.choice(cand.get_column("signal_ts").to_numpy(), size=30, replace=False).tolist()
    )
    start = int(S.WARMUP_FROM)
    prefix_ok, max_dp = 0, 0.0
    for t in pick[:6]:
        a = at(full, t)
        cut = sub(raw, start, t)  # velas con apertura < t: la última cierra en t
        b = at(ev.decide(ev.frames(cut["ETHUSDT"], cut["BTCUSDT"])), t)
        prefix_ok += int(a["status"] == b["status"] and a["decision"] == b["decision"])
        max_dp = max(max_dp, abs(a["p"] - b["p"]))
    windows: dict[str, dict[str, float]] = {}
    for t in pick:
        a = at(full, t)
        for w in (400, 5000, 20160, 44640, 64800):
            cw = sub(raw, t - 60 * w, t)
            c = at(ev.decide(ev.frames(cw["ETHUSDT"], cw["BTCUSDT"])), t)
            d = windows.setdefault(f"{w}_min", {"same_status": 0, "max_abs_dp": 0.0})
            d["same_status"] += int(c["status"] == a["status"])
            if np.isfinite(a["p"]) and np.isfinite(c["p"]):
                d["max_abs_dp"] = max(d["max_abs_dp"], abs(a["p"] - c["p"]))
    return {
        "prefix_events": 6,
        "prefix_identical": prefix_ok,
        "prefix_max_abs_dp": max_dp,
        "window_events": len(pick),
        "history_window_vs_full": windows,
    }


def prospective(ev: C25Evaluator) -> dict[str, Any]:
    ws = Workspace.open(ROOT)
    done = json.loads(P9.INPUTS.read_text())
    raw = {}
    for a in X.ASSETS:
        parts = [
            ws.datasets.load(
                v["dataset_id"],
                holdout="allow_only",
                allow_windows=P9.WINDOWS,
                reason=REASON,
                purpose="research",
                use=UseCase.HISTORICAL_RESEARCH,
            )
            .filter(pl.col("n_trades") > 0)
            .select(MINUTE_COLUMNS)
            for k, v in sorted(done.items())
            if k.startswith(f"{a}|")
        ]
        mf = with_ma0(pl.concat(parts).unique(subset=["ts_open"]).sort("ts_open"))
        raw[a] = mf.with_columns(pl.lit("NOT_EVALUABLE").alias(f"out_l1_{h}") for h in HORIZONS)
    frozen = int(datetime.fromisoformat(ev.spec["frozen_at"]).timestamp())
    fs = ev.frames(raw["ETHUSDT"], raw["BTCUSDT"])
    dec = ev.decide(fs)
    m = X.market(fs["ETHUSDT"])
    d = np.where(
        dec.get_column("signal_ts").to_numpy() >= frozen, dec.get_column("decision").to_numpy(), 0
    ).astype(np.int8)
    idx = select(d, m, 900)
    ts_arr = dec.get_column("signal_ts").to_numpy()
    cls = classify_idx(d, m, 900, idx, "ma0")
    operated = {int(ts_arr[int(i)]): float(c) for i, c in zip(idx, cls, strict=True)}
    rows = dec.filter(
        (pl.col("signal_ts") >= frozen) & (pl.col("status") != "SIN_EVENTO")
    ).to_dicts()
    lab = {1.0: "WIN", -1.0: "LOSS", 0.0: "TIE"}
    events = [
        {
            "signal_ts": datetime.fromtimestamp(r["signal_ts"], UTC).isoformat(),
            "z5": r["z5"],
            "base": {1: "CALL", -1: "PUT", 0: "—"}[r["base"]],
            "p": None if not np.isfinite(r["p"]) else r["p"],
            "status": r["status"],
            "operated": r["signal_ts"] in operated,
            "outcome_ma0": lab.get(operated.get(r["signal_ts"], np.nan)),
        }
        for r in rows
    ]
    ledger = [
        r
        for r in (json.loads(x) for x in P9.LEDGER.read_text().splitlines())
        if r["strategy"] == "C25"
    ]
    led = {r["signal_ts"]: (r["direction"], r["outcome"]) for r in ledger}
    mine = {e["signal_ts"]: (e["base"], e["outcome_ma0"]) for e in events if e["operated"]}
    return {
        "events": events,
        "counts": {
            s: sum(e["status"] == s for e in events)
            for s in ("ACEPTADA", "RECHAZADA", "DATOS_INSUFICIENTES")
        },
        "operated": len(mine),
        "matches_m009_ledger": mine == led,
        "m009_ledger_c25": len(led),
        "data_days": [P9.WARM_FROM.isoformat(), max(k.split("|")[2] for k in done)],
    }


def main() -> None:
    if "--prospective-only" in sys.argv:  # actualización diaria (T+1) del estado de C25
        pro = prospective(C25Evaluator())
        OUT_P.write_text(json.dumps(pro, indent=1, default=float) + "\n", encoding="utf-8")
        print(
            pro["counts"], "operadas", pro["operated"], "= libro M009:", pro["matches_m009_ledger"]
        )
        return
    ws = Workspace.open(ROOT)
    ev = C25Evaluator()
    raw = raw_minutes(ws)
    spec = ev.spec
    orig = S.load_frames(ws, spec)  # canal original
    x_orig, names = ev.matrix(orig)
    d_orig, _label = C7.direction(ev.c, orig["ETHUSDT"], x_orig, spec, names)
    mine_fs = ev.frames(raw["ETHUSDT"], raw["BTCUSDT"])
    dec = ev.decide(mine_fs)
    same = bool(np.array_equal(dec.get_column("decision").to_numpy(), d_orig))
    c_orig, c_mine = (
        counts(d_orig, orig["ETHUSDT"]),
        counts(dec.get_column("decision").to_numpy(), mine_fs["ETHUSDT"]),
    )
    st = dec.get_column("status").value_counts().to_dicts()
    out = {
        "candidates_sha256": CANDS_SHA256,
        "model_sha256": ev.model_sha256,
        "identical_decisions_validation_frames": same,
        "rows": dec.height,
        "status_counts_2023_12_to_2025_02": {r["status"]: r["count"] for r in st},
        "exp0006_validation_published": EXPECTED,
        "exp0006_validation_original_pipeline": c_orig,
        "exp0006_validation_m010_evaluator": c_mine,
        "reproduces_published": c_mine == EXPECTED,
        "prefix_and_history": prefix_and_windows(ev, raw, dec),
        "code_version": code_version(ROOT),
        "written_at": datetime.now(UTC).isoformat(),
    }
    pro = prospective(ev)
    out["prospective_matches_m009_ledger"] = pro["matches_m009_ledger"]
    out["prospective_counts"] = pro["counts"]
    OUT.write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
    OUT_P.write_text(json.dumps(pro, indent=1, default=float) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {k: v for k, v in out.items() if k not in ("status_counts_2023_12_to_2025_02",)},
            indent=1,
            default=float,
        )
    )


if __name__ == "__main__":
    main()

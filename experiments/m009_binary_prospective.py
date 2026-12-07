"""M009 — Evaluación prospectiva de C13, C25 y C20 con sus reglas y modelos CONGELADOS (EXP-0006).

Protocolo: docs/PREREGISTRATION_EXP-0006.md §6 (sin cambios) más el addendum
docs/research/PREREGISTRATION_M009_BINARY.md (monitor secuencial siempre válido y libro con cadena de
hashes).
- Datos: velas de 1 min de Binance spot (BTCUSDT y ETHUSDT) en archivos diarios de Binance Vision
  (T+1, solo investigación). Calentamiento desde 2026-11-22.
- Decisiones: solo con instante de señal ≥ congelamiento (2026-12-06T02:07:10Z).
- Contrato: MA0, pago 0,80, empates reembolsados.

Las decisiones se calculan después de publicarse el día (T+1), con código y modelos congelados. Por
eso se marcan ``registered_before_outcome = false``. El registro previo al resultado lo hace el
panel en vivo (C13 exacta y eventos base de C25).

Uso: uv run --no-sync python experiments/m009_binary_prospective.py [--until AAAA-MM-DD]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exp_0005_discovery as X  # noqa: N812
import exp_0006_screening as S  # noqa: N812
import exp_0007_confirmation as C7  # noqa: N812

from oracle.binary import ledger
from oracle.binary.sequential import monitor
from oracle.domain import UseCase
from oracle.ingestion.binance_vision import SourceUnavailableError
from oracle.ingestion.pipeline import ingest_binance
from oracle.lab import features as F  # noqa: N812
from oracle.lab.artifacts import load_verified
from oracle.lab.data import HORIZONS, MINUTE_COLUMNS, with_ma0
from oracle.lab.evaluate import classify_idx, select
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = X.ROOT
RES = ROOT / "experiments" / "results"
INPUTS = RES / "M009_binary_inputs.json"
LEDGER = RES / "M009_binary_ledger.jsonl"
OUT = RES / "M009_binary_prospective.json"
WARM_FROM = date(2026, 11, 22)
WINDOWS = ("HISTORICAL_BLIND_HOLDOUT", "EXCLUSION_2026_12_01_TO_06", "PROSPECTIVE_TEST")
REASON = (
    "M009: prospectiva de C13/C25/C20 congeladas (PREREGISTRATION_EXP-0006 §6 + addendum "
    "PREREGISTRATION_M009_BINARY); calentamiento desde 2026-11-22"
)
STRATS = {"C13": 13, "C20": 20, "C25": 25}
PAYOUT = 0.80
CHECKPOINTS = ("2027-03-07", "2027-06-07")


def ingest(ws: Workspace, until: date) -> dict[str, Any]:
    done: dict[str, Any] = json.loads(INPUTS.read_text()) if INPUTS.exists() else {}
    for a in X.ASSETS:
        d = WARM_FROM
        while d <= until:
            key = f"{a}|klines_1m|{d.isoformat()}"
            if key not in done:
                try:
                    man = ingest_binance(
                        ws,
                        symbol=a,
                        data_type="klines",
                        start=d,
                        end=d,
                        interval="1m",
                        allow_windows=WINDOWS,
                        reason=REASON,
                    )
                except SourceUnavailableError:
                    break  # día aún no publicado (T+1): se para aquí
                done[key] = {"dataset_id": man.dataset_id, "rows": man.n_rows}
                INPUTS.write_text(json.dumps(done, indent=1, sort_keys=True) + "\n")
            d += timedelta(days=1)
    return done


def minutes(ws: Workspace, done: dict[str, Any], a: str) -> pl.DataFrame:
    parts = []
    for k, v in sorted(done.items()):
        if not k.startswith(f"{a}|"):
            continue
        df = ws.datasets.load(
            v["dataset_id"],
            holdout="allow_only",
            allow_windows=WINDOWS,
            reason=REASON,
            purpose="research",
            use=UseCase.HISTORICAL_RESEARCH,
        )
        parts.append(df.filter(pl.col("n_trades") > 0).select(MINUTE_COLUMNS))
    out = with_ma0(pl.concat(parts).unique(subset=["ts_open"]).sort("ts_open"))
    # L1 no existe sin velas de 1 s (igual que en EXP-0007): no evaluable.
    return out.with_columns(pl.lit("NOT_EVALUABLE").alias(f"out_l1_{h}") for h in HORIZONS)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--until", default=(datetime.now(UTC).date() - timedelta(days=1)).isoformat())
    until = date.fromisoformat(ap.parse_args().until)
    started = code_version(ROOT)
    spec_raw = C7.CANDS.read_bytes()
    spec = json.loads(spec_raw)
    frozen_ts = int(datetime.fromisoformat(spec["frozen_at"]).timestamp())
    ws = Workspace.open(ROOT)
    done = ingest(ws, until)
    raw = {a: minutes(ws, done, a) for a in X.ASSETS}
    fs = {}
    for a in X.ASSETS:
        other = raw["ETHUSDT" if a == "BTCUSDT" else "BTCUSDT"]
        hmm = load_verified(ROOT, f"EXP-0006_HMM_{a}", spec["hmm_artifacts"][a]["sha256"])
        fs[a] = S.apply_hmm(F.build(raw[a], other), hmm)
    cols = F.feature_columns(fs["BTCUSDT"])
    names = [*cols, "asset_eth"]
    ms = {a: X.market(f) for a, f in fs.items()}
    mats = {}
    for k, a in enumerate(X.ASSETS):
        xm = fs[a].select(cols).to_numpy().astype(np.float32)
        mats[a] = np.column_stack([xm, np.full(xm.shape[0], float(k), dtype=np.float32)])
    records, summary = [], {}
    for cid, n in STRATS.items():
        c = spec["candidates"][n - 1]
        a, h = c["asset"], int(c["horizon"])
        d, label = C7.direction(c, fs[a], mats[a], spec, names)
        m = ms[a]
        d = np.where(m.signal_ts >= frozen_ts, d, 0).astype(np.int8)
        idx = select(d, m, h)
        cls = classify_idx(d, m, h, idx, "ma0")
        w = int((cls == 1).sum())
        lo = int((cls == -1).sum())
        ti = int((cls == 0).sum())
        lab = {1.0: "WIN", -1.0: "LOSS", 0.0: "TIE"}
        for i, cv in zip(idx, cls, strict=True):
            outcome = lab.get(float(cv), "NOT_EVALUABLE")
            ts = datetime.fromtimestamp(int(m.signal_ts[i]), UTC).isoformat()
            records.append(
                {
                    "key": f"{cid}|{ts}|BINANCE_SPOT_MA0",
                    "strategy": cid,
                    "label": label,
                    "asset": a,
                    "horizon_s": h,
                    "signal_ts": ts,
                    "direction": "CALL" if d[i] > 0 else "PUT",
                    "outcome": outcome,
                    "venue": "BINANCE_SPOT_MA0 (referencia, no es una plataforma)",
                    "registered_before_outcome": False,
                    "source": "Binance Vision 1m diario (T+1), modelo congelado",
                    "candidates_sha256": hashlib.sha256(spec_raw).hexdigest(),
                    "code_version": started,
                }
            )
        summary[cid] = {
            "label": label,
            "asset": a,
            "trades": int(idx.size),
            "ties": ti,
            **monitor(w, lo, PAYOUT),
        }
    added = ledger.append(LEDGER, records)
    head = ledger.verify(LEDGER)
    first_day = min(k.split("|")[2] for k in done)
    last_day = max(k.split("|")[2] for k in done)
    out = {
        "protocol": "PREREGISTRATION_EXP-0006 §6 + PREREGISTRATION_M009_BINARY",
        "frozen_at": spec["frozen_at"],
        "data_days": [first_day, last_day],
        "payout": PAYOUT,
        "checkpoints": CHECKPOINTS,
        "strategies": summary,
        "ledger_head": head,
        "ledger_added": added,
        "code_version": started,
        "written_at": datetime.now(UTC).isoformat(),
    }
    OUT.write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
    for cid, s in summary.items():
        print(cid, s["trades"], s["wins"], s["losses"], s["state"], round(s["e_value"], 3))
    print("días", first_day, "…", last_day, "añadidos", added)


if __name__ == "__main__":
    main()

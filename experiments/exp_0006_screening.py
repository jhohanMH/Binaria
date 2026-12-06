"""EXP-0006 (paso 2) — Cribado de las candidatas congeladas en VALIDATION 2024 y ADDITIONAL.

Prerregistro: docs/PREREGISTRATION_EXP-0006.md (publicado ANTES de ejecutar este script).
Candidatas: experiments/candidates/EXP-0006_candidates.json (su SHA-256 está en el prerregistro).
Datos: velas de 1 min desde velas de 1 s de 2024-01-08 … 2025-02-18 (la semana sandbox no existe en
los datos de investigación), con calentamiento desde 2023-12-01 (sin evaluar nada de 2023).

Criterios por candidata (prerregistro §4):
  S1  p unilateral conservador (máx. binomial exacta y p robusto por días), H0: acierto ≤ 5/9, < 0,05
      en VALIDATION (MA0);
  S2  EV(0,80) > 0 en ADDITIONAL (solo si hay ≥ 100 operaciones evaluables; si no, no se aplica);
  S3  EV(0,80) > 0 en VALIDATION con el contrato L1.
  AVANZA a confirmación ⇔ S1 ∧ S2 ∧ S3. Se informa además Holm sobre S1 entre las K candidatas.

Uso: uv run python experiments/exp_0006_screening.py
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

from oracle.lab import features as F  # noqa: N812
from oracle.lab.artifacts import load_verified
from oracle.lab.data import lab_frame
from oracle.lab.evaluate import Market, classify_idx, full_summary, quick, select
from oracle.lab.models import FilteredHMM
from oracle.lab.rules import all_rules
from oracle.simulation.metrics import holm
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = X.ROOT
CANDS = ROOT / "experiments" / "candidates" / "EXP-0006_candidates.json"
OUT_JSON = ROOT / "experiments" / "results" / "EXP-0006.json"
OUT_MD = ROOT / "docs" / "research" / "EXP-0006_SCREENING.md"


def _ep(s: str) -> int:
    return int(datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp())


# Autoprueba (ORACLE_SCREEN_SELFTEST=1): mismo flujo sobre datos de DESCUBRIMIENTO ya usados
# (2023T4), sin cargar 2024 y escribiendo en el directorio temporal. Sirve para verificar el código.
SELFTEST = __import__("os").environ.get("ORACLE_SCREEN_SELFTEST") == "1"
PERIODS = (
    {
        "VALIDATION": (_ep("2023-10-01"), _ep("2023-12-01")),
        "ADDITIONAL": (_ep("2023-12-01"), _ep("2023-12-31")),
    }
    if SELFTEST
    else {
        "VALIDATION": (_ep("2024-01-08"), _ep("2025-01-01")),
        "ADDITIONAL": (_ep("2025-01-01"), _ep("2025-02-19")),
    }
)
WARMUP_FROM = _ep("2023-08-01") if SELFTEST else _ep("2023-12-01")
if SELFTEST:
    OUT_JSON = Path(__import__("tempfile").gettempdir()) / "EXP-0006_selftest.json"
    OUT_MD = Path(__import__("tempfile").gettempdir()) / "EXP-0006_selftest.md"
ALPHA_S1 = 0.05
MIN_ADD = 100


def apply_hmm(f: pl.DataFrame, hmm: FilteredHMM) -> pl.DataFrame:
    x = f.select(
        ((pl.col("close") / pl.col("close").shift(1)).log() * 1e3).clip(-50, 50).fill_null(0.0),
        pl.col("v_15_60").fill_null(0.0).fill_nan(0.0),
    ).to_numpy()
    p = hmm.filter(x)
    return f.with_columns(
        pl.Series("hmm_p_lo", p[:, 0]),
        pl.Series("hmm_p_mid", p[:, 1]),
        pl.Series("hmm_p_hi", p[:, 2]),
    )


def load_frames(ws: Workspace, spec: dict[str, Any]) -> dict[str, pl.DataFrame]:
    raw = {}
    for a in X.ASSETS:
        dev = lab_frame(ws, ROOT, a, "DISCOVERY")
        warm = dev.filter(pl.col("ts_open").dt.epoch("s") >= WARMUP_FROM)
        raw[a] = warm if SELFTEST else pl.concat([warm, lab_frame(ws, ROOT, a, "SCREENING")])
    out = {}
    for a in X.ASSETS:
        other = raw["ETHUSDT" if a == "BTCUSDT" else "BTCUSDT"]
        hmm = load_verified(ROOT, f"EXP-0006_HMM_{a}", spec["hmm_artifacts"][a]["sha256"])
        out[a] = apply_hmm(F.build(raw[a], other), hmm)
        X.log("variables", a, out[a].height)
    return out


def period_mask(m: Market, name: str) -> np.ndarray:
    lo, hi = PERIODS[name]
    return (m.signal_ts >= lo) & (m.signal_ts < hi)


def evaluate(d: np.ndarray, m: Market, h: int, seed: int) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name in PERIODS:
        dd = np.where(period_mask(m, name), d, 0).astype(np.int8)
        i = select(dd, m, h)
        c = classify_idx(dd, m, h, i, "ma0")
        full = full_summary(c, m.day[i], boot=2000, seed=seed)
        i1 = select(dd, m, h, "l1")
        out[name] = {
            "ma0": X._compact(full),
            "ma0_p_cons_0.80": full.get("by_payout", {})
            .get("0.80", {})
            .get("p_one_sided_conservative"),
            "l1": quick(classify_idx(dd, m, h, i1, "l1")),
        }
    return out


def main() -> None:
    started = code_version(ROOT)
    if not SELFTEST and (started.endswith("+dirty") or started == "unknown"):
        raise SystemExit(
            f"árbol no limpio ({started}): el cribado se ejecuta sobre el commit prerregistrado"
        )
    raw_spec = CANDS.read_bytes()
    spec = json.loads(raw_spec)
    ws = Workspace.open(ROOT)
    fs = load_frames(ws, spec)
    cols = F.feature_columns(fs["BTCUSDT"])
    ms = {a: X.market(f) for a, f in fs.items()}
    rules = {r.key: r for r in all_rules()}
    names = [*cols, "asset_eth"]
    mats = {}
    for k, a in enumerate(X.ASSETS):
        x = fs[a].select(cols).to_numpy().astype(np.float32)
        mats[a] = np.column_stack([x, np.full(x.shape[0], float(k), dtype=np.float32)])
    loaded: dict[str, Any] = {}
    results: list[dict[str, Any]] = []
    for n, c in enumerate(spec["candidates"]):
        a, h = c["asset"], int(c["horizon"])
        f, m = fs[a], ms[a]
        if c["kind"] == "rule":
            d = rules[c["key"]].direction(f)
            label = c["key"]
        else:
            art_key = f"{c['model']}_{h}" if c["kind"] == "model" else f"META_{c['base']}_{h}"
            art = spec["model_artifacts"][art_key]
            if art_key not in loaded:
                nm = Path(art["file"]).stem
                loaded[art_key] = load_verified(ROOT, nm, art["sha256"])
                if loaded[art_key]["features"] != names:
                    raise RuntimeError(f"{art_key}: variables distintas de las congeladas")
            obj = loaded[art_key]
            ok = f.get_column("feat_ok").to_numpy()
            p = np.full(f.height, np.nan)
            p[ok] = np.mean([mm.predict(mats[a][ok]) for mm in obj["models"].values()], axis=0)
            tau = float(c["tau"])
            if c["kind"] == "model":
                d = np.where(p >= tau, 1, np.where(p <= 1 - tau, -1, 0)).astype(np.int8)
                label = f"{c['model']}(tau={tau:g})"
            else:
                base = rules[c["base"]].direction(f)
                d = np.where(np.isfinite(p) & (p >= tau), base, 0).astype(np.int8)
                label = f"META[{c['base']}](tau={tau:g})"
        ev = evaluate(d, m, h, seed=X.SEED + n)
        results.append(
            {
                "id": f"C{n + 1:02d}",
                "kind": c["kind"],
                "label": label,
                "asset": a,
                "horizon": h,
                **ev,
            }
        )
        X.log("cribado", f"C{n + 1:02d}", label, a, h)
    pv = {r["id"]: float(r["VALIDATION"]["ma0_p_cons_0.80"] or 1.0) for r in results}
    adj = holm(pv)
    for r in results:
        add = r["ADDITIONAL"]["ma0"]
        add_n = int(add.get("evaluable") or 0)
        s1 = pv[r["id"]] < ALPHA_S1
        s2 = True if add_n < MIN_ADD else bool((add.get("ev") or {}).get("0.80", -1) > 0)
        s3 = bool(r["VALIDATION"]["l1"].get("ev", {}).get("0.80", -1) > 0)
        r["criteria"] = {
            "S1_p_cons_lt_0.05": s1,
            "S2_ev_additional_gt_0": s2,
            "S2_applied": add_n >= MIN_ADD,
            "S3_l1_ev_gt_0": s3,
        }
        r["p_holm_K"] = adj[r["id"]]
        r["advance"] = bool(s1 and s2 and s3)
        r["strong"] = bool(r["advance"] and adj[r["id"]] < 0.05)
    payload = {
        "experiment": "EXP-0006",
        "step": "screening",
        "code_version": started,
        "candidates_sha256": hashlib.sha256(raw_spec).hexdigest(),
        "run_at": datetime.now(UTC).isoformat(),
        "periods": {
            k: [
                datetime.fromtimestamp(v[0], UTC).isoformat(),
                datetime.fromtimestamp(v[1], UTC).isoformat(),
            ]
            for k, v in PERIODS.items()
        },
        "K": len(results),
        "advanced": [r["id"] for r in results if r["advance"]],
        "results": results,
    }
    OUT_JSON.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, default=float), encoding="utf-8"
    )
    write_md(payload)
    X.log("avanzan", payload["advanced"])


def write_md(p: dict[str, Any]) -> None:
    def fmt(x: Any, nd: int = 4) -> str:
        return "—" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{nd}f}"

    lines = [
        "# EXP-0006 — Cribado de candidatas (generado automáticamente)\n",
        f"Ejecución {p['run_at']} · código `{p['code_version']}` · candidatas SHA-256 `{p['candidates_sha256']}` · K = {p['K']}.\n",
        "| Id | Candidata | Activo | h | VAL n | VAL acierto | VAL EV(0,80) [IC 95 %] | p cons. | p Holm(K) | L1 EV | ADD n | ADD EV | Avanza |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in p["results"]:
        v, ad = r["VALIDATION"]["ma0"], r["ADDITIONAL"]["ma0"]
        ci = v.get("ev_ci95_0.80") or [None, None]
        lines.append(
            f"| {r['id']} | {r['label']} | {r['asset']} | {r['horizon']} | {v.get('evaluable')} | {fmt(v.get('win_rate_nontie'))} | "
            f"{fmt((v.get('ev') or {}).get('0.80'))} [{fmt(ci[0])}, {fmt(ci[1])}] | {fmt(r['VALIDATION']['ma0_p_cons_0.80'])} | {fmt(r['p_holm_K'])} | "
            f"{fmt(r['VALIDATION']['l1'].get('ev', {}).get('0.80'))} | {ad.get('evaluable')} | {fmt((ad.get('ev') or {}).get('0.80'))} | "
            f"{'**SÍ**' if r['advance'] else 'no'}{' (fuerte)' if r['strong'] else ''} |"
        )
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

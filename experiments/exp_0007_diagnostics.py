"""EXP-0007 — Diagnósticos NO confirmatorios de las candidatas confirmadas (no cambian veredictos).

Sobre las mismas operaciones de la reserva 2025:
1. Deriva: dirección CALL/PUT y acierto esperado sin habilidad = p_call·P(sube) + (1−p_call)·P(baja),
   con las tasas base de esas mismas operaciones.
2. Aleatorio: 2.000 réplicas con direcciones aleatorias de igual proporción CALL (percentiles).
3. Placebo de 24 h: mismas direcciones aplicadas al resultado del mismo minuto del día siguiente.
4. Estrés de latencia: entrada en la apertura de la vela t+2 (≈ 60 s de retraso) y liquidación en el
   cierre de la vela que termina en signal_ts + 60 + h.
5. Por dirección y por régimen de volatilidad (vol_pct30d) del instante de decisión.

Uso: uv run python experiments/exp_0007_diagnostics.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exp_0005_discovery as X  # noqa: N812
import exp_0007_confirmation as C  # noqa: N812

from oracle.lab import features as F  # noqa: N812
from oracle.lab.evaluate import Market, classify_idx, quick, select
from oracle.workspace import Workspace

ROOT = X.ROOT
OUT = ROOT / "experiments" / "results" / "EXP-0007_diagnostics.json"


def delayed_outcomes(f: pl.DataFrame, h: int) -> np.ndarray:
    """Entrada = apertura de t+2; liquidación = cierre de la vela que termina en signal_ts+60+h."""
    minute = (f.get_column("ts_open").dt.epoch("s") // 60).to_numpy().astype(np.int64)
    o = f.get_column("open").to_numpy().astype(float)
    c = f.get_column("close").to_numpy().astype(float)
    k = h // 60
    ie, ix = np.searchsorted(minute, minute + 2), np.searchsorted(minute, minute + 1 + k)
    je, jx = np.clip(ie, 0, minute.size - 1), np.clip(ix, 0, minute.size - 1)
    ok = (
        (ie < minute.size)
        & (ix < minute.size)
        & (minute[je] == minute + 2)
        & (minute[jx] == minute + 1 + k)
    )
    e, x = np.round(o[je], 2), np.round(c[jx], 2)
    out = np.full(minute.size, "NOT_EVALUABLE", dtype=object)
    out[ok & (x > e)] = "CALL_WIN"
    out[ok & (x < e)] = "PUT_WIN"
    out[ok & (x == e)] = "TIE"
    return out.astype(str)


def main() -> None:
    spec = json.loads(C.CANDS.read_text())
    conf = json.loads(C.OUT_JSON.read_text())
    inputs = json.loads(C.INPUTS.read_text())
    ws = Workspace.open(ROOT)
    fs = C.frames(ws, inputs, spec)
    cols = F.feature_columns(fs["BTCUSDT"])
    names = [*cols, "asset_eth"]
    ms = {a: X.market(f) for a, f in fs.items()}
    rng = np.random.default_rng(X.SEED)
    out: dict[str, Any] = {}
    for r in conf["results"]:
        if r["verdict"] != "CONFIRMADA":
            continue
        n = int(r["id"][1:])
        c = spec["candidates"][n - 1]
        a, h = c["asset"], int(c["horizon"])
        f, m = fs[a], ms[a]
        xm = f.select(cols).to_numpy().astype(np.float32)
        xm = np.column_stack([xm, np.full(xm.shape[0], float(X.ASSETS.index(a)), dtype=np.float32)])
        d, _ = C.direction(c, f, xm, spec, names)
        in_res = (m.signal_ts >= C.RESERVE[0]) & (m.signal_ts < C.RESERVE[1])
        d = np.where(in_res, d, 0).astype(np.int8)
        i = select(d, m, h)
        o = m.outcomes[("ma0", h)][i]
        ok = np.isin(o, ["CALL_WIN", "PUT_WIN"])
        cls_ = classify_idx(d, m, h, i, "ma0")
        p_call = float((d[i][ok] > 0).mean())
        p_up = float((o[ok] == "CALL_WIN").mean())
        drift_expected = p_call * p_up + (1 - p_call) * (1 - p_up)
        # Aleatorio con la misma proporción CALL sobre las mismas operaciones evaluables.
        rand_call = rng.random((2000, int(ok.sum()))) < p_call
        up = o[ok] == "CALL_WIN"
        wr_rand = (np.where(rand_call, up, ~up)).mean(axis=1)
        # Placebo de 24 h: el resultado del mismo minuto del día siguiente.
        tgt = m.signal_ts[i] + 86_400
        j = np.searchsorted(m.signal_ts, tgt)
        jj = np.clip(j, 0, m.signal_ts.size - 1)
        okp = (j < m.signal_ts.size) & (m.signal_ts[jj] == tgt)
        o24 = np.where(okp, m.outcomes[("ma0", h)][jj], "NOT_EVALUABLE")
        d_str = np.where(d[i] > 0, "CALL", "PUT")
        win24 = ((d_str == "CALL") & (o24 == "CALL_WIN")) | ((d_str == "PUT") & (o24 == "PUT_WIN"))
        loss24 = ((d_str == "CALL") & (o24 == "PUT_WIN")) | ((d_str == "PUT") & (o24 == "CALL_WIN"))
        # Estrés de latencia (≈ 60 s).
        od = delayed_outcomes(f, h)
        md = Market(m.signal_ts, m.next_bar_ok, {("ma0", h): od}, m.day)
        idd = select(d, md, h)
        qd = quick(classify_idx(d, md, h, idd, "ma0"))
        # Por dirección y por régimen.
        vp = f.get_column("vol_pct30d").to_numpy()[i]
        by_dir = {k: quick(cls_[(d[i] > 0) == (k == "CALL")]) for k in ("CALL", "PUT")}
        reg = np.where(
            np.isnan(vp),
            "UNKNOWN",
            np.where(
                vp <= 20, "LOW", np.where(vp <= 80, "NORMAL", np.where(vp <= 95, "HIGH", "EXTREME"))
            ),
        )
        by_reg = {k: quick(cls_[reg == k]) for k in np.unique(reg)}
        out[r["id"]] = {
            "label": r["label"],
            "asset": a,
            "horizon": h,
            "observed_wr": quick(cls_).get("wr"),
            "p_call": p_call,
            "p_up_on_traded_minutes": p_up,
            "drift_expected_wr": drift_expected,
            "random_same_call_share_wr_p50": float(np.quantile(wr_rand, 0.5)),
            "random_same_call_share_wr_p99_9": float(np.quantile(wr_rand, 0.999)),
            "placebo_24h_wr": float(win24.sum() / max(win24.sum() + loss24.sum(), 1)),
            "latency_60s_stress": qd,
            "by_direction": by_dir,
            "by_regime": by_reg,
        }
        X.log(
            "diagnóstico",
            r["id"],
            json.dumps(
                {
                    k: v
                    for k, v in out[r["id"]].items()
                    if k in ("observed_wr", "drift_expected_wr", "placebo_24h_wr")
                },
                default=float,
            ),
        )
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float), encoding="utf-8")


if __name__ == "__main__":
    main()

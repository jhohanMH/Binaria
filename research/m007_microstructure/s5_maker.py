"""M007 · Agente 2 — Paso 5: ejecución maker — probabilidad de ejecución y deriva posterior
(selección adversa) con operaciones REALES (aggTrades) y el libro L1 real (bookTicker).

Mitad de EVALUACIÓN (2023-10-16 … 10-29). Cada 10 s (instante t = final del segundo) se coloca una
orden límite pasiva de tamaño despreciable:
- COMPRA al mejor bid b_t (cola delante = qb_t) o VENTA al mejor ask a_t (cola = qa_t).
- Ejecución dentro de T ∈ {10, 60} s según tres modelos (cotas):
    touch  (optimista): primera operación agresora contraria a precio ≤ b_t (≥ a_t);
    queue  (central):   volumen agresor contrario acumulado a precio ≤ b_t supera la cola qb_t,
                        o una operación atraviesa el precio (< b_t). Ignora cancelaciones delante
                        (conservador en ese aspecto);
    through (conservador): primera operación agresora contraria estrictamente a peor precio.
- Tras la ejecución en t_f: deriva del mid a t_f + H (H = 10, 60, 300 s) y resultado bruto desde el
  precio límite. Netos: maker+taker = bruto − 2 − 5 − medio diferencial de salida; maker+maker
  (optimista: salida pasiva segura al toque) = bruto + medio diferencial − 4.
Escenarios: (a) sin señal, ambos lados (selección adversa incondicional); (b) con señal: OLS de
h = 60 y 300 s, colas del decil y del 1 % con umbrales del AJUSTE (compra si predice subida).

Salida: data/derived/m007_microstructure/maker_{SYM}.json
Ejecutar: cd /home/user/ORACLE && uv run --no-sync python research/m007_microstructure/s5_maker.py
"""

from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DERIVED  # noqa: E402

SYMBOLS = ["ETHUSDT", "SOLUSDT"]
E0, E1 = date(2023, 10, 16), date(2023, 10, 29)
STEP = 10
TFILL = (10, 60)
HOLD = (10, 60, 300)
MAKER, TAKER = 2.0, 5.0


def load_trades() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    parts = []
    d = E0
    while d <= E1:
        parts.append(pl.read_parquet(DERIVED / "hf" / f"trades_{SYM}_{d.isoformat()}.parquet"))
        d += timedelta(days=1)
    t = pl.concat(parts).sort("t_ms", maintain_order=True)
    return (t["t_ms"].to_numpy(), t["price"].to_numpy(), t["qty"].to_numpy(),
            t["ibm"].to_numpy())


def simulate(side: int, t_ms: int, px: float, q_ahead: float, tt: np.ndarray, tp: np.ndarray,
             tq: np.ndarray, tibm: np.ndarray, i0: int, i1: int) -> dict[str, float]:
    """side = +1 compra pasiva al bid, −1 venta pasiva al ask. Devuelve instantes de ejecución."""
    p, q, ibm, tm = tp[i0:i1], tq[i0:i1], tibm[i0:i1], tt[i0:i1]
    if side == 1:
        opp = ibm  # vendedor agresor
        at_or_better = opp & (p <= px)
        through = opp & (p < px)
    else:
        opp = ~ibm  # comprador agresor
        at_or_better = opp & (p >= px)
        through = opp & (p > px)
    out = {"touch": np.nan, "queue": np.nan, "through": np.nan}
    if at_or_better.any():
        out["touch"] = float(tm[np.argmax(at_or_better)])
        cq = np.cumsum(np.where(at_or_better, q, 0.0))
        k = np.argmax(cq > q_ahead) if (cq > q_ahead).any() else -1
        cand = []
        if k >= 0:
            cand.append(tm[k])
        if through.any():
            cand.append(tm[np.argmax(through)])
            out["through"] = float(tm[np.argmax(through)])
        if cand:
            out["queue"] = float(min(cand))
    return out


def summarize(rows: list[dict[str, float]], mid_at, half_spread_at) -> dict[str, object]:  # noqa: ANN001
    res: dict[str, object] = {"n_orders": len(rows)}
    if not rows:
        return res
    for model in ("touch", "queue", "through"):
        for tf in TFILL:
            key = f"{model}_T{tf}"
            filled = [r for r in rows if np.isfinite(r[model]) and r[model] < r["t_ms"] + tf * 1000]
            d: dict[str, object] = {"fill_rate": len(filled) / len(rows)}
            for H in HOLD:
                g, drift, nmt, nmm = [], [], [], []
                for r in filled:
                    sf = int(r[model] // 1000)
                    m_exit = mid_at(sf + H)
                    m_fill = mid_at(sf)
                    if not (np.isfinite(m_exit) and np.isfinite(m_fill)):
                        continue
                    s = r["side"]
                    gross = s * (m_exit - r["px"]) / r["px"] * 1e4
                    hs = half_spread_at(sf + H)
                    g.append(gross)
                    drift.append(s * (m_exit - m_fill) / m_fill * 1e4)
                    nmt.append(gross - MAKER - TAKER - hs)
                    nmm.append(gross + hs - 2 * MAKER)
                if g:
                    d[f"H{H}"] = {
                        "n": len(g),
                        "gross_bps": float(np.mean(g)),
                        "mid_drift_after_fill_bps": float(np.mean(drift)),
                        "net_maker_taker_bps": float(np.mean(nmt)),
                        "net_maker_maker_optimistic_bps": float(np.mean(nmm)),
                        "per_order_net_maker_taker_bps": float(np.sum(nmt) / len(rows)),
                    }
            res[key] = d
    return res


def main() -> None:
    global SYM
    syms = sys.argv[1:] or SYMBOLS
    for SYM in syms:  # noqa: B007
        pr = pl.read_parquet(DERIVED / f"preds_{SYM}.parquet")
        ev = json.loads((DERIVED / f"hf_eval_{SYM}.json").read_text())
        sec = pr["sec"].to_numpy()
        bid, ask = pr["bid"].to_numpy(), pr["ask"].to_numpy()
        bq, aq = pr["bq"].to_numpy(), pr["aq"].to_numpy()
        valid = pr["valid"].to_numpy()
        mid = (bid + ask) / 2
        s0 = int(sec[0])

        def mid_at(s: int) -> float:
            i = s - s0
            if 0 <= i < mid.size and valid[i]:
                return float(mid[i])
            return float("nan")

        def half_spread_at(s: int) -> float:
            i = min(max(s - s0, 0), mid.size - 1)
            return float((ask[i] - bid[i]) / 2 / mid[i] * 1e4)

        tt, tp, tq, tibm = load_trades()
        dec = np.where((sec % STEP == STEP - 1) & valid)[0]
        dec = dec[sec[dec] < sec[-1] - 400]
        t_dec = (sec[dec] + 1) * 1000
        i0s = np.searchsorted(tt, t_dec, side="left")
        i1s = np.searchsorted(tt, t_dec + max(TFILL) * 1000, side="left")

        def run(idx_side: list[tuple[int, int]]) -> list[dict[str, float]]:
            rows = []
            for j, side in idx_side:
                i = dec[j]
                px = bid[i] if side == 1 else ask[i]
                qa_ = bq[i] if side == 1 else aq[i]
                r = simulate(side, int(t_dec[j]), float(px), float(qa_), tt, tp, tq, tibm,
                             int(i0s[j]), int(i1s[j]))
                r.update({"side": side, "px": float(px), "t_ms": float(t_dec[j]),
                          "sec": float(sec[i])})
                rows.append(r)
            return rows

        out: dict[str, object] = {"symbol": SYM, "eval": [E0.isoformat(), E1.isoformat()],
                                  "decision_every_s": STEP, "n_decisions": int(dec.size)}
        # (a) incondicional: ambos lados en cada decisión
        allrows = run([(j, s) for j in range(dec.size) for s in (1, -1)])
        out["unconditional_both_sides"] = summarize(allrows, mid_at, half_spread_at)
        # (b) con señal
        cond: dict[str, object] = {}
        for h in (60, 300):
            p = pr[f"ols_{h}"].to_numpy()[dec]
            for tail in ("d10", "p1"):
                lo, hi = ev["fit_prediction_quantiles"][f"OLS_{h}"][tail]
                sel = [(j, 1) for j in range(dec.size) if np.isfinite(p[j]) and p[j] >= hi]
                sel += [(j, -1) for j in range(dec.size) if np.isfinite(p[j]) and p[j] <= lo]
                rows = run(sel)
                summ = summarize(rows, mid_at, half_spread_at)
                # movimiento sin fricción que predijo la señal (desde el mid en t), todos/ejecutados/no
                fr = []
                for r in rows:
                    i = int(r["sec"]) - s0
                    m0, m1 = mid[i], mid_at(int(r["sec"]) + h)
                    if np.isfinite(m1):
                        f_q = np.isfinite(r["queue"]) and r["queue"] < r["t_ms"] + 60000
                        fr.append((r["side"] * (m1 - m0) / m0 * 1e4, f_q))
                if fr:
                    a = np.array(fr)
                    summ["signal_move_from_t_all_bps"] = float(a[:, 0].mean())
                    summ["signal_move_from_t_if_filled_queue60_bps"] = (
                        float(a[a[:, 1] == 1, 0].mean()) if (a[:, 1] == 1).any() else None)
                    summ["signal_move_from_t_if_not_filled_bps"] = (
                        float(a[a[:, 1] == 0, 0].mean()) if (a[:, 1] == 0).any() else None)
                cond[f"OLS_h{h}_{tail}"] = summ
                print(SYM, h, tail, len(rows), flush=True)
        out["signal_conditioned"] = cond
        (DERIVED / f"maker_{SYM}.json").write_text(json.dumps(out, indent=1) + "\n", "utf-8")
        print(SYM, "ok", flush=True)


SYM = ""
if __name__ == "__main__":
    main()

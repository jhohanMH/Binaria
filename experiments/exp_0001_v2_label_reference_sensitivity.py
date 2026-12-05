"""EXP-0001-v2 — Ampliación de EXP-0001: descomposición, matrices de confusión y sensibilidad a
referencias de precio. EXP-0001 (v1) y su resultado se conservan intactos.

TIPO: metodología / calidad de etiquetas. NO evalúa ninguna hipótesis predictiva.
DATOS: semana 2024-01-01..07 (ventana METHODOLOGY_SANDBOX_2024W01), BTCUSDT y ETHUSDT spot;
referencias de futuros USD-M (índice, marca, bid/ask) como sensibilidad entre instrumentos.

DISEÑO (fijado y confirmado en git ANTES de ejecutar):
* Decisiones cada 60 s en el inicio de cada minuto; horizontes 60/300/900 s; latencias 1 s
  (como v1) y 0 s; precisión contractual 2 decimales; antigüedad máxima 5/10/20 s.
* Referencia BASE: último precio negociado <= instante, operaciones spot de Binance, latencia 1 s.
  Es la referencia de Binance spot con las reglas de ORACLE: NO reproduce ni demuestra la
  liquidación de Quotex ni de ninguna otra plataforma.
* Referencias de sensibilidad (no son equivalencias contractuales):
  FIRST (primera operación >= instante), MEDIAN_1s/5s (mediana de operaciones en (T-w, T]),
  VWAP_1s/5s/10s, BAR_OPEN (apertura de la vela de 1 min que contiene T: el método de v1),
  INDEX (índice de precio de Binance, vela 1 min), MARK (precio de marca del perpetuo, vela 1 min),
  PERP_MID (punto medio bid/ask del perpetuo; solo BTCUSDT 2024-01-02; otro instrumento).
* Descomposición de la discrepancia de v1 (BAR_OPEN@1s frente a LAST@1s):
  latencia = LAST@0s vs LAST@1s; regla = FIRST@0s vs LAST@0s; representación = BAR_OPEN@0s vs FIRST@0s.
* Métricas por comparación: matriz de confusión 4x4; tasas de discrepancia, cambio CALL<->PUT e
  implicación de empates; IC de Wilson (iid) y bootstrap por bloques móviles (60 decisiones,
  2000 réplicas, semilla 20261205); discrepancia por distancia |movimiento base| en pb; por hora
  UTC y por día; autocorrelación de orden 1 del indicador de discrepancia; diferencia de tasa de
  acierto y de expectativa (pago 0,80, empate reembolsado) para estrategias NO informativas
  (siempre CALL, siempre PUT, 1000 direcciones aleatorias), con IC por bloques; cota teórica
  |Δ acierto| <= tasa de discrepancia.
* Réplica de control: BTCUSDT 2024-01-02, BAR_OPEN@1s vs LAST@1s debe reproducir EXP-0001 (v1).

Uso: uv run python experiments/exp_0001_v2_label_reference_sensitivity.py
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from oracle.decision.expected_value import win_rate_interval
from oracle.domain import UseCase
from oracle.labels.contract import outcomes_from_prices
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
DATASETS = json.loads((ROOT / "audits/evidence/AUD-0002_datasets.json").read_text(encoding="utf-8"))
OUT = ROOT / "experiments" / "results" / "EXP-0001-v2.json"
HORIZONS = (60, 300, 900)
STALE_S = {60: 5, 300: 10, 900: 20}
DECIMALS = 2
SEED = 20261205
BOOT, BLOCK, N_RANDOM = 2000, 60, 1000
PAYOUT = 0.80
US = 1_000_000
OUTCOMES = ("CALL_WIN", "PUT_WIN", "TIE", "NOT_EVALUABLE")
DIST_BINS = (0.0, 0.5, 1.0, 2.0, 5.0, 10.0, math.inf)


# ------------------------------------------------------------------ referencias de precio
class Trades:
    def __init__(self, df: pl.DataFrame) -> None:
        d = df.sort(["ts", "trade_id"])
        self.t = d["ts"].dt.epoch("us").to_numpy()
        self.p = d["price"].to_numpy()
        q = d["qty"].to_numpy()
        self.cpq = np.concatenate([[0.0], np.cumsum(self.p * q)])
        self.cq = np.concatenate([[0.0], np.cumsum(q)])

    def last(self, T: np.ndarray, stale: int) -> np.ndarray:
        i = np.searchsorted(self.t, T, "right") - 1
        ok = (i >= 0) & (T - self.t[np.clip(i, 0, None)] <= stale)
        return np.where(ok, self.p[np.clip(i, 0, None)], np.nan)

    def first(self, T: np.ndarray, stale: int) -> np.ndarray:
        i = np.searchsorted(self.t, T, "left")
        ok = (i < self.t.size) & (self.t[np.clip(i, None, self.t.size - 1)] - T <= stale)
        return np.where(ok, self.p[np.clip(i, None, self.t.size - 1)], np.nan)

    def _bounds(self, T: np.ndarray, w: int) -> tuple[np.ndarray, np.ndarray]:
        return np.searchsorted(self.t, T - w, "right"), np.searchsorted(self.t, T, "right")

    def vwap(self, T: np.ndarray, w: int) -> np.ndarray:
        lo, hi = self._bounds(T, w)
        q = self.cq[hi] - self.cq[lo]
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(q > 0, (self.cpq[hi] - self.cpq[lo]) / q, np.nan)

    def median(self, T: np.ndarray, w: int) -> np.ndarray:
        lo, hi = self._bounds(T, w)
        return np.array(
            [np.median(self.p[a:b]) if b > a else np.nan for a, b in zip(lo, hi, strict=True)]
        )


class Asof:
    """Última observación <= T (velas: apertura de la vela que contiene T)."""

    def __init__(self, t: np.ndarray, p: np.ndarray) -> None:
        order = np.argsort(t, kind="stable")
        self.t, self.p = t[order], p[order]

    def __call__(self, T: np.ndarray, stale: int) -> np.ndarray:
        i = np.searchsorted(self.t, T, "right") - 1
        ok = (i >= 0) & (T - self.t[np.clip(i, 0, None)] <= stale)
        return np.where(ok, self.p[np.clip(i, 0, None)], np.nan)


# --------------------------------------------------------------------------- estadística
def block_bootstrap_ci(x: np.ndarray, rng: np.random.Generator) -> list[float]:
    n = x.size
    if n < 2 * BLOCK:
        return [float("nan"), float("nan")]
    k = math.ceil(n / BLOCK)
    starts = rng.integers(0, n - BLOCK + 1, size=(BOOT, k))
    idx = (starts[:, :, None] + np.arange(BLOCK)).reshape(BOOT, -1)[:, :n]
    means = x[idx].mean(axis=1)
    return [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]


def lag1_autocorr(x: np.ndarray) -> float:
    if x.size < 3 or x.std() == 0:
        return float("nan")
    return float(np.corrcoef(x[:-1], x[1:])[0, 1])


def wins(outcome: np.ndarray, direction_call: np.ndarray) -> np.ndarray:
    return np.where(direction_call, outcome == "CALL_WIN", outcome == "PUT_WIN")


def returns(outcome: np.ndarray, direction_call: np.ndarray) -> np.ndarray:
    w = wins(outcome, direction_call)
    return np.where(outcome == "TIE", 0.0, np.where(w, PAYOUT, -1.0))


def compare(
    base: dict[str, np.ndarray],
    ref: dict[str, np.ndarray],
    decisions: np.ndarray,
    rng: np.random.Generator,
) -> dict[str, Any]:
    bo, ro = base["outcome"], ref["outcome"]
    conf = {b: {r: int(((bo == b) & (ro == r)).sum()) for r in OUTCOMES} for b in OUTCOMES}
    ev = (bo != "NOT_EVALUABLE") & (ro != "NOT_EVALUABLE")
    n = int(ev.sum())
    dis = (bo != ro) & ev
    flips = ev & (
        ((bo == "CALL_WIN") & (ro == "PUT_WIN")) | ((bo == "PUT_WIN") & (ro == "CALL_WIN"))
    )
    tie_inv = dis & ((bo == "TIE") | (ro == "TIE"))
    res: dict[str, Any] = {"confusion": conf, "evaluable_both": n}
    if n == 0:
        return res
    d = dis[ev].astype(float)
    wil = win_rate_interval(int(d.sum()), n)
    res.update(
        disagreements=int(d.sum()),
        disagreement_rate=float(d.mean()),
        ci95_wilson_iid=[wil.low, wil.high],
        ci95_block_bootstrap=block_bootstrap_ci(d, rng),
        call_put_flips=int(flips.sum()),
        tie_involved=int(tie_inv.sum()),
        lag1_autocorr_disagreement=lag1_autocorr(d),
    )
    # Por distancia al precio de entrada (movimiento base en pb).
    bps = np.abs(base["settle"] - base["entry"]) / base["entry"] * 1e4
    by_dist = []
    for lo, hi in pairwise(DIST_BINS):
        m = ev & (bps >= lo) & (bps < hi)
        by_dist.append(
            {
                "bps_range": [lo, None if math.isinf(hi) else hi],
                "n": int(m.sum()),
                "disagreements": int((dis & m).sum()),
                "rate": float((dis & m).sum() / m.sum()) if m.sum() else None,
            }
        )
    res["by_entry_distance_bps"] = by_dist
    ts = decisions.astype("datetime64[us]")
    hours = ts.astype("datetime64[h]").astype(np.int64) % 24
    daysv = ts.astype("datetime64[D]").astype(str)
    res["by_hour_utc"] = {
        int(h): [int((ev & (hours == h)).sum()), int((dis & (hours == h)).sum())] for h in range(24)
    }
    res["by_day"] = {
        dd: [int((ev & (daysv == dd)).sum()), int((dis & (daysv == dd)).sum())]
        for dd in sorted(set(daysv.tolist()))
    }
    # Estrategias no informativas.
    strat: dict[str, Any] = {}
    for name, call in (("always_CALL", True), ("always_PUT", False)):
        dc = np.full(n, call)
        dw = wins(ro[ev], dc).astype(float) - wins(bo[ev], dc).astype(float)
        dr = returns(ro[ev], dc) - returns(bo[ev], dc)
        strat[name] = {
            "win_rate_base": float(wins(bo[ev], dc).mean()),
            "win_rate_ref": float(wins(ro[ev], dc).mean()),
            "delta_win_rate": float(dw.mean()),
            "delta_win_ci95_block": block_bootstrap_ci(dw, rng),
            "ev_base": float(returns(bo[ev], dc).mean()),
            "ev_ref": float(returns(ro[ev], dc).mean()),
            "delta_ev": float(dr.mean()),
            "delta_ev_ci95_block": block_bootstrap_ci(dr, rng),
        }
    dirs = rng.random((N_RANDOM, n)) < 0.5
    wb = np.where(dirs, bo[ev] == "CALL_WIN", bo[ev] == "PUT_WIN")
    wr = np.where(dirs, ro[ev] == "CALL_WIN", ro[ev] == "PUT_WIN")
    dwin = wr.mean(axis=1) - wb.mean(axis=1)
    rb = np.where(bo[ev] == "TIE", 0.0, np.where(wb, PAYOUT, -1.0))
    rr = np.where(ro[ev] == "TIE", 0.0, np.where(wr, PAYOUT, -1.0))
    dev = rr.mean(axis=1) - rb.mean(axis=1)
    strat["random_directions"] = {
        "n_strategies": N_RANDOM,
        "delta_win_mean": float(dwin.mean()),
        "delta_win_p2_5": float(np.quantile(dwin, 0.025)),
        "delta_win_p97_5": float(np.quantile(dwin, 0.975)),
        "delta_win_max_abs": float(np.abs(dwin).max()),
        "delta_ev_mean": float(dev.mean()),
        "delta_ev_p2_5": float(np.quantile(dev, 0.025)),
        "delta_ev_p97_5": float(np.quantile(dev, 0.975)),
        "delta_ev_max_abs": float(np.abs(dev).max()),
    }
    res["uninformative_strategies"] = strat
    res["bound_max_abs_delta_win_le_disagreement_rate"] = bool(
        max(
            abs(strat["always_CALL"]["delta_win_rate"]),
            abs(strat["always_PUT"]["delta_win_rate"]),
            strat["random_directions"]["delta_win_max_abs"],
        )
        <= res["disagreement_rate"] + 1e-12
    )
    return res


# ------------------------------------------------------------------------------- ejecución
def main() -> None:
    ws = Workspace.open(ROOT)

    def load(name: str) -> pl.DataFrame:
        return ws.datasets.load(
            DATASETS[name]["dataset_id"], purpose="methodology", use=UseCase.METHODOLOGY
        )

    rng = np.random.default_rng(SEED)
    results: dict[str, Any] = {}
    for sym in ("BTCUSDT", "ETHUSDT"):
        trades = Trades(load(f"spot_aggTrades_{sym}_2024W01"))
        bars = load(f"spot_klines_1m_{sym}_2024W01")
        idx = load(f"um_indexPriceKlines_1m_{sym}_2024W01")
        mark = load(f"um_markPriceKlines_1m_{sym}_2024W01")
        asof = {
            n: Asof(f["ts_open"].dt.epoch("us").to_numpy(), f["open"].to_numpy())
            for n, f in (("BAR_OPEN", bars), ("INDEX", idx), ("MARK", mark))
        }
        refs: dict[str, Callable[[np.ndarray, int], np.ndarray]] = {
            "LAST": trades.last,
            "FIRST": trades.first,
            "MEDIAN_1s": lambda T, s: trades.median(T, 1 * US),
            "MEDIAN_5s": lambda T, s: trades.median(T, 5 * US),
            "VWAP_1s": lambda T, s: trades.vwap(T, 1 * US),
            "VWAP_5s": lambda T, s: trades.vwap(T, 5 * US),
            "VWAP_10s": lambda T, s: trades.vwap(T, 10 * US),
            **asof,
        }
        if sym == "BTCUSDT":
            q = load("um_bookTicker_BTCUSDT_PERP_2024-01-02")
            refs["PERP_MID"] = Asof(
                q["ts"].dt.epoch("us").to_numpy(), ((q["bid"] + q["ask"]) / 2).to_numpy()
            )
        start = int(datetime(2024, 1, 1, 0, 1, tzinfo=UTC).timestamp()) * US
        end_data = int(datetime(2024, 1, 8, tzinfo=UTC).timestamp()) * US
        results[sym] = {}
        for h in HORIZONS:
            dec = np.arange(start, end_data - (h + 60) * US + 1, 60 * US, dtype=np.int64)
            stale = STALE_S[h] * US

            def label(
                ref: str, lat_s: float, dec: np.ndarray = dec, h: int = h, stale: int = stale
            ) -> dict[str, np.ndarray]:
                f = refs[ref]
                e = f(dec + int(lat_s * US), stale)
                s = f(dec + int(lat_s * US) + h * US, stale)
                out, _ = outcomes_from_prices(e, s, DECIMALS)
                return {"outcome": out.astype(str), "entry": e, "settle": s}

            base = label("LAST", 1.0)
            comps: dict[str, Any] = {}
            for ref in refs:
                if ref == "LAST":
                    continue
                ref_lab = label(ref, 1.0)
                if ref == "PERP_MID":  # solo un día disponible
                    day = (dec >= int(datetime(2024, 1, 2, tzinfo=UTC).timestamp()) * US) & (
                        dec < int(datetime(2024, 1, 3, tzinfo=UTC).timestamp()) * US - (h + 60) * US
                    )
                    comps[f"{ref}@1s_vs_LAST@1s"] = compare(
                        {k: v[day] for k, v in base.items()},
                        {k: v[day] for k, v in ref_lab.items()},
                        dec[day],
                        rng,
                    )
                else:
                    comps[f"{ref}@1s_vs_LAST@1s"] = compare(base, ref_lab, dec, rng)
            last0, first0, bar0 = label("LAST", 0.0), label("FIRST", 0.0), label("BAR_OPEN", 0.0)
            comps["DECOMP_latency: LAST@0s_vs_LAST@1s"] = compare(base, last0, dec, rng)
            comps["DECOMP_rule: FIRST@0s_vs_LAST@0s"] = compare(last0, first0, dec, rng)
            comps["DECOMP_representation: BAR_OPEN@0s_vs_FIRST@0s"] = compare(
                first0, bar0, dec, rng
            )
            if sym == "BTCUSDT":  # réplica de control de v1 (2024-01-02, rejilla del día)
                d0 = int(datetime(2024, 1, 2, tzinfo=UTC).timestamp()) * US
                day = (dec >= d0) & (dec <= d0 + (86_400 - h - 60) * US)
                v1 = compare(
                    {k: v[day] for k, v in base.items()},
                    {k: v[day] for k, v in label("BAR_OPEN", 1.0).items()},
                    dec[day],
                    rng,
                )
                comps["CONTROL_replica_EXP-0001_v1_2024-01-02"] = {
                    k: v1[k] for k in ("evaluable_both", "disagreements", "disagreement_rate")
                }
            base_counts = {o: int((base["outcome"] == o).sum()) for o in OUTCOMES}
            results[sym][str(h)] = {
                "decisions": int(dec.size),
                "base_outcome_counts": base_counts,
                "comparisons": comps,
            }
            print(sym, h, "decisiones", dec.size, flush=True)
    payload = {
        "experiment": "EXP-0001-v2",
        "supersedes": None,
        "extends": "EXP-0001 (v1, conservado intacto)",
        "type": "methodology / label reference sensitivity (no predictive hypothesis)",
        "run_at": datetime.now(UTC).isoformat(),
        "code_version": code_version(ROOT),
        "datasets": DATASETS,
        "interpretation_constraints": [
            "La referencia BASE es el último precio negociado de Binance spot con las reglas de ORACLE; "
            "no reproduce ni demuestra la liquidación de Quotex ni de ninguna otra plataforma.",
            "Las referencias alternativas son análisis de sensibilidad, no equivalencias contractuales.",
            "INDEX, MARK y PERP_MID pertenecen a los futuros USD-M (otro instrumento).",
            "Semana 2024-01-01..07 (METHODOLOGY_SANDBOX_2024W01): excluida de la evaluación de hipótesis.",
            "Las estrategias son NO informativas: miden el efecto del error de etiqueta, no una ventaja.",
        ],
        "results": results,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()

"""EXP-0003 — ¿Reproducen las velas spot de 1 s las referencias exactas obtenidas de operaciones?

TIPO: metodología / calidad de datos. NO evalúa hipótesis predictivas.
DATOS: SOLO la semana METHODOLOGY_SANDBOX_2024W01 (2024-01-01..07), BTCUSDT y ETHUSDT spot:
velas de 1 s diarias (Binance Vision) y aggTrades (ya ingeridos y auditados en AUD-0003).

DISEÑO (publicado en GitHub ANTES de descargar las velas de 1 s y de ejecutar):
1. Cruce por segundo: velas reconstruidas desde aggTrades (intervalo 1 s) frente a velas de 1 s
   publicadas: discrepancias de OHLC, número de operaciones y volúmenes (tolerancia relativa
   1e-9); segundos con operaciones y sin vela; velas sin operaciones.
2. Referencias en instantes T de segundo entero (decisiones al inicio de cada minuto, latencias
   L ∈ {0, 1, 2, 5} s, horizontes 60/300/900 s, 2 decimales, antigüedad máxima 5/10/20 s):
   * FIRST: primera operación con ts >= T  frente a  apertura de la primera vela con inicio >= T.
   * LAST:  última operación con ts <= T   frente a  cierre de la última vela con inicio <= T−1 s.
     (Diferencia esperada: solo cuando hay operaciones exactamente en T; se cuenta.)
   Para las velas, el instante de la observación usado para la antigüedad es su último
   microsegundo (FIRST: inicio de la vela; LAST: fin de la vela), lo que es conservador.
3. Métricas por activo × horizonte × latencia × referencia: igualdad de precios, coincidencia del
   estado evaluable, acuerdo de resultados contractuales (CALL_WIN/PUT_WIN/TIE).
4. CRITERIO DE ADOPCIÓN (fijado de antemano): las velas de 1 s se adoptan como base de etiquetas
   para la referencia R solo si (a) el cruce por segundo tiene 0 discrepancias de OHLC y de
   número de operaciones en los 14 activo-día, y (b) en TODAS las celdas activo × horizonte ×
   latencia el acuerdo de resultados y la coincidencia del estado evaluable son >= 99,9 %.
   Latencias no enteras (p. ej. 0,5 s de DEC-024) no son representables con velas de 1 s:
   requieren aggTrades.
Holdout y prueba prospectiva: no se accede.

Uso: uv run python experiments/exp_0003_one_second_klines.py
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from oracle.audit.integrity import bars_from_trades
from oracle.domain import UseCase
from oracle.labels.contract import outcomes_from_prices
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
DATASETS = json.loads((ROOT / "audits/evidence/AUD-0002_datasets.json").read_text(encoding="utf-8"))
KLINES_1S = ROOT / "experiments" / "results" / "EXP-0003_inputs.json"
OUT = ROOT / "experiments" / "results" / "EXP-0003.json"
US = 1_000_000
HORIZONS = (60, 300, 900)
LATENCIES = (0, 1, 2, 5)
STALE_S = {60: 5, 300: 10, 900: 20}
THRESHOLD = 0.999


def crosscheck_seconds(k1: pl.DataFrame, trades: pl.DataFrame) -> dict[str, Any]:
    rec = bars_from_trades(trades, 1)
    j = k1.join(rec, on="ts_open", how="full", suffix="_rec", coalesce=True)
    both = j.filter(pl.col("open").is_not_null() & pl.col("open_rec").is_not_null())
    out: dict[str, Any] = {
        "klines_1s": k1.height,
        "seconds_with_trades": rec.height,
        "compared": both.height,
        "trade_seconds_without_kline": j.filter(pl.col("open").is_null()).height,
        "klines_without_trades": j.filter(pl.col("open_rec").is_null()).height,
        "klines_with_zero_trades": int((k1["n_trades"] == 0).sum()),
    }
    for c in ("open", "high", "low", "close", "n_trades"):
        out[f"{c}_mismatches"] = both.filter(pl.col(c) != pl.col(f"{c}_rec")).height
    for c in ("volume_base", "taker_buy_base"):
        tol = 1e-9 * pl.col(c).abs().clip(1e-12)
        out[f"{c}_mismatches_rel1e-9"] = both.filter(
            (pl.col(c) - pl.col(f"{c}_rec")).abs() > tol
        ).height
    return out


class Refs:
    def __init__(self, trades: pl.DataFrame, k1: pl.DataFrame) -> None:
        d = trades.sort(["ts", "trade_id"])
        self.t = d["ts"].dt.epoch("us").to_numpy()
        self.p = d["price"].to_numpy()
        k = k1.filter(pl.col("n_trades") > 0).sort("ts_open")
        self.kt = k["ts_open"].dt.epoch("us").to_numpy()
        self.ko = k["open"].to_numpy()
        self.kc = k["close"].to_numpy()

    def trade_first(self, T: np.ndarray, stale: int) -> np.ndarray:
        i = np.searchsorted(self.t, T, "left")
        ok = (i < self.t.size) & (self.t[np.clip(i, None, self.t.size - 1)] - T <= stale)
        return np.where(ok, self.p[np.clip(i, None, self.t.size - 1)], np.nan)

    def trade_last(self, T: np.ndarray, stale: int) -> np.ndarray:
        i = np.searchsorted(self.t, T, "right") - 1
        ok = (i >= 0) & (T - self.t[np.clip(i, 0, None)] <= stale)
        return np.where(ok, self.p[np.clip(i, 0, None)], np.nan)

    def kline_first(self, T: np.ndarray, stale: int) -> np.ndarray:
        i = np.searchsorted(self.kt, T, "left")
        ok = (i < self.kt.size) & (self.kt[np.clip(i, None, self.kt.size - 1)] - T <= stale)
        return np.where(ok, self.ko[np.clip(i, None, self.kt.size - 1)], np.nan)

    def kline_last(self, T: np.ndarray, stale: int) -> np.ndarray:
        i = np.searchsorted(self.kt, T - US, "right") - 1  # vela con inicio <= T-1s
        end = self.kt[np.clip(i, 0, None)] + US - 1
        ok = (i >= 0) & (T - end <= stale)
        return np.where(ok, self.kc[np.clip(i, 0, None)], np.nan)

    def trades_exactly_at(self, T: np.ndarray) -> int:
        return int(
            (np.searchsorted(self.t, T, "right") - np.searchsorted(self.t, T, "left") > 0).sum()
        )


def main() -> None:
    ws = Workspace.open(ROOT)
    k_ids = json.loads(KLINES_1S.read_text(encoding="utf-8"))

    def load(dataset_id: str) -> pl.DataFrame:
        return ws.datasets.load(dataset_id, purpose="methodology", use=UseCase.METHODOLOGY)

    results: dict[str, Any] = {}
    adopt = {"FIRST": True, "LAST": True}
    cross_ok = True
    for sym in ("BTCUSDT", "ETHUSDT"):
        trades = load(DATASETS[f"spot_aggTrades_{sym}_2024W01"]["dataset_id"])
        k1 = load(k_ids[sym])
        cross = crosscheck_seconds(k1, trades)
        cross_ok &= (
            cross["open_mismatches"]
            == cross["high_mismatches"]
            == cross["low_mismatches"]
            == cross["close_mismatches"]
            == cross["n_trades_mismatches"]
            == 0
        )
        refs = Refs(trades, k1)
        start = int(datetime(2024, 1, 1, 0, 1, tzinfo=UTC).timestamp()) * US
        end = int(datetime(2024, 1, 8, tzinfo=UTC).timestamp()) * US
        cells: dict[str, Any] = {}
        for h in HORIZONS:
            dec = np.arange(start, end - (h + 60) * US + 1, 60 * US, dtype=np.int64)
            stale = STALE_S[h] * US
            for lat in LATENCIES:
                te, tx = dec + lat * US, dec + (lat + h) * US
                for ref, ft, fk in (
                    ("FIRST", refs.trade_first, refs.kline_first),
                    ("LAST", refs.trade_last, refs.kline_last),
                ):
                    pe_t, ps_t = ft(te, stale), ft(tx, stale)
                    pe_k, ps_k = fk(te, stale), fk(tx, stale)
                    o_t, _ = outcomes_from_prices(pe_t, ps_t, 2)
                    o_k, _ = outcomes_from_prices(pe_k, ps_k, 2)
                    ev_t, ev_k = o_t != "NOT_EVALUABLE", o_k != "NOT_EVALUABLE"
                    both = ev_t & ev_k
                    same_price = np.isclose(pe_t, pe_k, rtol=0, atol=1e-9) | (
                        np.isnan(pe_t) & np.isnan(pe_k)
                    )
                    agree = float((o_t[both] == o_k[both]).mean()) if both.any() else float("nan")
                    status = float((ev_t == ev_k).mean())
                    key = f"h{h}_lat{lat}_{ref}"
                    cells[key] = {
                        "decisions": int(dec.size),
                        "evaluable_trades": int(ev_t.sum()),
                        "evaluable_klines": int(ev_k.sum()),
                        "evaluable_status_agreement": status,
                        "outcome_agreement": agree,
                        "outcome_disagreements": int((o_t[both] != o_k[both]).sum()),
                        "entry_price_equal_rate": float(same_price.mean()),
                        "entry_targets_with_trades_exactly_at_T": refs.trades_exactly_at(te),
                    }
                    if not (agree >= THRESHOLD and status >= THRESHOLD):
                        adopt[ref] = False
        results[sym] = {"crosscheck_per_second": cross, "cells": cells}
        print(sym, cross, flush=True)
    decision = {r: bool(adopt[r] and cross_ok) for r in adopt}
    payload = {
        "experiment": "EXP-0003",
        "type": "methodology (no predictive hypothesis)",
        "run_at": datetime.now(UTC).isoformat(),
        "code_version": code_version(ROOT),
        "inputs": {
            "aggTrades": {
                s: DATASETS[f"spot_aggTrades_{s}_2024W01"]["dataset_id"]
                for s in ("BTCUSDT", "ETHUSDT")
            },
            "klines_1s": k_ids,
        },
        "criterion": "cruce por segundo sin discrepancias de OHLC/n_trades y acuerdo >= 99,9 % en todas las celdas",
        "crosscheck_all_ok": cross_ok,
        "adoption_decision": decision,
        "results": results,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print("decisión de adopción:", decision, flush=True)


if __name__ == "__main__":
    main()

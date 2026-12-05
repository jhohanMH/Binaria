"""EXP-0003b — Velas de 1 s frente a operaciones con referencias ESTRICTAS y antigüedad en segundos.

ORIGEN: diseñado DESPUÉS de ver EXP-0003 (no confirmatorio de EXP-0003, cuyo veredicto
"no adoptar" se mantiene). Se publica en GitHub antes de ejecutar.
TIPO: metodología. NO evalúa hipótesis. DATOS: solo METHODOLOGY_SANDBOX_2024W01.

MOTIVACIÓN (independiente de la comodidad):
"última operación <= T" incluye operaciones fechadas en el mismo milisegundo que T, cuyo orden
respecto de la decisión es ambiguo a resolución de milisegundo (posible anticipación). La
convención estricta evita esa ambigüedad. La antigüedad máxima se expresa en segundos enteros.

DEFINICIONES (para T en segundo entero; s = antigüedad máxima en segundos: 5/10/20):
* LAST_STRICT: última operación con ts < T; evaluable si hay alguna operación en [T−s, T).
  Con velas: cierre de la última vela con operaciones cuyo inicio está en [T−s, T−1].
* FIRST_SECONDS: primera operación con ts >= T; evaluable si hay alguna en [T, T+s).
  Con velas: apertura de la primera vela con operaciones cuyo inicio está en [T, T+s−1].
Decisiones al inicio de cada minuto; latencias {0, 1, 2, 5} s; horizontes 60/300/900 s.

CRITERIO (fijado de antemano): equivalencia EXACTA (100 % de coincidencia de resultado y de estado
evaluable) en todas las celdas activo × horizonte × latencia × referencia. Si se cumple, las
velas de 1 s son una base válida PARA ESTAS DEFINICIONES; su adopción como contrato de referencia
requiere además una decisión de la Fase 2 (propuesta DEC-027), no este experimento.

Uso: uv run python experiments/exp_0003b_strict_references.py
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from oracle.domain import UseCase
from oracle.labels.contract import outcomes_from_prices
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
DATASETS = json.loads((ROOT / "audits/evidence/AUD-0002_datasets.json").read_text(encoding="utf-8"))
K1 = json.loads((ROOT / "experiments/results/EXP-0003_inputs.json").read_text(encoding="utf-8"))
OUT = ROOT / "experiments" / "results" / "EXP-0003b.json"
US = 1_000_000
HORIZONS = (60, 300, 900)
LATENCIES = (0, 1, 2, 5)
STALE_S = {60: 5, 300: 10, 900: 20}


class StrictRefs:
    def __init__(self, trades: pl.DataFrame, k1: pl.DataFrame) -> None:
        d = trades.sort(["ts", "trade_id"])
        self.t = d["ts"].dt.epoch("us").to_numpy()
        self.p = d["price"].to_numpy()
        k = k1.filter(pl.col("n_trades") > 0).sort("ts_open")
        self.kt = k["ts_open"].dt.epoch("us").to_numpy()
        self.ko, self.kc = k["open"].to_numpy(), k["close"].to_numpy()

    def last_strict_trades(self, T: np.ndarray, s: int) -> np.ndarray:
        i = np.searchsorted(self.t, T, "left") - 1  # última con ts < T
        ok = (i >= 0) & (self.t[np.clip(i, 0, None)] >= T - s * US)
        return np.where(ok, self.p[np.clip(i, 0, None)], np.nan)

    def last_strict_klines(self, T: np.ndarray, s: int) -> np.ndarray:
        i = np.searchsorted(self.kt, T - US, "right") - 1  # inicio <= T-1s
        ok = (i >= 0) & (self.kt[np.clip(i, 0, None)] >= T - s * US)
        return np.where(ok, self.kc[np.clip(i, 0, None)], np.nan)

    def first_trades(self, T: np.ndarray, s: int) -> np.ndarray:
        i = np.searchsorted(self.t, T, "left")
        j = np.clip(i, None, self.t.size - 1)
        ok = (i < self.t.size) & (self.t[j] < T + s * US)
        return np.where(ok, self.p[j], np.nan)

    def first_klines(self, T: np.ndarray, s: int) -> np.ndarray:
        i = np.searchsorted(self.kt, T, "left")
        j = np.clip(i, None, self.kt.size - 1)
        ok = (i < self.kt.size) & (self.kt[j] <= T + (s - 1) * US)
        return np.where(ok, self.ko[j], np.nan)


def main() -> None:
    ws = Workspace.open(ROOT)

    def load(i: str) -> pl.DataFrame:
        return ws.datasets.load(i, purpose="methodology", use=UseCase.METHODOLOGY)

    results: dict[str, Any] = {}
    exact = True
    for sym in ("BTCUSDT", "ETHUSDT"):
        r = StrictRefs(load(DATASETS[f"spot_aggTrades_{sym}_2024W01"]["dataset_id"]), load(K1[sym]))
        start = int(datetime(2024, 1, 1, 0, 1, tzinfo=UTC).timestamp()) * US
        end = int(datetime(2024, 1, 8, tzinfo=UTC).timestamp()) * US
        cells = {}
        for h in HORIZONS:
            dec = np.arange(start, end - (h + 60) * US + 1, 60 * US, dtype=np.int64)
            s = STALE_S[h]
            for lat in LATENCIES:
                te, tx = dec + lat * US, dec + (lat + h) * US
                for name, ft, fk in (
                    ("LAST_STRICT", r.last_strict_trades, r.last_strict_klines),
                    ("FIRST_SECONDS", r.first_trades, r.first_klines),
                ):
                    o_t, _ = outcomes_from_prices(ft(te, s), ft(tx, s), 2)
                    o_k, _ = outcomes_from_prices(fk(te, s), fk(tx, s), 2)
                    agree = float((o_t == o_k).mean())  # incluye el estado evaluable
                    exact &= agree == 1.0
                    cells[f"h{h}_lat{lat}_{name}"] = {
                        "decisions": int(dec.size),
                        "agreement_incl_status": agree,
                        "disagreements": int((o_t != o_k).sum()),
                        "not_evaluable_trades": int((o_t == "NOT_EVALUABLE").sum()),
                        "not_evaluable_klines": int((o_k == "NOT_EVALUABLE").sum()),
                    }
        results[sym] = cells
        print(
            sym, "desacuerdos totales:", sum(c["disagreements"] for c in cells.values()), flush=True
        )
    payload = {
        "experiment": "EXP-0003b",
        "motivated_by": "EXP-0003 (post hoc; no confirmatorio)",
        "run_at": datetime.now(UTC).isoformat(),
        "code_version": code_version(ROOT),
        "criterion": "equivalencia exacta (100 %) en todas las celdas",
        "exact_equivalence": bool(exact),
        "results": results,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print("equivalencia exacta:", exact, flush=True)


if __name__ == "__main__":
    main()

"""EXP-0001 — Fidelidad de etiquetas reconstruidas con velas de 1 minuto frente a operaciones.

Tipo: experimento de CALIDAD DE DATOS / METODOLOGÍA. No evalúa ninguna hipótesis predictiva,
no ajusta parámetros y no usa datos del periodo de prueba reservado.

Pregunta: si se etiquetan contratos binarios hipotéticos con velas de 1 minuto (aproximación),
¿con qué frecuencia el resultado difiere del obtenido con las operaciones individuales (exacto)?

Diseño (fijado antes de ejecutar):
* Activo/fuente: BTCUSDT, Binance spot, 2024-01-02 (dataset de operaciones agregadas y velas).
* Decisiones: cada 60 s en el inicio de cada minuto; latencia decisión→entrada 1 s.
* Horizontes: 60, 300, 900 s. Precisión contractual: 2 decimales. Regla LAST_AT_OR_BEFORE.
* Exacto: último precio negociado <= instante objetivo (staleness según config).
* Aproximado: apertura de la vela que contiene el instante objetivo.
* Métrica: proporción de decisiones evaluables en ambos con resultado distinto.

Uso: ``uv run python experiments/exp_0001_label_resolution.py``
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import polars as pl

from oracle.domain import Market, Outcome
from oracle.labels.contract import ContractSpec, decision_grid, label_contracts, price_series
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

TRADES = "real_trades.BTCUSDT.a3c8b28bad6f70d9"
BARS = "real_bars.BTCUSDT.a8b84e2188a27755"
OUT = Path(__file__).parent / "results" / "EXP-0001.json"


def main() -> None:
    ws = Workspace.open(Path(__file__).resolve().parents[1])
    trades_m, bars_m = ws.datasets.manifest(TRADES), ws.datasets.manifest(BARS)
    exact = price_series(ws.datasets.load(TRADES), trades_m.schema)
    bars = ws.datasets.load(BARS).filter(pl.col("ts_open").dt.date() == datetime(2024, 1, 2).date())
    approx = price_series(bars, bars_m.schema)
    exp = ws.cfg.expirations
    results = {}
    for h in exp.horizons_seconds:
        spec = ContractSpec(
            market=Market.REAL,
            horizon_seconds=h,
            entry_latency_seconds=exp.decision_to_entry_latency_seconds,
            max_staleness_seconds=exp.max_staleness_seconds[h],
            price_decimals=2,
        )
        # Decisiones cuyo vencimiento (decisión + 1 s + h) cae dentro del día disponible.
        day_start = datetime(2024, 1, 2, tzinfo=UTC)
        grid = decision_grid(day_start, day_start + timedelta(seconds=86_400 - h - 60), 60)
        le = label_contracts(exact, grid, spec).select(
            "decision_ts",
            pl.col("outcome").alias("exact"),
            pl.col("move_ticks").alias("ticks_exact"),
        )
        la = label_contracts(approx, grid, spec).select(
            "decision_ts", pl.col("outcome").alias("approx")
        )
        j = le.join(la, on="decision_ts", how="inner")
        ne = Outcome.NOT_EVALUABLE.value
        both = j.filter((pl.col("exact") != ne) & (pl.col("approx") != ne))
        disagree = both.filter(pl.col("exact") != pl.col("approx"))
        counts = {
            o: int(both.filter(pl.col("exact") == o).height)
            for o in (Outcome.CALL_WIN.value, Outcome.PUT_WIN.value, Outcome.TIE.value)
        }
        results[str(h)] = {
            "decisions": j.height,
            "evaluable_both": both.height,
            "not_evaluable_exact": int((j["exact"] == ne).sum()),
            "not_evaluable_approx": int((j["approx"] == ne).sum()),
            "disagreements": disagree.height,
            "disagreement_rate": round(disagree.height / both.height, 6) if both.height else None,
            "exact_outcome_counts": counts,
            "median_abs_move_ticks_when_disagree": (
                float(disagree.join(le, on="decision_ts")["ticks_exact"].abs().median() or 0)
                if disagree.height
                else None
            ),
        }
    payload = {
        "experiment": "EXP-0001",
        "type": "data_quality / methodology (no predictive hypothesis)",
        "run_at": datetime.now(UTC).isoformat(),
        "code_version": code_version(ws.cfg.root),
        "datasets": {"exact": TRADES, "approx": BARS},
        "results": results,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

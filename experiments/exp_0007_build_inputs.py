"""EXP-0007 — Insumos de la confirmación: velas de 1 min PUBLICADAS de la reserva 2025.

Prerregistro: docs/PREREGISTRATION_EXP-0006.md §5. Solo se ejecuta DESPUÉS de publicar los
resultados del cribado (EXP-0006). Descarga con autorización nominal auditada de la ventana
protegida CONFIRMATION_RESERVE_2025 [2025-02-19, 2026-01-01). Antes verifica de nuevo los términos
de Binance Vision. Escribe experiments/results/EXP-0007_inputs.json (sin precios).

Uso: uv run python experiments/exp_0007_build_inputs.py
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from datetime import UTC, date, datetime
from pathlib import Path

from oracle.domain import UseCase
from oracle.ingestion.pipeline import ingest_binance_klines_monthly
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "EXP-0007_inputs.json"
SCREENING = ROOT / "experiments" / "results" / "EXP-0006.json"
TERMS_URL = (
    "https://raw.githubusercontent.com/binance/binance-public-data/master/TERMS_AND_CONDITIONS.md"
)
START, END = date(2025, 2, 19), date(2025, 12, 31)
WINDOW = "CONFIRMATION_RESERVE_2025"
REASON = "EXP-0007: confirmación prerregistrada (docs/PREREGISTRATION_EXP-0006.md §5) tras publicar EXP-0006"


def main() -> None:
    if not SCREENING.exists():
        raise SystemExit(
            "EXP-0006 (cribado) debe existir y estar publicado antes de tocar la reserva"
        )
    ws = Workspace.open(ROOT)
    terms = ws.cfg.licenses.check("binance_vision", UseCase.HISTORICAL_RESEARCH)
    req = urllib.request.Request(
        TERMS_URL, headers={"User-Agent": ws.cfg.settings.network.user_agent}
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        sha = hashlib.sha256(resp.read()).hexdigest()
    if sha != terms.sha256:
        raise SystemExit(
            f"los términos de Binance Vision cambiaron ({sha}); revisar licencia antes"
        )
    out: dict[str, object] = {
        "terms_check": {
            "url": TERMS_URL,
            "sha256": sha,
            "matches_registered": True,
            "checked_at": datetime.now(UTC).isoformat(),
        },
        "window": WINDOW,
        "range": [START.isoformat(), END.isoformat()],
        "interval": "1m",
        "assets": {},
    }
    for sym in ("BTCUSDT", "ETHUSDT"):
        ms = ingest_binance_klines_monthly(
            ws,
            symbol=sym,
            interval="1m",
            start=START,
            end=END,
            allow_windows=(WINDOW,),
            reason=REASON,
        )
        out["assets"][sym] = [  # type: ignore[index]
            {
                "dataset_id": m.dataset_id,
                "first": m.time_start,
                "last": m.time_end,
                "rows": m.n_rows,
                "quality": m.quality_status,
            }
            for m in ms
        ]
        print(sym, len(ms), "meses", flush=True)
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

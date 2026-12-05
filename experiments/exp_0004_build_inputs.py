"""EXP-0004 — Insumos: velas spot de 1 s, BTCUSDT y ETHUSDT, 2022-01-01 … 2025-02-18.

1. Verifica de nuevo los términos de Binance Vision (SHA-256 igual al registrado en
   config/licenses.yaml) y que la licencia permita HISTORICAL_RESEARCH. Si no, aborta.
2. Descarga (con verificación SHA-256 del .CHECKSUM publicado), guarda en RAW inmutable y
   normaliza UN dataset por mes (ingest_binance_klines_monthly). La guarda de ingesta impide
   cualquier fecha >= 2026-01-01; el sandbox 2024-01-01..07 se ingiere pero las cargas de
   investigación lo excluyen.
3. Escribe experiments/results/EXP-0004_inputs.json.
No calcula ninguna señal ni resultado de la estrategia.

Uso: uv run python experiments/exp_0004_build_inputs.py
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
OUT = ROOT / "experiments" / "results" / "EXP-0004_inputs.json"
TERMS_URL = (
    "https://raw.githubusercontent.com/binance/binance-public-data/master/TERMS_AND_CONDITIONS.md"
)
START, END = date(2022, 1, 1), date(2025, 2, 18)


def main() -> None:
    ws = Workspace.open(ROOT)
    terms = ws.cfg.licenses.check("binance_vision", UseCase.HISTORICAL_RESEARCH)
    req = urllib.request.Request(
        TERMS_URL, headers={"User-Agent": ws.cfg.settings.network.user_agent}
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        text = resp.read()
    digest = hashlib.sha256(text).hexdigest()
    if digest != terms.sha256:
        raise SystemExit(f"Los términos cambiaron ({digest} != {terms.sha256}): revisión necesaria")
    out: dict[str, object] = {
        "terms_check": {
            "url": TERMS_URL,
            "sha256": digest,
            "matches_registered": True,
            "checked_at": datetime.now(UTC).isoformat(),
        },
        "range": [START.isoformat(), END.isoformat()],
        "assets": {},
    }
    for sym in ("BTCUSDT", "ETHUSDT"):
        ms = ingest_binance_klines_monthly(ws, symbol=sym, interval="1s", start=START, end=END)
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
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

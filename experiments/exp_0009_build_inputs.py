"""EXP-0009 (Misión 006) — Insumos de posicionamiento y prima del perpetuo USD-M, 2022-01 … 2025-12.

- ``metrics`` diario de Binance Vision (cada 5 min): interés abierto (OI), ratios largo/corto de
  cuentas y de grandes operadores, ratio de volumen tomador. Ratios vacías del origen → nulos.
- ``premiumIndexKlines`` de 1 h: prima del perpetuo sobre el índice spot.

Licencia verificada antes de descargar (SHA-256 de los términos registrado). El tramo de 2025 toca
CONFIRMATION_RESERVE_2025, ya abierta (EXP-0007, EXP-0008): se autoriza y audita para SELECCIÓN de
estrategias de futuros, no para confirmación. El holdout 2026 NO se toca.
Escribe experiments/results/EXP-0009_inputs.json (sin precios).

Uso: uv run python experiments/exp_0009_build_inputs.py
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from datetime import UTC, date, datetime
from pathlib import Path

from oracle.domain import UseCase
from oracle.ingestion.pipeline import ingest_binance_um
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "EXP-0009_inputs.json"
TERMS_URL = (
    "https://raw.githubusercontent.com/binance/binance-public-data/master/TERMS_AND_CONDITIONS.md"
)
START, END = date(2022, 1, 1), date(2025, 12, 31)
WINDOW = "CONFIRMATION_RESERVE_2025"
REASON = (
    "EXP-0009 (Misión 006): posicionamiento y prima de futuros USD-M para SELECCIÓN de estrategias "
    "de futuros (reserva ya no ciega tras EXP-0007/0008; no se usa como confirmación)"
)


def main() -> None:
    ws = Workspace.open(ROOT)
    terms = ws.cfg.licenses.check("binance_vision", UseCase.HISTORICAL_RESEARCH)
    req = urllib.request.Request(
        TERMS_URL, headers={"User-Agent": ws.cfg.settings.network.user_agent}
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        sha = hashlib.sha256(resp.read()).hexdigest()
    if sha != terms.sha256:
        raise SystemExit(f"los términos cambiaron ({sha}); revisar la licencia antes")
    out: dict[str, object] = {
        "terms_check": {
            "sha256": sha,
            "matches_registered": True,
            "checked_at": datetime.now(UTC).isoformat(),
        },
        "range": [START.isoformat(), END.isoformat()],
        "datasets": {},
    }
    for kind, interval in (("premiumIndexKlines_monthly", "1h"), ("metrics_daily", "5m")):
        for asset in ("ETHUSDT_PERP", "BTCUSDT_PERP"):
            m = ingest_binance_um(
                ws,
                asset=asset,
                kind=kind,  # type: ignore[arg-type]
                start=START,
                end=END,
                interval=interval,
                allow_windows=(WINDOW,),
                reason=REASON,
            )
            out["datasets"][f"{asset}|{kind}"] = {  # type: ignore[index]
                "dataset_id": m.dataset_id,
                "rows": m.n_rows,
                "first": m.time_start,
                "last": m.time_end,
                "quality": m.quality_status,
            }
            print(asset, kind, m.n_rows, m.quality_status, flush=True)
            OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

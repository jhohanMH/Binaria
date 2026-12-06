"""EXP-0012 (Misión 006) — Congelamiento de la mejor candidata (prerregistro EXP-0012 §2-3).

Candidata: H-023 EFFICIENT_TREND en ETHUSDT (criterio declarado en el prerregistro). Variante = la que
la regla de elección de EXP-0009/0010 (máxima t de la media neta) escoge con las operaciones que
terminan antes de 2026-01-01 − 2 días; stop de protección con la regla de EXP-0010. Usa los mismos
datos y el mismo acceso auditado que EXP-0010 (selección). NO toca el holdout 2026.
Escribe experiments/results/EXP-0012_freeze.json y config/strategies/m006_frozen.json.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import exp_0010_selection as sel  # noqa: E402

from oracle.futures.lab import Costs  # noqa: E402
from oracle.storage.datasets import code_version  # noqa: E402
from oracle.workspace import Workspace  # noqa: E402

ASSET, FAMILY = "ETHUSDT_PERP", "H023_EFFICIENT_TREND"
CODE = [
    "src/oracle/futures/lab.py",
    "src/oracle/futures/hypotheses.py",
    "experiments/exp_0011_confirmation.py",
]
RULE = (
    "Cada hora, al cierre de la vela de 1 h de ETHUSDT: si el rendimiento de las últimas {L} h es "
    "positivo (negativo) y su ratio de eficiencia |R_{L}h| / Σ|r_1h| ≥ {er} (tendencia limpia, poco "
    "ruido), se abre LARGO (CORTO). Entrada a mercado en la apertura siguiente; salida a mercado "
    "{h} h después; stop de protección a {k} × ATR relativo de 24 h desde la entrada (precio de "
    "marca). Sin solapes: mientras hay posición no se abre otra."
)


def main() -> None:
    ws = Workspace.open(ROOT)
    p = sel.panels(ws)[ASSET]
    cutoff = int(datetime(2026, 1, 1, tzinfo=UTC).timestamp())
    costs = Costs()
    pick = sel.final_pick(p, FAMILY, cutoff, costs)
    stop_k = sel.protective_stop(p, FAMILY, pick["params"], costs)
    params = pick["params"]
    frozen = {
        "asset": ASSET,
        "family": FAMILY,
        "params": params,
        "stop_k": stop_k,
        "variant": pick["variant"],
        "costs": {},
        "rule_text": RULE.format(L=int(params["L"]), er=params["er"], h=int(params["h"]), k=stop_k),
        "frozen_at": datetime.now(UTC).isoformat(),
        "freeze_code_version": code_version(ROOT),
        "code_sha256": {c: hashlib.sha256((ROOT / c).read_bytes()).hexdigest() for c in CODE},
        "status": "MEJOR CANDIDATA (no superó la selección EXP-0010); confirmación única EXP-0012",
    }
    out = {"frozen": frozen, "train_t": pick["train_t"]}
    (ROOT / "experiments/results/EXP-0012_freeze.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    dst = ROOT / "config/strategies/m006_frozen.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(frozen, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(frozen, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

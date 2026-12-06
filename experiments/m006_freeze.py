"""Misión 006 — Congelamiento de la estrategia principal seleccionada por EXP-0010.

Lee ``experiments/results/EXP-0010_selection.json`` (``frozen_principal``) y escribe
``config/strategies/m006_frozen.json`` con la familia, los parámetros, el stop de protección, el
texto de la regla y las huellas SHA-256 del código que la define. Ese archivo se publica en GitHub
ANTES de ejecutar la confirmación única en el holdout 2026 (EXP-0011), que verifica que coincide.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SEL = ROOT / "experiments" / "results" / "EXP-0010_selection.json"
OUT = ROOT / "config" / "strategies" / "m006_frozen.json"
CODE = [
    "src/oracle/futures/lab.py",
    "src/oracle/futures/hypotheses.py",
    "experiments/exp_0011_confirmation.py",
]

RULES = {
    "H018_FUNDING_CROWD": (
        "Cada hora, con el último funding liquidado de {sym} (al menos 60 s antes del cierre de la "
        "vela): si su puntuación z frente a las últimas 2.160 h (90 días) es ≥ {z} (los largos pagan "
        "mucho, posicionamiento congestionado) se abre CORTO; si es ≤ −{z} se abre LARGO. Entrada a "
        "mercado en la apertura siguiente, salida a mercado {h} h después y stop de protección a "
        "{k} × ATR relativo de 24 h desde la entrada (precio de marca). Sin solapes."
    ),
}


def sha(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()


def main() -> None:
    sel = json.loads(SEL.read_text())
    fp: dict[str, Any] | None = sel.get("frozen_principal")
    if not fp:
        raise SystemExit("EXP-0010 no seleccionó principal: no hay nada que congelar")
    params = fp["params"]
    sym = fp["asset"].split("_")[0]
    tmpl = RULES.get(fp["family"], "Regla de la familia {fam} con parámetros {p}.")
    rule = tmpl.format(
        sym=sym, z=params.get("z"), h=int(params["h"]), k=fp["stop_k"], fam=fp["family"], p=params
    )
    frozen = {
        "asset": fp["asset"],
        "family": fp["family"],
        "params": params,
        "stop_k": fp["stop_k"],
        "variant": fp["variant"],
        "costs": {},
        "rule_text": rule,
        "frozen_at": datetime.now(UTC).isoformat(),
        "selection_code_version": sel.get("code_version"),
        "code_sha256": {c: sha(c) for c in CODE},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(frozen, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(frozen, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

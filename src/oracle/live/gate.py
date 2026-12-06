"""Puerta de dinero real. El modo ``live`` solo arranca si se cumplen TODAS las condiciones:

1. Existe ``config/live/READINESS_CERTIFICATE.json`` con ``verdict == "READY_FOR_LIVE_PILOT"``
   para la MISMA estrategia configurada (clave exacta) y el commit de la evidencia.
2. La variable de entorno ``ORACLE_LIVE_CONFIRM`` contiene exactamente la frase de confirmación.
3. Las credenciales están en variables de entorno (nunca en archivos del repositorio).

La misión final concluyó NOT READY: no existe certificado y el modo live NO arranca.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

CONFIRM_PHRASE = "AUTORIZO-OPERAR-DINERO-REAL-BAJO-MI-RESPONSABILIDAD"
CERT = Path("config") / "live" / "READINESS_CERTIFICATE.json"


class LiveBlockedError(RuntimeError):
    pass


def assert_live_allowed(root: Path, strategy_key: str) -> None:
    cert = root / CERT
    if not cert.exists():
        raise LiveBlockedError(
            "modo live BLOQUEADO: no existe certificado de preparación "
            "(decisión vigente: NOT READY). "
            "Ver docs/LIVE_DEPLOYMENT_GUIDE.md"
        )
    c = json.loads(cert.read_text(encoding="utf-8"))
    if c.get("verdict") != "READY_FOR_LIVE_PILOT" or c.get("strategy_key") != strategy_key:
        raise LiveBlockedError(f"certificado no válido para {strategy_key}: {c.get('verdict')}")
    if os.environ.get("ORACLE_LIVE_CONFIRM") != CONFIRM_PHRASE:
        raise LiveBlockedError("falta la confirmación explícita ORACLE_LIVE_CONFIRM")
    if not os.environ.get("ORACLE_BINANCE_API_KEY") or not os.environ.get(
        "ORACLE_BINANCE_API_SECRET"
    ):
        raise LiveBlockedError("faltan credenciales en variables de entorno")

#!/usr/bin/env python3
"""Hook PreToolUse de ORACLE: bloquea (código 2) acciones financieras, secretos y registros
inmutables.

Lee el evento JSON de Claude Code por la entrada estándar. Bloquea:
1. Herramientas del conector Binance que no son de lectura: órdenes, cancelaciones,
   apalancamiento, margen, transferencias, retiros, conversiones y préstamos, también si llegan
   por ``tool_execute``.
2. Comandos que activan el modo real del motor o leen secretos.
3. Escrituras directas sobre registros inmutables: RAW, auditoría de accesos y registro de
   hipótesis, que solo cambian por código.
"""

from __future__ import annotations

import json
import re
import sys

TRADE = re.compile(
    r"(neworder|order(?!book)|cancel|leverage|margintype|changemargin|transfer|withdraw|"
    r"convert|borrow|repay|acceptquote|sendquote|placelimit|deposit)",
    re.I,
)
SECRET_PATH = re.compile(r"(^|/)(\.env|.*\.key|.*secret.*|credentials[^/]*)$", re.I)
LIVE_CMD = re.compile(
    r"(--mode\s+live|mode\s*=\s*['\"]?live|BINANCE_API_SECRET|cat\s+\S*\.env)", re.I
)
IMMUTABLE = re.compile(
    r"(data/raw/|logs/holdout_access\.jsonl|knowledge/hypotheses/registry\.jsonl)"
)


def deny(msg: str) -> None:
    print(f"ORACLE guard: {msg}", file=sys.stderr)
    sys.exit(2)


def main() -> None:
    try:
        ev = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    name = str(ev.get("tool_name", ""))
    inp = ev.get("tool_input") or {}
    if name.startswith("mcp__Binance_MCP__"):
        target = name.removeprefix("mcp__Binance_MCP__")
        if target == "tool_execute":
            target = str(inp.get("toolName", ""))
        flat = target.replace("_", "").replace(".", "")
        if TRADE.search(flat) and "orderbook" not in flat.lower():
            deny(f"herramienta de Binance no permitida (solo lectura): {target}")
        acct = r"(account|balance|position|income|commission|wallet|subaccount)"
        if re.search(acct, target, re.I):
            deny(f"consulta de cuenta bloqueada por defecto: {target}")
    if name == "Bash":
        cmd = str(inp.get("command", ""))
        if LIVE_CMD.search(cmd):
            deny("el modo real y la lectura de secretos están bloqueados")
    if name in ("Write", "Edit", "NotebookEdit"):
        path = str(inp.get("file_path", ""))
        if IMMUTABLE.search(path):
            deny(f"registro inmutable: {path} solo cambia por código auditado")
        if SECRET_PATH.search(path):
            deny(f"archivo de secretos: {path}")
    if name == "Read":
        path = str(inp.get("file_path", ""))
        if SECRET_PATH.search(path):
            deny(f"lectura de secretos bloqueada: {path}")


if __name__ == "__main__":
    main()

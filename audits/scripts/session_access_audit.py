"""Inventario de accesos a red y a datos a partir del registro de una sesión de Claude Code.

Uso: python -I audits/scripts/session_access_audit.py <transcript.jsonl> <salida.json>

Extrae, con su marca de tiempo, cada llamada a herramienta que pudo acceder a datos externos
(curl/urllib/fetch-binance/pytest -m network, WebSearch, agentes web-fetch) y señala cualquier
referencia a fechas >= 2026-01-01 en URLs o rangos de fechas de descarga. No modifica nada.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

URL = re.compile(r"https?://[^\s'\"\\)<>]+")
DATE = re.compile(r"\b(20\d{2})-(\d{2})-(\d{2})\b")
NET_HINTS = ("curl ", "urllib", "fetch-binance", "pytest -q -m network", "pytest -m network")


def main(src: str, out: str) -> None:
    events = [
        json.loads(line)
        for line in Path(src).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    rows = []
    for e in events:
        msg = e.get("message") or {}
        if e.get("type") != "assistant" or not isinstance(msg.get("content"), list):
            continue
        for c in msg["content"]:
            if c.get("type") != "tool_use":
                continue
            name, inp = c.get("name"), c.get("input") or {}
            text = json.dumps(inp, ensure_ascii=False)
            kind = None
            if name == "WebSearch":
                kind = "web_search"
            elif name == "Agent" and inp.get("subagent_type") == "web-fetch":
                kind = "web_fetch_agent"
            elif name == "Bash" and any(h in inp.get("command", "") for h in NET_HINTS):
                kind = "shell_network"
            if kind is None:
                continue
            urls = sorted(set(URL.findall(text)))
            cmd = inp.get("command", "")
            # Fechas que aparecen en URLs o en argumentos de descarga (no en texto libre de prompts).
            scoped = " ".join(urls) + " " + " ".join(re.findall(r"--(?:start|end) \S+", cmd))
            dates = sorted({"-".join(m) for m in DATE.findall(scoped)})
            rows.append(
                {
                    "ts": e.get("timestamp"),
                    "tool": name,
                    "kind": kind,
                    "query": inp.get("query"),
                    "urls": urls,
                    "dates_in_scope": dates,
                    "touches_2026_or_later": any(d >= "2026-01-01" for d in dates),
                }
            )
    summary = {
        "transcript": src,
        "network_tool_calls": len(rows),
        "calls_with_dates_2026_or_later": sum(r["touches_2026_or_later"] for r in rows),
        "all_dates_seen_in_scope": sorted({d for r in rows for d in r["dates_in_scope"]}),
        "calls": rows,
    }
    Path(out).write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        json.dumps({k: v for k, v in summary.items() if k != "calls"}, indent=2, ensure_ascii=False)
    )


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

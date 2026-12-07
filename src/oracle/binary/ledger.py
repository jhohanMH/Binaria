"""Libro prospectivo de solo anexión con cadena de hashes (M009).

Cada registro guarda el hash SHA-256 del anterior. Editar, borrar o reordenar uno rompe la cadena,
y el commit en GitHub da una marca de tiempo externa. Un registro se identifica por ``key``
(estrategia|instante de señal|fuente) y nunca se reescribe: una corrección es un registro nuevo
con ``supersedes``.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

GENESIS = "0" * 64


class LedgerError(RuntimeError):
    pass


def _canonical(obj: dict[str, Any]) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def read(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def verify(path: Path) -> str:
    """Comprueba secuencia, encadenamiento y hashes. Devuelve el hash de cabeza."""
    prev = GENESIS
    for i, r in enumerate(read(path)):
        body = {k: v for k, v in r.items() if k != "hash"}
        if r.get("seq") != i or r.get("prev") != prev:
            raise LedgerError(f"cadena rota en el registro {i}")
        if hashlib.sha256(_canonical(body).encode()).hexdigest() != r.get("hash"):
            raise LedgerError(f"hash inválido en el registro {i}")
        prev = r["hash"]
    return prev


def append(path: Path, records: list[dict[str, Any]]) -> int:
    """Añade los registros cuya ``key`` no exista todavía. Devuelve cuántos añadió."""
    prev = verify(path)
    rows = read(path)
    seen = {r["key"] for r in rows}
    n = len(rows)
    added = 0
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        for rec in records:
            if rec["key"] in seen:
                continue
            body = {
                **rec,
                "seq": n,
                "prev": prev,
                "recorded_at": datetime.now(UTC).isoformat(),
            }
            h = hashlib.sha256(_canonical(body).encode()).hexdigest()
            fh.write(_canonical({**body, "hash": h}) + "\n")
            prev, n, added = h, n + 1, added + 1
            seen.add(rec["key"])
    return added

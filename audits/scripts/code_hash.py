"""Huellas SHA-256 de un conjunto de archivos (congelamiento de código para prerregistros).

Uso: uv run python audits/scripts/code_hash.py <archivo> [<archivo> ...]
Imprime una tabla Markdown (archivo, SHA-256) y la huella combinada: SHA-256 de las líneas
"<sha256>  <ruta>\\n" ordenadas por ruta.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path


def main(paths: list[str]) -> None:
    rows = []
    for p in sorted(paths):
        rows.append((p, hashlib.sha256(Path(p).read_bytes()).hexdigest()))
    combined = hashlib.sha256("".join(f"{h}  {p}\n" for p, h in rows).encode()).hexdigest()
    print("| Archivo | SHA-256 |\n|---|---|")
    for p, h in rows:
        print(f"| `{p}` | `{h}` |")
    print(f"\nHuella combinada: `{combined}`")


if __name__ == "__main__":
    main(sys.argv[1:])

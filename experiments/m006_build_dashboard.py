"""Misión 006 — Incrusta la validación publicada en el panel móvil (dashboard/m006/index.html).

Lee experiments/results/M006_validation_summary.json y config/strategies/m006_frozen.json y
reescribe el bloque <script type="application/json" id="validation"> del panel. El panel no calcula
nada histórico: solo muestra lo publicado. La señal en vivo la calcula el propio panel con las velas
del conector del usuario (núcleo probado contra Python en tests/test_dashboard_core.py).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "dashboard" / "m006" / "index.html"
BLOCK = re.compile(r'(<script type="application/json" id="validation">)(.*?)(</script>)', re.S)


def payload() -> dict[str, Any]:
    s = json.loads((ROOT / "experiments/results/M006_validation_summary.json").read_text())
    frozen = json.loads((ROOT / "config/strategies/m006_frozen.json").read_text())
    ho = next(r for r in s["rows"] if r["name"].startswith("Holdout"))
    return {
        "variant": s["variant"],
        "status": s["status"],
        "rows": [{k: v for k, v in r.items() if k != "calibration"} for r in s["rows"]],
        "note": s["note"],
        "rule_text": frozen["rule_text"],
        "capital": s["capital_50usdt"],
        "by_side": s["holdout_diagnostics"]["by_side"],
        "holdout_hit_rate": ho["hit_rate"],
        "holdout_mean_net_bps": ho["mean_net_bps"],
    }


def embed(html: str, data: dict[str, Any]) -> str:
    js = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    out, n = BLOCK.subn(lambda m: m.group(1) + js + m.group(3), html)
    if n != 1:
        raise SystemExit("el panel no tiene exactamente un bloque de validación")
    return out


def main() -> None:
    PAGE.write_text(embed(PAGE.read_text(encoding="utf-8"), payload()), encoding="utf-8")
    print(f"validación incrustada en {PAGE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

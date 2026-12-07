"""M007 — Incrusta en dashboard/m007/index.html la cartera simulada, el capital y la validación
publicados (solo lee resultados; no calcula nada nuevo)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "experiments" / "results"
PAGE = ROOT / "dashboard" / "m007" / "index.html"
BLOCK = re.compile(r'(<script type="application/json" id="data">)(.*?)(</script>)', re.S)


def payload() -> dict[str, Any]:
    snap = json.loads((RES / "M007_paper_snapshot.json").read_text())
    cap = json.loads((RES / "M007_capital.json").read_text())
    dev = json.loads((RES / "M007_dev_screen.json").read_text())["families"]
    sel = json.loads((RES / "M007_selection.json").read_text())["families"]
    r2 = json.loads((RES / "M007_r2.json").read_text())["families"]
    conf = json.loads((RES / "M007_confirmation.json").read_text())["results"]["M7_XS_CARRY"]
    rows = [
        {
            "name": "DEV 2022-2023 · XS_PREMIUM (pasó el cribado)",
            "bps": dev["M7_XS_PREMIUM"]["oof"]["mean_bps_day"],
            "p": dev["M7_XS_PREMIUM"]["oof"]["p_mean_le_0"],
            "verdict": "Pasa DEV",
        },
        {
            "name": "Selección 2024-01…2025-01 · XS_PREMIUM",
            "bps": sel["M7_XS_PREMIUM"]["oof"]["mean_bps_day"],
            "p": sel["M7_XS_PREMIUM"]["oof"]["p_mean_le_0"],
            "verdict": "No pasa (PBO 0,60)",
        },
        {
            "name": "Ronda 2 2022-07…2025-01 · XS_CARRY (mejor candidata)",
            "bps": r2["M7_XS_CARRY"]["oof"]["mean_bps_day"],
            "p": r2["M7_XS_CARRY"]["oof"]["p_mean_le_0"],
            "verdict": "Elegible; Holm 0,34",
        },
        {
            "name": "Confirmación 2025-02-19…2026-12-01 · XS_CARRY",
            "bps": conf["full"]["mean_bps_day"],
            "p": conf["full"]["p_mean_le_0"],
            "verdict": "NO CONFIRMADA",
        },
    ]
    for name, v in conf["sub"].items():
        rows.append(
            {"name": "· " + name, "bps": v["mean_bps_day"], "p": v["p_mean_le_0"], "verdict": "—"}
        )
    cap_rows = [
        {
            "capital": int(c),
            "avg_open": v["avg_open"],
            "share_full": v["share_full_portfolio"],
            "max_risk": v["max_risk_frac"],
        }
        for c, v in cap["by_capital"].items()
    ]
    return {
        "snapshot": snap,
        "capital_rows": cap_rows,
        "capital_min": cap["aggregate_last20"]["min_technical"]["median"],
        "capital_rec": 500,
        "validation": rows,
    }


def main() -> None:
    js = json.dumps(payload(), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    html, n = BLOCK.subn(lambda m: m.group(1) + js + m.group(3), PAGE.read_text(encoding="utf-8"))
    if n != 1:
        raise SystemExit("el panel no tiene exactamente un bloque de datos")
    PAGE.write_text(html, encoding="utf-8")
    print("datos incrustados en", PAGE.relative_to(ROOT))


if __name__ == "__main__":
    main()

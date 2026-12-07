"""M009 — Incrusta en dashboard/m009/index.html el libro prospectivo binario, la comparación de
estrategias e hipótesis y el estado de ETH TREND (solo lee resultados publicados)."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "experiments" / "results"
PAGE = ROOT / "dashboard" / "m009" / "index.html"
BLOCK = re.compile(r'(<script type="application/json" id="data">)(.*?)(</script>)', re.S)


def _load(name: str) -> dict[str, Any]:
    p = RES / name
    return json.loads(p.read_text()) if p.exists() else {}


def payload() -> dict[str, Any]:
    binary = _load("M009_binary_prospective.json")
    audit = _load("M009_eth_trend_audit.json")
    eth: dict[str, Any] = {}
    if audit:
        r = audit["runs"]
        c10 = audit["concentration_resim"].get("10|episodio", {})
        cap = audit["capital"]["50"]
        eth = {
            "state": "PROMETEDORA_NO_CONFIRMADA",
            "headline": f"Reproducción propia 2020-2026: CAGR {r['perp|v8.1']['cagr']:.1%}, "
            f"caída {r['perp|v8.1']['max_dd_intrabar']:.1%} (dentro de muestra)",
            "summary_text": (
                f"Reproducción independiente (perpetuo 2020-02…2026-10, datos propios, funding real): "
                f"v8 CAGR {r['perp|v8']['cagr']:.1%}, Sharpe {r['perp|v8']['sharpe']:.2f}, caída "
                f"{r['perp|v8']['max_dd_intrabar']:.1%}; v8.1/v8.3 {r['perp|v8.1']['cagr']:.1%}. "
                f"Sin los 10 mejores episodios de tendencia: {c10.get('cagr', 0):.1%}. Riesgo hasta el "
                f"stop: mediana {cap['risk_to_stop_median']:.1%} por operación (techo ORACLE 1,5 %). "
                "Todo dentro de muestra: PROMETEDORA_NO_CONFIRMADA. El bot eth81.py NO se ejecuta: "
                "escribe en Binance sin modo de solo lectura. Detalle: docs/research/ETH_TREND_AUDIT.md."
            ).replace(".", ",", 0),
        }
    m8 = _load("M008_confirmation.json")
    compare = [
        {
            "name": "C13 · reversión en la marca horaria (ETH, 15 min)",
            "evidence": "Confirmación histórica 2025: 62,7 % (n 271), EV +0,129 con pago 0,80",
            "state": "Prospectiva en curso",
        },
        {
            "name": "C25 · reversión de 5 min con meta-modelo (ETH, 15 min)",
            "evidence": "Confirmación 2025: 57,8 % (n 2.380), EV +0,041",
            "state": "Prospectiva en curso",
        },
        {
            "name": "C20 · LightGBM (BTC, 15 min)",
            "evidence": "Confirmación 2025: 60,9 %, pero 86 % PUT; posible sesgo de tendencia",
            "state": "Prospectiva; sesgo direccional en estudio",
        },
        {
            "name": "ETH TREND v8.3 (paquete del usuario)",
            "evidence": eth.get("headline", "Auditoría independiente en curso"),
            "state": eth.get("state", "EN_AUDITORÍA"),
        },
        {
            "name": "M8 carry cubierto pasivo",
            "evidence": "Desarrollo +0,81 pb/día; confirmación "
            + f"{(m8.get('full') or {}).get('mean_bps_day', 0):+.3f} pb/día (p {m8.get('p_holm', 1):.2f})",
            "state": "C · observación simulada",
        },
        {
            "name": "H1-H5 (familia de descubrimiento ETH)",
            "evidence": "Registradas sin atribuirles ventaja",
            "state": "Descubrimiento",
        },
    ]
    c25 = _load("M010_c25_prospective.json")
    c25_events = [
        {
            "t": e["signal_ts"][:16].replace("T", " "),
            "base": e["base"],
            "p": e["p"],
            "status": e["status"],
            "operated": e["operated"],
            "outcome": e["outcome_ma0"],
        }
        for e in c25.get("events", [])
    ]
    return {
        "c25": {
            "events": c25_events,
            "counts": c25.get("counts", {}),
            "days": c25.get("data_days"),
        },
        "binary": binary,
        "eth_trend": eth.get("summary_text", "Auditoría independiente en curso (M009, línea B)."),
        "compare": compare,
        "written_at": datetime.now(UTC).isoformat(),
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

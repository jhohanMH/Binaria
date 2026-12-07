"""M008 — Incrusta en dashboard/m008/index.html el libro simulado, el capital, la validación y las
observaciones independientes (solo lee resultados publicados; no calcula nada nuevo)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "experiments" / "results"
PAGE = ROOT / "dashboard" / "m008" / "index.html"
BLOCK = re.compile(r'(<script type="application/json" id="data">)(.*?)(</script>)', re.S)


def _load(name: str) -> dict[str, Any] | None:
    p = RES / name
    return json.loads(p.read_text()) if p.exists() else None


def es(x: float, d: int = 2, sign: bool = False) -> str:
    """Número con coma decimal (y signo menos tipográfico)."""
    s = f"{x:+.{d}f}" if sign else f"{x:.{d}f}"
    return s.replace("-", "−").replace(".", ",")


def verdict(dev: dict[str, Any], conf: dict[str, Any] | None) -> dict[str, str]:
    if conf is None:
        return {
            "code": "…",
            "title": "Carry cubierto: confirmación en curso",
            "text": "El desarrollo eligió la cobertura pasiva; falta la confirmación única en 20 "
            "activos nunca vistos. No deposite dinero.",
        }
    ok = conf["verdict"] == "CONFIRMADA"
    m, p = conf["full"].get("mean_bps_day") or 0.0, conf.get("p_holm")
    if ok and dev.get("principal"):
        return {
            "code": "A",
            "title": "Carry cubierto: ventaja validada para un piloto controlado",
            "text": f"Resultado A. La cobertura pasiva superó el desarrollo (Holm) y la "
            f"confirmación en 20 activos nuevos ({es(m, 2, True)} pb/día, p = {es(p, 3)}). Es una prima "
            "de financiación, no un arbitraje sin riesgo; su rendimiento depende del régimen de "
            "funding. Piloto solo en paper/DEMO; el dinero real sigue deshabilitado.",
        }
    if ok:
        return {
            "code": "B",
            "title": "Carry cubierto: candidata prometedora en paper",
            "text": f"Resultado B. Confirmada ({es(m, 2, True)} pb/día, p = {es(p, 3)}) sin haber pasado Holm "
            "en desarrollo. Queda en paper trading; no deposite dinero.",
        }
    return {
        "code": "C",
        "title": "Carry cubierto: sin ventaja demostrada",
        "text": f"Resultado C. La cobertura pasiva pasó el desarrollo, pero no se confirmó en "
        f"20 activos nuevos ({es(m, 2, True)} pb/día, p = {es(p, 3)}). No deposite dinero; queda en "
        "observación prospectiva simulada.",
    }


def payload() -> dict[str, Any]:
    dev = _load("M008_dev.json") or {}
    conf = _load("M008_confirmation.json")
    cap = _load("M008_capital.json") or {}
    snap = _load("M008_paper_snapshot.json") or {}
    basis = _load("M008_basis_quality.json") or {}
    h18 = _load("M008_H018_decomposition.json") or {}
    m7 = _load("M007_paper_snapshot.json") or {}
    v = verdict(dev, conf)
    rows = []
    for name, f in dev.get("families", {}).items():
        o = f["oof"]
        rows.append(
            {
                "name": f"Desarrollo 2022-07…2025-01 · {name}",
                "bps": o.get("mean_bps_day"),
                "p": o.get("p_mean_le_0"),
                "verdict": ("Pasa (Holm)" if f["passes"] else "No elegible")
                + f" · {f['positive_folds']}/{f['folds']} pliegues",
            }
        )
    if conf:
        rows.append(
            {
                "name": "Confirmación 2025-02-19…2026-12-01 · 20 activos nuevos",
                "bps": conf["full"].get("mean_bps_day"),
                "p": conf.get("p_holm"),
                "verdict": conf["verdict"].replace("_", " "),
            }
        )
        for k, s in conf["sub"].items():
            rows.append({"name": "· " + k, "bps": s.get("mean_bps_day"), "p": s.get("p_mean_le_0")})
        for k, s in conf.get("fee_sensitivity", {}).items():
            rows.append({"name": f"· comisiones ×{k}", "bps": s, "p": None})
    tail = max((b.get("max_abs") or 0) for b in basis.values()) if basis else 0.24
    levels = []
    for c, r in cap.get("sizing_unew", {}).get("levels", {}).items():
        n, leg = r["pairs"], r["notional_per_leg"]
        levels.append(
            {
                "capital": int(c),
                "pairs": n,
                "leg": leg,
                "margin": r["perp_margin_1x"],
                "rt_cost": r["round_trip_cost_usdt"],
                "tail_risk_pct": (leg * tail / int(c) * 100) if n else None,
            }
        )
    ok_risk = [x["capital"] for x in levels if x["pairs"] and x["tail_risk_pct"] <= 1.0]
    subsets = {
        k: {"neg": s["share_negative"], "p10": s["p10_bps_day"], "mean": s["mean_bps_day"]}
        for k, s in cap.get("dev_subsets", {}).items()
        if isinstance(s, dict) and "share_negative" in s
    }
    h = h18.get("assets", {})
    obs_h18 = {
        a: {
            per: {
                "net": r["all"]["net_bps"],
                "price": r["all"]["price_bps"],
                "funding": r["all"]["funding_bps"],
                "pct": r["same_side_random_time"]["percentile_of_real"],
            }
            for per, r in d.items()
        }
        for a, d in h.items()
    }
    return {
        "verdict": v,
        "snapshot": snap,
        "validation": rows,
        "capital_levels": levels,
        "capital_min_risk": min(ok_risk) if ok_risk else None,
        "capital_full": cap.get("sizing_unew", {}).get("min_capital_full_universe"),
        "subsets": subsets,
        "topups": cap.get("dev_margin_topups"),
        "tail_basis": tail,
        "dev_oos_bps": dev.get("families", {}).get("M8_ALWAYS_HEDGED", {}).get("oof", {}),
        "conf_bps": (conf or {}).get("full", {}).get("mean_bps_day"),
        "obs_m7": {
            "strategy": m7.get("strategy"),
            "status": m7.get("status"),
            "decision": m7.get("decision_close_utc"),
            "positions": len(m7.get("positions", [])),
        },
        "obs_h18": obs_h18,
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

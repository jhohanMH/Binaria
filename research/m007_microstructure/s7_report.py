"""M007 · Agente 2 — Paso 7: reúne las cifras clave en experiments/results/M007_microstructure.json
e imprime las tablas (markdown) que usa docs/research/M007_MICROSTRUCTURE.md.

Ejecutar: cd /home/user/ORACLE && uv run --no-sync python research/m007_microstructure/s7_report.py
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DERIVED, MANIFEST, RESULTS_JSON  # noqa: E402

SYMS = ["ETHUSDT", "SOLUSDT"]
HF_H = ["10", "60", "300", "900", "3600"]
HF_LABEL = {"10": "10 s", "60": "1 min", "300": "5 min", "900": "15 min", "3600": "1 h"}


def rd(x: Any, n: int = 2) -> Any:
    if isinstance(x, float):
        return round(x, n)
    if isinstance(x, list):
        return [rd(v, n) for v in x]
    if isinstance(x, dict):
        return {k: rd(v, n) for k, v in x.items()}
    return x


def jl(name: str) -> Any:
    p = DERIVED / name
    return json.loads(p.read_text()) if p.exists() else None


def balanced(t: dict[str, Any]) -> float | None:
    """(media decil superior − media decil inferior)/2: neutral a la deriva del periodo."""
    if "mean_top_bps" not in t:
        return None
    return (t["mean_top_bps"] - t["mean_bot_bps"]) / 2


def main() -> None:
    inv, cov = jl("inventory.json"), jl("coverage_probe.json")
    man = json.loads(MANIFEST.read_text())
    out: dict[str, Any] = {
        "experiment": "M007 agente 2 — microestructura (OFI, desequilibrio L1, microprecio, "
                      "agresión tomadora) frente al umbral de coste",
        "written_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "data_source": "Binance Vision (CC BY-NC-SA 4.0; investigación histórica, §4.1)",
        "downloads": {"n_files": man["n_files"], "total_bytes": man["total_bytes"],
                      "manifest": "data/raw/m007_microstructure/manifest.json"},
    }
    # ------------------------------------------------------------------ cobertura
    covd: dict[str, Any] = {}
    for sym in ("ETHUSDT", "SOLUSDT", "BTCUSDT"):
        s = inv["symbols"][sym]
        p = cov["results"][sym]
        covd[sym] = {
            ds: {"listing_first": s[ds].get("first"), "listing_last": s[ds].get("last"),
                 "dev_files": s[ds].get("DEV_2022_2023", {}).get("n_files"),
                 "dev_missing_days": s[ds].get("DEV_2022_2023", {}).get("missing_days_inside_span"),
                 "head_probe_exists": f"{sum(v == 200 for v in p[ds].values())}/{len(p[ds])}"
                 if ds in p else None}
            for ds in s
        }
    out["coverage"] = {
        "note": ("El listado S3 está truncado hacia 2025-02-18; la cobertura posterior se comprobó "
                 "con HEAD (sin descargar ni registrar tamaños)."),
        "n_symbols_with_daily_bookTicker": inv["n_symbols_daily_bookTicker"],
        "n_symbols_with_daily_bookDepth": inv["n_symbols_daily_bookDepth"],
        "by_symbol": covd,
        "spot_klines_1s_BTCUSDT_head": cov.get("spot_klines_1s_BTCUSDT"),
    }
    # ------------------------------------------------------------------ alta frecuencia
    hf: dict[str, Any] = {}
    for sym in SYMS:
        e = jl(f"hf_eval_{sym}.json")
        if e is None:
            continue
        d = e["descriptive"]
        row: dict[str, Any] = {
            "fit": e["fit"], "eval": e["eval"],
            "mean_spread_bps": d["mean_spread_bps"], "tick": d["tick_inferred"],
            "share_seconds_spread_1tick": d["share_seconds_spread_1tick"],
            "hurdle_taker_min_bps": d["hurdle_taker_min_bps"],
            "hurdle_taker_std_bps": d["hurdle_taker_std_bps"],
            "target_std_bps": {h: d["target_dispersion"][h]["std_bps"] for h in HF_H},
            "required_ic_taker": d["required_ic_taker_normal_approx"],
            "required_ic_maker_fees": d["required_ic_maker_fees_normal_approx"],
            "contemporaneous_r2": d["contemporaneous_r2"],
            "autocorr_by_lag_minutes": d["autocorr_by_lag_minutes"],
            "by_horizon": {},
        }
        for h in HF_H:
            uni = {f: v[h] for f, v in e["univariate"].items() if h in v and "ic_fit" in v[h]}
            best = max(uni, key=lambda f: abs(uni[f]["ic_fit"]))
            ex_post = max(uni, key=lambda f: uni[f]["tails"]["d10"].get("gross_per_trade_bps", -1e9))
            b = uni[best]
            hb: dict[str, Any] = {
                "best_feature_by_fit_ic": best,
                "best_feature_eval": {
                    "ic_fit": b["ic_fit"], "ic_eval": b["ic_eval"], "r2_oos": b["r2_oos"],
                    "d10_gross_bps": b["tails"]["d10"].get("gross_per_trade_bps"),
                    "d10_ci95": b["tails"]["d10"].get("gross_ci95"),
                    "p1_gross_bps": b["tails"]["p1"].get("gross_per_trade_bps"),
                    "p01_gross_bps": b["tails"]["p01"].get("gross_per_trade_bps"),
                },
                "max_d10_gross_any_feature_ex_post": {
                    "feature": ex_post,
                    "d10_gross_bps": uni[ex_post]["tails"]["d10"]["gross_per_trade_bps"],
                    "ic_eval": uni[ex_post]["ic_eval"]},
                "max_abs_ic_eval_any_feature": max(abs(v["ic_eval"]) for v in uni.values()),
            }
            for mdl in ("OLS", "LGBM"):
                c = e["combined"][mdl][h]
                hb[mdl] = {"ic_eval": c["ic_eval"], "r2_oos": c["r2_oos"],
                           **{f"{t}_gross_bps": c["tails"][t].get("gross_per_trade_bps")
                              for t in ("d10", "p1", "p01")},
                           "d10_ci95": c["tails"]["d10"].get("gross_ci95"),
                           "p01_ci95": c["tails"]["p01"].get("gross_ci95")}
            row["by_horizon"][h] = hb
        row["lat1_h10"] = {f: {"ic_eval": v.get("ic_eval"),
                               "d10": v.get("tails", {}).get("d10", {}).get("gross_per_trade_bps")}
                           for f, v in e["univariate_lat1_h10"].items()}
        hf[sym] = row
    out["hf_l1_aggtrades"] = hf
    # ------------------------------------------------------------------ maker
    mk: dict[str, Any] = {}
    for sym in SYMS:
        m = jl(f"maker_{sym}.json")
        if m is None:
            continue
        u = m["unconditional_both_sides"]
        mk[sym] = {"n_decisions": m["n_decisions"], "unconditional": {
            k: {"fill_rate": v["fill_rate"],
                **{H: {"mid_drift_after_fill_bps": v[H]["mid_drift_after_fill_bps"],
                       "gross_bps": v[H]["gross_bps"],
                       "net_maker_taker_bps": v[H]["net_maker_taker_bps"],
                       "net_maker_maker_optimistic_bps": v[H]["net_maker_maker_optimistic_bps"]}
                   for H in ("H10", "H60", "H300") if H in v}}
            for k, v in u.items() if k != "n_orders"}}
        sc = {}
        for k, v in m["signal_conditioned"].items():
            q = v.get("queue_T60", {})
            sc[k] = {"n_orders": v["n_orders"], "fill_rate_queue_T60": q.get("fill_rate"),
                     "fill_rate_touch_T60": v.get("touch_T60", {}).get("fill_rate"),
                     "signal_move_all": v.get("signal_move_from_t_all_bps"),
                     "signal_move_if_filled": v.get("signal_move_from_t_if_filled_queue60_bps"),
                     "signal_move_if_not_filled": v.get("signal_move_from_t_if_not_filled_bps"),
                     **{H: q[H] for H in ("H60", "H300") if H in q}}
        mk[sym]["signal_conditioned"] = sc
    out["maker"] = mk
    # ------------------------------------------------------------------ velas 1m (tomador)
    kt = jl("klines_taker.json")
    kd: dict[str, Any] = {"fit": kt["fit"], "eval": kt["eval"], "cost_bps": kt["cost_round_trip_std_bps"]}
    for sym in SYMS:
        o = kt[sym]
        rows = {}
        for f in ("TI_60", "TI_240", "TI_1440", "TIz_1440", "SVN_1440", "PERS_24",
                  "FLOWRES_60", "FLOWRES_1440", "RET_60"):
            for h, v in o["univariate"][f].items():
                t = v["tails"]["d10"]
                rows[f"{f}|{h}"] = {"ic_fit": v["ic_fit"], "ic_eval": v["ic_eval"],
                                    "r2_oos": v["r2_oos"],
                                    "d10_gross_bps": t.get("gross_per_trade_bps"),
                                    "d10_balanced_bps": balanced(t),
                                    "d10_ci95": t.get("gross_ci95"),
                                    "n_top": t.get("n_top"), "n_bot": t.get("n_bot")}
        for g in ("OLS_flow", "OLS_ret"):
            for h, v in o["combined"][g].items():
                t = v["tails"]["d10"]
                rows[f"{g}|{h}"] = {"ic_fit": v["ic_fit"], "ic_eval": v["ic_eval"],
                                    "r2_oos": v["r2_oos"],
                                    "d10_gross_bps": t.get("gross_per_trade_bps"),
                                    "d10_balanced_bps": balanced(t),
                                    "d10_ci95": t.get("gross_ci95"),
                                    "n_top": t.get("n_top"), "n_bot": t.get("n_bot")}
        kd[sym] = {"qc": o["qc"], "target_std_bps": o["target_std_bps"],
                   "required_ic_decile_cost12": o["required_ic_decile_cost12_normal_approx"],
                   "rows": rows}
    out["klines_taker_1h_4h_24h"] = kd
    dp = jl("depth_eval.json")
    if dp:
        dd: dict[str, Any] = {"fit": dp["fit"], "eval": dp["eval"]}
        for sym in SYMS:
            o = dp.get(sym, {})
            if "univariate" not in o:
                dd[sym] = o
                continue
            dd[sym] = {"days": o["bookdepth_days"], "target_std_bps": o["target_std_bps"],
                       "rows": {f"{f}|{h}": {"ic_fit": v["ic_fit"], "ic_eval": v["ic_eval"],
                                             "d10_gross_bps": v["tails"]["d10"].get("gross_per_trade_bps"),
                                             "d10_balanced_bps": balanced(v["tails"]["d10"]),
                                             "d10_ci95": v["tails"]["d10"].get("gross_ci95")}
                                for f, d in o["univariate"].items() for h, v in d.items()}}
        out["bookdepth_imbalance"] = dd
    out["conclusion"] = {
        "taker": ("Ningún horizonte supera el umbral taker (10,1–12,4 pb ida y vuelta): decil "
                  "extremo fuera de muestra ≤ 2,5 pb (L1+aggTrades, 10 s–1 h), ≤ 2 pb en ETH y "
                  "señales de signo inestable en SOL (velas 1m, 1–24 h), ≤ 5,3 pb (bookDepth, "
                  "15 min–4 h). La señal es real a 10 s (IC 0,21 en ETH) pero vale ≈ 0,6 pb."),
        "maker": ("La ejecución pasiva no rescata la señal: deriva del mid tras la ejecución "
                  "negativa y bruto desde el precio límite ≈ −1 pb; las órdenes con señal que se "
                  "ejecutan pierden y las que no se ejecutan habrían ganado 5–23 pb (selección "
                  "adversa). Neto maker+taker ≈ −8 pb; maker+maker optimista −1,4 a −5 pb."),
        "recommendation": ("No añadir una familia de flujo de alta frecuencia (OFI, QI, microprecio, "
                           "agresión ≤ 1 h) al cribado M007: no cubre costes en DEV y bookTicker no "
                           "existe después del 2024-03-30 (no se puede seleccionar ni confirmar). "
                           "Mantener solo M7_XS_TAKER (ya prerregistrada, H = 24/168 h, cobertura "
                           "2022-2026) sin variantes nuevas. bookDepth no justifica una familia."),
        "cost_note": ("En símbolos de tick grueso el diferencial de 1 tick (5–12 pb) eleva el "
                      "umbral taker a ≈ 17–24 pb; el motor M007 debería usar un deslizamiento "
                      "por símbolo ≥ medio diferencial típico en lugar de 1 pb fijo."),
    }
    RESULTS_JSON.write_text(json.dumps(rd(out, 4), indent=1, ensure_ascii=False) + "\n", "utf-8")
    print(json.dumps(rd({k: out[k] for k in ("hf_l1_aggtrades", "maker")}, 2), indent=0)[:200])
    print("escrito", RESULTS_JSON)


if __name__ == "__main__":
    main()

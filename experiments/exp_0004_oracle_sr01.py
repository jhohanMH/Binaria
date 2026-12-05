"""EXP-0004 — Evaluación histórica de ORACLE-SR-01 (H-016).

Prerregistro: docs/PREREGISTRATION_ORACLE_SR01.md (publicado ANTES de ejecutar este script).
Configuración congelada: config/strategies/oracle_sr01.yaml.

Datos: velas spot de 1 s de Binance Vision (EXP-0004_inputs.json), 2022-01-01 … 2025-02-18,
cargadas con propósito ``research`` y ``holdout="exclude"``: se retiran la semana sandbox y
cualquier ventana protegida. Velas de 1 min construidas SOLO desde esas velas de 1 s.

Salidas: experiments/results/EXP-0004.json y docs/strategies/ORACLE-SR-01_RESULTS.md.
Uso: uv run python experiments/exp_0004_oracle_sr01.py
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import yaml

from oracle.domain import UseCase
from oracle.features.regime import causal_percentiles, regime_labels
from oracle.simulation.bars import minute_bars_from_seconds
from oracle.simulation.engine import (
    ContractTable,
    TimingSpec,
    concat_tables,
    contract_table,
    select_trades,
)
from oracle.simulation.metrics import CellSpec, classify, holm, returns, summarize
from oracle.simulation.second_prices import SecondPrices
from oracle.storage.datasets import code_version
from oracle.strategies.oracle_sr01 import (
    load_sr01_config,
    momentum5_directions,
    simple_reversal_directions,
    sr01_signals,
)
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
CFG = load_sr01_config(ROOT / "config" / "strategies" / "oracle_sr01.yaml")
INPUTS = ROOT / "experiments" / "results" / "EXP-0004_inputs.json"
OUT_JSON = ROOT / "experiments" / "results" / "EXP-0004.json"
OUT_MD = ROOT / "docs" / "strategies" / "ORACLE-SR-01_RESULTS.md"
LATENCIES = (CFG.timing.primary_latency_seconds, *CFG.timing.latency_sensitivity_seconds)
PRIMARY_LAT = CFG.timing.primary_latency_seconds
PERIODS = ("DEVELOPMENT", "VALIDATION", "ADDITIONAL", "ALL")
PAYOUTS = tuple(CFG.payout.scenarios_net)
R0 = CFG.payout.primary_net
ALPHA = CFG.statistics.alpha_familywise
FAMILY_M = len(CFG.assets) * len(CFG.horizons_seconds)
SEED = CFG.statistics.bootstrap.seed
TIMING = TimingSpec(
    latencies=tuple(sorted(set(LATENCIES))),
    horizons=tuple(CFG.horizons_seconds),
    entry_max_age_s=CFG.timing.entry_max_age_seconds,
    settle_max_age_s=dict(CFG.timing.settlement_max_age_seconds),
    decimals=CFG.timing.price_decimals,
)


# Convenciones que el script fija y que deben coincidir con la configuración congelada.
if CFG.payout.primary_tie_rule != "REFUND" or not CFG.selection.secondary_full_frequency:
    raise RuntimeError("la configuración no coincide con las convenciones implementadas")


def _sandbox_window() -> tuple[int, int]:
    """[inicio, fin) en época (s) de la semana sandbox, leída de config/settings.yaml."""
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    (w,) = [x for x in cfg["protected_windows"]["REAL"] if x["kind"] == "METHODOLOGY_SANDBOX"]

    def ep(v: str) -> int:
        return int(datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp())

    return ep(w["start"]), ep(w["end"])


SANDBOX = _sandbox_window()


def check_inputs(inputs: dict[str, Any]) -> None:
    """Defensa en profundidad: activos esperados, meses contiguos que cubren el rango y sin FAIL."""
    if set(inputs["assets"]) != set(CFG.assets):
        raise RuntimeError("activos de los insumos distintos de la configuración")
    first = np.datetime64(CFG.periods["DEVELOPMENT"][0], "M")
    last = np.datetime64(CFG.periods["ADDITIONAL"][1], "M")
    expected = [str(m) for m in np.arange(first, last + np.timedelta64(1, "M"))]
    for a, months in inputs["assets"].items():
        got = [m["first"][:7] for m in months]
        if got != expected:
            raise RuntimeError(f"{a}: meses de entrada {got[:3]}… distintos de {expected[:3]}…")
        if any(m["quality"] == "FAIL" for m in months):
            raise RuntimeError(f"{a}: algún mes con calidad FAIL")


def spec(boot: bool, salt: int) -> CellSpec:
    return CellSpec(
        PAYOUTS,
        R0,
        ALPHA / FAMILY_M,
        CFG.statistics.bootstrap.replications if boot else 0,
        SEED + salt,
    )


# ----------------------------------------------------------------------------- datos
def load_asset(ws: Workspace, ids: list[str]) -> tuple[pl.DataFrame, ContractTable, dict[str, int]]:
    def load(i: str) -> pl.DataFrame:
        return ws.datasets.load(
            i, holdout="exclude", purpose="research", use=UseCase.HISTORICAL_RESEARCH
        )

    bars_parts: list[pl.DataFrame] = []
    tables: list[ContractTable] = []
    stats = {"seconds_total": 0, "seconds_with_trades": 0}
    nxt = load(ids[0])
    for k in range(len(ids)):
        cur = nxt
        nxt = load(ids[k + 1]) if k + 1 < len(ids) else cur.head(0)
        cur_t = cur.get_column("ts_open").dt.epoch("s")
        if ((cur_t >= SANDBOX[0]) & (cur_t < SANDBOX[1])).any():
            raise RuntimeError("datos de la semana sandbox en una carga de investigación")
        stats["seconds_total"] += cur.height
        stats["seconds_with_trades"] += int((cur.get_column("n_trades") > 0).sum())
        if cur.filter(pl.col("n_trades") > 0).height == 0:
            continue
        bars = minute_bars_from_seconds(cur)
        head = nxt.filter(
            pl.col("ts_open") < cur.get_column("ts_open").max() + pl.duration(hours=1)
        )
        prices = SecondPrices.from_klines(pl.concat([cur, head]) if head.height else cur)
        decision = (bars.get_column("ts_open").dt.epoch("s") + 60).to_numpy().astype(np.int64)
        tables.append(contract_table(prices, decision, TIMING))
        bars_parts.append(bars)
        print("  mes", k + 1, "/", len(ids), bars.height, "velas 1m", flush=True)
    bars_all = pl.concat(bars_parts)
    if (
        not bars_all.get_column("ts_open").is_sorted()
        or bars_all.get_column("ts_open").n_unique() != bars_all.height
    ):
        raise RuntimeError("velas de 1 min no ordenadas o duplicadas")
    return bars_all, concat_tables(tables), stats


def period_labels(signal_ts: np.ndarray) -> np.ndarray:
    d = signal_ts.astype("datetime64[s]").astype("datetime64[D]")
    out = np.full(signal_ts.shape, "", dtype=object)
    for name, (a, b) in CFG.periods.items():
        lo, hi = np.datetime64(a), np.datetime64(b)
        out[(d >= lo) & (d <= hi)] = name
    # La semana sandbox no pertenece a ningún periodo, aunque no tenga datos.
    out[(signal_ts >= SANDBOX[0]) & (signal_ts < SANDBOX[1])] = ""
    return out


# --------------------------------------------------------------------- evaluación
def cell(
    cls_all: np.ndarray, day: np.ndarray, per: np.ndarray, boot: bool, salt: int
) -> dict[str, Any]:
    res: dict[str, Any] = {}
    for p in PERIODS:
        m = np.ones(per.shape, bool) if p == "ALL" else (per == p)
        res[p] = summarize(cls_all[m], day[m], spec(boot, salt * 10 + PERIODS.index(p)))
    return res


def evaluate_asset(asset: str, bars: pl.DataFrame, tab: ContractTable) -> dict[str, Any]:
    sig = sr01_signals(bars, CFG)
    sig_ts = (sig.get_column("signal_ts").dt.epoch("s")).to_numpy().astype(np.int64)
    if not np.array_equal(sig_ts, tab.decision_ts):
        raise RuntimeError("desalineación entre señales y tabla de contratos")
    per = period_labels(sig_ts)
    day = sig_ts // 86_400
    dirs = {
        "SR01": sig.get_column("direction").to_numpy().astype(object),
        "SIMPLE_REVERSAL": simple_reversal_directions(sig).to_numpy().astype(object),
        "MOMENTUM_5M": momentum5_directions(sig, bars.select("close")).to_numpy().astype(object),
    }
    out: dict[str, Any] = {"activity": {}, "strategies": {}}
    status = sig.get_column("status").to_numpy().astype(object)
    valid = sig.get_column("valid").to_numpy()
    for p in PERIODS:
        m = np.ones(per.shape, bool) if p == "ALL" else (per == p)
        n_days = max(int(np.unique(day[m]).size), 1)
        cand = int(np.isin(dirs["SR01"][m], ["CALL", "PUT"]).sum())
        out["activity"][p] = {
            "bars_1m": int(m.sum()),
            "valid_windows": int(valid[m].sum()),
            "days": n_days,
            "status_counts": {s: int((status[m] == s).sum()) for s in np.unique(status[m])},
            "sr01_candidates": cand,
            "sr01_candidates_per_day": cand / n_days,
            "abstention_share_of_valid": 1 - cand / max(int(valid[m].sum()), 1),
        }
    # Régimen de volatilidad (solo análisis): percentil causal de sigma_pre a 30 días.
    # Referencia del régimen: solo σ_pre de ventanas válidas (las que cruzan huecos no cuentan).
    sigma = np.where(valid, sig.get_column("sigma_pre").to_numpy().astype(float), np.nan)
    t_open = sig_ts - 60
    win_s = CFG.regime.window_days * 86_400
    min_count = int(CFG.regime.min_coverage_fraction * CFG.regime.window_days * 1440)
    b: dict[str, float] = {str(k): float(v) for k, v in CFG.regime.bounds_percentile.items()}
    salt = 0
    for name, d in dirs.items():
        out["strategies"][name] = {}
        for h in CFG.horizons_seconds:
            hres: dict[str, Any] = {}
            primary_sel = np.zeros(0, dtype=np.int64)
            primary_cls = np.zeros(0)
            for lat in TIMING.latencies:
                sel = select_trades(d, tab, lat, h)
                for ref in ("STRICT", "VWAP5"):
                    if ref == "VWAP5" and lat != PRIMARY_LAT:
                        continue
                    cls_ = classify(tab.outcome[(lat, h, ref)][sel], d[sel])
                    salt += 1
                    # IC por bootstrap de días en todas las celdas de SR-01; benchmarks: puntuales.
                    boot = name == "SR01"
                    hres[f"lat{lat}_{ref}_NON_OVERLAP"] = {
                        "selected": int(sel.size),
                        **cell(cls_, day[sel], per[sel], boot, salt),
                    }
                    if name == "SR01" and lat == PRIMARY_LAT and ref == "STRICT":
                        primary_sel, primary_cls = sel, cls_
            if name == "SR01":
                full = select_trades(d, tab, PRIMARY_LAT, h, full_frequency=True)
                fcls = classify(tab.outcome[(PRIMARY_LAT, h, "STRICT")][full], d[full])
                hres[f"lat{PRIMARY_LAT}_STRICT_FULL_FREQUENCY"] = {
                    "inference_note": "operaciones solapadas: los p binomiales exactos no son "
                    "válidos (no independientes); usar los IC por bootstrap de días",
                    "selected": int(full.size),
                    **cell(fcls, day[full], per[full], True, salt + 5000),
                }
                hres["diagnostics"] = sr01_diagnostics(
                    primary_sel,
                    primary_cls,
                    d,
                    tab,
                    h,
                    per,
                    day,
                    sigma,
                    t_open,
                    win_s,
                    min_count,
                    b,
                    sig_ts,
                )
                hres["diagnostics"]["signed_move_signal_close_to_entry_bps"] = signal_to_entry_bps(
                    bars, tab, primary_sel, d
                )
            out["strategies"][name][str(h)] = hres
    # Diagnóstico de robustez: SR-01 con extremos de los cierres de 1 s (no es la estrategia primaria).
    robust = sr01_signals(bars, CFG, low_col="min_close_1s", high_col="max_close_1s")
    rd = robust.get_column("direction").to_numpy().astype(object)
    out["robust_low_from_1s_closes"] = {}
    for h in CFG.horizons_seconds:
        sel = select_trades(rd, tab, PRIMARY_LAT, h)
        cls_ = classify(tab.outcome[(PRIMARY_LAT, h, "STRICT")][sel], rd[sel])
        out["robust_low_from_1s_closes"][str(h)] = {
            "selected": int(sel.size),
            **cell(cls_, day[sel], per[sel], False, 9000 + h),
        }
    return out


def sr01_diagnostics(
    sel: np.ndarray,
    cls_: np.ndarray,
    d: np.ndarray,
    tab: ContractTable,
    h: int,
    per: np.ndarray,
    day: np.ndarray,
    sigma: np.ndarray,
    t_open: np.ndarray,
    win_s: int,
    min_count: int,
    b: dict[str, float],
    sig_ts: np.ndarray,
) -> dict[str, Any]:
    rng = np.random.default_rng(SEED + h)
    res: dict[str, Any] = {}
    # 1) Régimen
    pct = causal_percentiles(t_open, sigma, sel, win_s, min_count)
    lab = regime_labels(pct, b["LOW"], b["NORMAL"], b["HIGH"])
    res["by_regime"] = {
        p: {
            r: summarize(
                cls_[(lab == r) & ((per[sel] == p) | (p == "ALL"))],
                day[sel][(lab == r) & ((per[sel] == p) | (p == "ALL"))],
                spec(False, 0),
            )
            for r in ("LOW", "NORMAL", "HIGH", "EXTREME", "UNKNOWN")
        }
        for p in PERIODS
    }
    # 1b) Solo descriptivo, motivado por la literatura (ORACLE-SR-01_LITERATURE.md):
    #     dirección (asimetría caídas/subidas) y fase del reloj de la señal (ráfagas periódicas
    #     en marcas de 5 y 15 min). M15: signal_ts múltiplo de 900 s; M5: de 300 s y no de 900 s.
    st = sig_ts[sel]
    groups = {
        "by_direction": (d[sel], ("CALL", "PUT")),
        "by_clock_phase": (
            np.where(st % 900 == 0, "M15", np.where(st % 300 == 0, "M5", "OTHER")),
            ("M15", "M5", "OTHER"),
        ),
    }
    for gname, (g, cats) in groups.items():
        res[gname] = {
            p: {
                k: summarize(
                    cls_[(g == k) & ((per[sel] == p) | (p == "ALL"))],
                    day[sel][(g == k) & ((per[sel] == p) | (p == "ALL"))],
                    spec(False, 0),
                )
                for k in cats
            }
            for p in PERIODS
        }
    # 2) Benchmark aleatorio: mismas operaciones, dirección aleatoria con P(CALL) igual a SR-01
    res["random_direction_benchmark"] = {}
    o = tab.outcome[(PRIMARY_LAT, h, "STRICT")][sel]
    for p in PERIODS:
        m = (per[sel] == p) | (p == "ALL")
        oo, dd = o[m], d[sel][m]
        ok = oo != "NOT_EVALUABLE"
        oo, dd = oo[ok], dd[ok]
        if oo.size == 0:
            continue
        p_call = float((dd == "CALL").mean())
        reps = CFG.statistics.random_benchmark_replications
        rand_call = rng.random((reps, oo.size)) < p_call
        win = np.where(rand_call, oo == "CALL_WIN", oo == "PUT_WIN")
        loss = np.where(rand_call, oo == "PUT_WIN", oo == "CALL_WIN")
        nt = win.sum(1) + loss.sum(1)
        wr = win.sum(1) / np.where(nt > 0, nt, np.nan)
        ev = (win.sum(1) * R0 - loss.sum(1)) / oo.size
        obs = classify(oo, dd)
        obs_wr = float((obs == 1).sum() / max(((obs == 1) | (obs == -1)).sum(), 1))
        res["random_direction_benchmark"][p] = {
            "p_call": p_call,
            "replications": reps,
            "win_rate_p2_5": float(np.nanquantile(wr, 0.025)),
            "win_rate_p50": float(np.nanquantile(wr, 0.5)),
            "win_rate_p97_5": float(np.nanquantile(wr, 0.975)),
            "ev_p2_5": float(np.quantile(ev, 0.025)),
            "ev_p97_5": float(np.quantile(ev, 0.975)),
            "sr01_win_rate": obs_wr,
            "sr01_percentile_vs_random": float((wr < obs_wr).mean() * 100),
        }
    # 3) Placebo P1: mismas direcciones aplicadas al resultado de 24 h después
    target = tab.decision_ts[sel] + 86_400
    j = np.searchsorted(tab.decision_ts, target)
    jj = np.clip(j, 0, tab.decision_ts.size - 1)
    ok = (j < tab.decision_ts.size) & (tab.decision_ts[jj] == target)
    j = jj
    o_shift = np.full(sel.size, "NOT_EVALUABLE", dtype=object)
    o_shift[ok] = tab.outcome[(PRIMARY_LAT, h, "STRICT")][j[ok]]
    cls_shift = classify(o_shift.astype(str), d[sel])
    res["placebo_shift_24h"] = cell(cls_shift, day[sel], per[sel], False, 0)
    # 4) Concentración temporal y estabilidad (pago primario, empates reembolsados)
    res["concentration"] = {}
    for p in PERIODS:
        m = ((per[sel] == p) | (p == "ALL")) & ~np.isnan(cls_)
        r = returns(cls_[m], R0, "REFUND")
        if r.size == 0:
            continue
        dd_ = day[sel][m]
        uniq, inv = np.unique(dd_, return_inverse=True)
        daily = np.bincount(inv, weights=r)
        top = np.sort(daily)[::-1]
        months = (sig_ts[sel][m].astype("datetime64[s]").astype("datetime64[M]")).astype(str)
        mu = np.unique(months)
        lomo = [float(r[months != mm].mean()) for mm in mu] if mu.size > 1 else []
        quarters = sig_ts[sel][m].astype("datetime64[s]").astype("datetime64[M]").astype(int) // 3
        res["concentration"][p] = {
            "total_units": float(r.sum()),
            "days": int(uniq.size),
            "top5_days_units": float(top[:5].sum()),
            "ev_without_top5_days": float(r[~np.isin(inv, np.argsort(daily)[::-1][:5])].mean())
            if uniq.size > 5
            else None,
            "leave_one_month_out_ev_min": min(lomo) if lomo else None,
            "leave_one_month_out_ev_max": max(lomo) if lomo else None,
            "ev_by_quarter": {str(q): float(r[quarters == q].mean()) for q in np.unique(quarters)},
        }
    # 5) ¿Recuperación antes o después de la entrada? Movimiento firmado (pb) señal→entrada y entrada→vencimiento
    sign = np.where(d[sel] == "CALL", 1.0, -1.0)
    e = tab.entry_price[PRIMARY_LAT][sel]
    x = tab.settle_price[(PRIMARY_LAT, h)][sel]
    with np.errstate(invalid="ignore", divide="ignore"):
        post = sign * np.log(x / e) * 1e4
    res["signed_move_entry_to_expiry_bps"] = {
        p: {
            "mean": _nanstat(post[(per[sel] == p) | (p == "ALL")], np.mean),
            "median": _nanstat(post[(per[sel] == p) | (p == "ALL")], np.median),
        }
        for p in PERIODS
    }
    return res


def _nanstat(x: np.ndarray, fn: Any) -> float | None:
    x = x[np.isfinite(x)]
    return float(fn(x)) if x.size else None


def signal_to_entry_bps(
    bars: pl.DataFrame, tab: ContractTable, sel: np.ndarray, d: np.ndarray
) -> dict[str, float | None]:
    c = bars.get_column("close").to_numpy()[sel]
    e = tab.entry_price[PRIMARY_LAT][sel]
    sign = np.where(d[sel] == "CALL", 1.0, -1.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        mv = sign * np.log(e / c) * 1e4
    return {"mean": _nanstat(mv, np.mean), "median": _nanstat(mv, np.median)}


# ------------------------------------------------------------------ inferencia final
def _num(x: Any, default: float = np.nan) -> float:
    """Valor numérico o ``default`` si falta (None). NaN se conserva: toda comparación con NaN
    es falsa, así que un criterio sin dato nunca se cumple."""
    return default if x is None else float(x)


def _ev(cell_period: dict[str, Any], field: str = "ev_refund") -> float:
    return _num(cell_period.get("by_payout", {}).get(f"{R0:.2f}", {}).get(field))


def confirmatory(results: dict[str, Any]) -> dict[str, Any]:
    """Familia prerregistrada: activo × horizonte, latencia 1 s, STRICT, sin solapes, VALIDATION.

    p de decisión por celda = máx(p binomial exacto, p robusto por conglomerados de día); Holm
    sobre esos p. También se informa Holm sobre los p exactos solos (no decide).
    """
    key = f"lat{PRIMARY_LAT}_STRICT_NON_OVERLAP"
    p_dec: dict[str, float] = {}
    p_exact: dict[str, float] = {}
    p_cluster: dict[str, float] = {}
    for a in CFG.assets:
        for h in CFG.horizons_seconds:
            bp = results[a]["strategies"]["SR01"][str(h)][key]["VALIDATION"].get("by_payout", {})
            c = bp.get(f"{R0:.2f}", {})
            p_exact[f"{a}_{h}"] = _num(c.get("p_exact_one_sided"), 1.0)
            p_cluster[f"{a}_{h}"] = _num(c.get("p_cluster_day_one_sided"), 1.0)
            p_dec[f"{a}_{h}"] = _num(c.get("p_one_sided_conservative"), 1.0)
    adj = holm(p_dec)
    adj_exact = holm(p_exact)
    verdicts: dict[str, Any] = {}
    for a in CFG.assets:
        for h in CFG.horizons_seconds:
            sr = results[a]["strategies"]["SR01"][str(h)]
            val = sr[key]["VALIDATION"]
            if val.get("evaluable", 0) == 0:
                verdicts[f"{a}_{h}"] = {
                    "verdict": "INCONCLUSIVE",
                    "reason": "sin operaciones evaluables",
                    "primary": h == CFG.primary_horizon_seconds,
                }
                continue
            ev = _ev(val)
            ci_raw = val.get("ev_refund_ci95_day_bootstrap", {}).get(f"{R0:.2f}")
            ci = [_num(ci_raw[0]), _num(ci_raw[1])] if ci_raw else [np.nan, np.nan]
            rnd = sr["diagnostics"]["random_direction_benchmark"].get("VALIDATION", {})
            rev = results[a]["strategies"]["SIMPLE_REVERSAL"][str(h)][key]["VALIDATION"]
            wr = _num(val.get("win_rate_nontie"))
            crit = {
                "holm_p_lt_alpha": adj[f"{a}_{h}"] < ALPHA,
                "ev_ci95_low_gt_0": bool(ci[0] > 0),
                "ev_dev_gt_0": bool(_ev(sr[key]["DEVELOPMENT"]) > 0),
                "ev_additional_gt_0": bool(_ev(sr[key]["ADDITIONAL"]) > 0),
                "ev_gt_0_all_latencies": all(
                    _ev(sr[f"lat{x}_STRICT_NON_OVERLAP"]["VALIDATION"]) > 0
                    for x in TIMING.latencies
                ),
                "ev_gt_0_vwap5": bool(
                    _ev(sr[f"lat{PRIMARY_LAT}_VWAP5_NON_OVERLAP"]["VALIDATION"]) > 0
                ),
                "beats_random_p97_5": bool(wr > _num(rnd.get("win_rate_p97_5"))),
                "beats_simple_reversal": bool(wr > _num(rev.get("win_rate_nontie"))),
            }
            if all(crit.values()):
                v = "SUPPORTED"
            elif ci[1] < 0:
                v = "REFUTED"
            else:
                v = "INCONCLUSIVE"
            verdicts[f"{a}_{h}"] = {
                "verdict": v,
                "ev_validation": ev,
                "ev_ci95": ci,
                "p_exact": p_exact[f"{a}_{h}"],
                "p_cluster_day": p_cluster[f"{a}_{h}"],
                "p_raw": p_dec[f"{a}_{h}"],
                "p_holm": adj[f"{a}_{h}"],
                "p_holm_exact_only": adj_exact[f"{a}_{h}"],
                "criteria": crit,
                "primary": h == CFG.primary_horizon_seconds,
            }
    return {
        "family": list(p_dec),
        "alpha": ALPHA,
        "decision_p": "max(p_exact_binomial, p_cluster_day_CR1)",
        "p_raw": p_dec,
        "p_holm": adj,
        "p_holm_exact_only": adj_exact,
        "verdicts": verdicts,
    }


def main() -> None:
    # Versión del código al EMPEZAR. La ejecución confirmatoria exige el árbol limpio, es decir,
    # el código del commit congelado sin cambios locales.
    started_code = code_version(ROOT)
    if started_code.endswith("+dirty") or started_code == "unknown":
        raise SystemExit(
            f"árbol de trabajo no limpio o sin git ({started_code}): EXP-0004 solo se ejecuta "
            "sobre un commit congelado sin cambios locales"
        )
    started_at = datetime.now(UTC).isoformat()
    ws = Workspace.open(ROOT)
    inputs = json.loads(INPUTS.read_text(encoding="utf-8"))
    check_inputs(inputs)
    results: dict[str, Any] = {}
    data_stats: dict[str, Any] = {}
    for asset in CFG.assets:
        ids = [m["dataset_id"] for m in inputs["assets"][asset]]
        print(asset, "cargando", len(ids), "meses", flush=True)
        bars, tab, st = load_asset(ws, ids)
        data_stats[asset] = {
            **st,
            "bars_1m": bars.height,
            "first": str(bars.get_column("ts_open").min()),
            "last": str(bars.get_column("ts_open").max()),
        }
        results[asset] = evaluate_asset(asset, bars, tab)
        del bars, tab
    conf = confirmatory(results)
    payload = {
        "experiment": "EXP-0004",
        "strategy": CFG.strategy_id,
        "config_version": CFG.version,
        "hypothesis": CFG.hypothesis_id,
        "started_at": started_at,
        "run_at": datetime.now(UTC).isoformat(),
        "code_version": started_code,
        "code_version_at_end": code_version(ROOT),
        "inputs_file": str(INPUTS.relative_to(ROOT)),
        "inputs_sha256": hashlib.sha256(INPUTS.read_bytes()).hexdigest(),
        "data": data_stats,
        "confirmatory": conf,
        "results": results,
        "constraints": [
            "Precios de referencia de Binance spot (último negociado); no son precios ejecutables ni "
            "liquidaciones de Quotex ni de ninguna plataforma.",
            "Pagos netos: escenarios matemáticos, no condiciones verificadas de ninguna plataforma.",
            "Semana sandbox 2024-01-01..07 excluida; holdout 2026 y prueba prospectiva no accedidos.",
        ],
    }
    OUT_JSON.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, default=float), encoding="utf-8"
    )
    write_report(payload)
    print("veredictos:", {k: v["verdict"] for k, v in conf["verdicts"].items()}, flush=True)


def _fmt(x: Any, pct: bool = False, nd: int = 4) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "—"
    return f"{100 * x:.2f} %" if pct else f"{x:.{nd}f}"


def write_report(p: dict[str, Any]) -> None:
    key = f"lat{PRIMARY_LAT}_STRICT_NON_OVERLAP"
    L = [
        "# ORACLE-SR-01 — Resultados de EXP-0004 (generado automáticamente)\n",
        f"Ejecución: {p['run_at']} · código `{p['code_version']}` · configuración {p['config_version']}.",
        "Generado por `experiments/exp_0004_oracle_sr01.py`; no editar a mano.\n",
        "## Familia confirmatoria (VALIDATION 2024, latencia 1 s, referencias estrictas, sin solapes, pago 0,80)\n",
        "| Activo_h | EV | IC 95 % (bootstrap días) | p bruto | p Holm | Veredicto |",
        "|---|---|---|---|---|---|",
    ]
    for k, v in p["confirmatory"]["verdicts"].items():
        ci = v.get("ev_ci95", [None, None])
        L.append(
            f"| {k}{' (primario)' if v.get('primary') else ''} | {_fmt(v.get('ev_validation'))} | "
            f"[{_fmt(ci[0])}, {_fmt(ci[1])}] | {_fmt(v.get('p_raw'), nd=4)} | {_fmt(v.get('p_holm'), nd=4)} | "
            f"**{v['verdict']}** |"
        )
    L.append("\n## SR-01 por periodo (latencia 1 s, estricta, sin solapes)\n")
    L.append(
        "| Activo | h | Periodo | Operaciones | Acierto s/empates | IC Wilson | Empates | EV(0,80) reembolso | EV(0,80) empate=pérdida | Pago de equilibrio |"
    )
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for a, r in p["results"].items():
        for h, hr in r["strategies"]["SR01"].items():
            for per in PERIODS:
                c = hr[key][per]
                if not c.get("evaluable"):
                    continue
                bp = c["by_payout"][f"{R0:.2f}"]
                wi = c.get("win_rate_nontie_ci95_wilson") or [None, None]
                L.append(
                    f"| {a} | {h} | {per} | {c['evaluable']} | {_fmt(c.get('win_rate_nontie'), True)} | "
                    f"[{_fmt(wi[0], True)}, {_fmt(wi[1], True)}] | {c['ties']} | {_fmt(bp['ev_refund'])} | "
                    f"{_fmt(bp['ev_loss'])} | {_fmt(c.get('breakeven_payout'))} |"
                )
    L.append("\n## Benchmarks (VALIDATION, misma convención)\n")
    L.append(
        "| Activo | h | SR-01 acierto | Reversión simple | Momentum 5 min | Aleatorio p2,5–p97,5 |"
    )
    L.append("|---|---|---|---|---|---|")
    for a, r in p["results"].items():
        for h in r["strategies"]["SR01"]:
            s = r["strategies"]
            rnd = s["SR01"][h]["diagnostics"]["random_direction_benchmark"].get("VALIDATION", {})
            L.append(
                f"| {a} | {h} | {_fmt(s['SR01'][h][key]['VALIDATION'].get('win_rate_nontie'), True)} | "
                f"{_fmt(s['SIMPLE_REVERSAL'][h][key]['VALIDATION'].get('win_rate_nontie'), True)} | "
                f"{_fmt(s['MOMENTUM_5M'][h][key]['VALIDATION'].get('win_rate_nontie'), True)} | "
                f"{_fmt(rnd.get('win_rate_p2_5'), True)} – {_fmt(rnd.get('win_rate_p97_5'), True)} |"
            )
    L.append(
        "\n## Desgloses descriptivos (SR-01, VALIDATION, latencia 1 s, estricta, sin solapes)\n"
    )
    L.append("| Activo | h | Desglose | Categoría | Evaluables | Acierto s/empates | EV(0,80) |")
    L.append("|---|---|---|---|---|---|---|")
    for a, r in p["results"].items():
        for h, hr in r["strategies"]["SR01"].items():
            for gname in ("by_direction", "by_clock_phase", "by_regime"):
                for k, c in hr["diagnostics"][gname]["VALIDATION"].items():
                    bp = c.get("by_payout", {}).get(f"{R0:.2f}", {})
                    L.append(
                        f"| {a} | {h} | {gname} | {k} | {c['evaluable']} | "
                        f"{_fmt(c.get('win_rate_nontie'), True)} | {_fmt(bp.get('ev_refund'))} |"
                    )
    L.append(
        "\n## Sensibilidad a la latencia y a la referencia (SR-01, VALIDATION, EV con pago 0,80)\n"
    )
    L.append(
        "| Activo | h | " + " | ".join(f"lat {x} s" for x in TIMING.latencies) + " | VWAP 5 s |"
    )
    L.append("|---|---|" + "---|" * (len(TIMING.latencies) + 1))
    for a, r in p["results"].items():
        for h, hr in r["strategies"]["SR01"].items():
            cells = [
                _fmt(
                    hr[f"lat{x}_STRICT_NON_OVERLAP"]["VALIDATION"]
                    .get("by_payout", {})
                    .get(f"{R0:.2f}", {})
                    .get("ev_refund")
                )
                for x in TIMING.latencies
            ]
            vw = _fmt(
                hr[f"lat{PRIMARY_LAT}_VWAP5_NON_OVERLAP"]["VALIDATION"]
                .get("by_payout", {})
                .get(f"{R0:.2f}", {})
                .get("ev_refund")
            )
            L.append(f"| {a} | {h} | " + " | ".join(cells) + f" | {vw} |")
    L.append("\n## Restricciones\n")
    L += [f"- {c}" for c in p["constraints"]]
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

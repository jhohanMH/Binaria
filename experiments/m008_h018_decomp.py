"""M008 — Descomposición DESCRIPTIVA de H-018 (funding extremo, contraria; M006).

No es una prueba nueva ni selecciona nada: reanaliza la variante que M006 eligió en DEV
(``H018_FUNDING_CROWD[z=1.5,h=24]``) con los datos ya usados por M006, solo fuera de las
ventanas protegidas: DEV 2022-01-01…2024-01-01 y SEL 2024-01-01…2025-02-18 (ETH y BTC).

Separa cada operación en:
- componente direccional (PnL de precio);
- componente de financiación (funding cobrado o pagado);
- costes.
Compara la parte direccional con la exposición equivalente sin señal: el mismo lado, en una hora
al azar del mismo trimestre (500 repeticiones), y con el LARGO pasivo. Describe la interacción con
OI, precio, funding acumulado, volatilidad, tendencia, liquidez y cambios de posicionamiento
(terciles por periodo).
Escribe experiments/results/M008_H018_decomposition.json.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from oracle.futures.hypotheses import funding_crowd
from oracle.futures.lab import Costs, Panel, build_panel, simulate
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "M008_H018_decomposition.json"
PERIODS = {"DEV": ("2022-01-01", "2024-01-01"), "SEL": ("2024-01-01", "2025-02-18")}
H, Z = 24, 1.5
REPS = 500


def ts(s: str) -> int:
    return int(datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp())


def load_panel(ws: Workspace, asset: str) -> Panel:
    in8 = json.loads((ROOT / "experiments/results/EXP-0008_inputs.json").read_text())["datasets"]
    in9 = json.loads((ROOT / "experiments/results/EXP-0009_inputs.json").read_text())["datasets"]
    lo, hi = datetime(2022, 1, 1, tzinfo=UTC), datetime(2025, 2, 18, tzinfo=UTC)

    def get(src: dict[str, Any], key: str, col: str) -> Any:
        df = ws.datasets.load(src[key]["dataset_id"], holdout="exclude", purpose="research")
        return df.filter((pl.col(col) >= lo) & (pl.col(col) < hi))

    ref = "BTCUSDT_PERP" if asset.startswith("ETH") else "ETHUSDT_PERP"
    return build_panel(
        asset,
        get(in8, f"{asset}|klines_monthly", "ts_open"),
        get(in8, f"{asset}|fundingRate_monthly", "ts"),
        premium=get(in9, f"{asset}|premiumIndexKlines_monthly", "ts_open"),
        positioning=get(in9, f"{asset}|metrics_daily", "ts"),
        ref_bars=get(in8, f"{ref}|klines_monthly", "ts_open"),
    )


def covariates(p: Panel, i: int) -> dict[str, float]:
    """Variables conocidas al cierre de la vela de decisión ``i``."""

    def ratio(x: np.ndarray | None, lag: int) -> float:
        if x is None or i - lag < 0 or not (np.isfinite(x[i]) and np.isfinite(x[i - lag])):
            return np.nan
        return float(x[i] / x[i - lag] - 1.0) if x[i - lag] != 0 else np.nan

    lr = np.diff(np.log(p.c[max(i - 72, 0) : i + 1]))
    fund72 = sum(p.fund_at.get(j, 0.0) for j in range(i - 71, i + 1))
    qv = p.v * p.c
    q24 = np.nansum(qv[max(i - 23, 0) : i + 1])
    q30 = np.nanmedian([np.nansum(qv[k - 23 : k + 1]) for k in range(i - 720, i, 24) if k >= 23])
    ma30 = np.nanmean(p.c[max(i - 720, 0) : i])
    ls = p.ls_global
    return {
        "ret_24h": ratio(p.c, 24),
        "ret_72h": ratio(p.c, 72),
        "funding_72h": float(fund72),
        "vol_72h": float(np.nanstd(lr)) if lr.size > 10 else np.nan,
        "trend_30d": float(p.c[i] / ma30 - 1.0) if np.isfinite(ma30) else np.nan,
        "liquidity_24h": float(np.log(q24 / q30)) if q30 and np.isfinite(q30) else np.nan,
        "oi_chg_24h": ratio(p.oi, 24),
        "ls_global_chg_24h": float(ls[i] - ls[i - 24])
        if ls is not None and np.isfinite(ls[i]) and np.isfinite(ls[i - 24])
        else np.nan,
    }


def bps(x: np.ndarray) -> float | None:
    return float(np.mean(x) * 1e4) if x.size else None


def decompose(p: Panel, lo: str, hi: str, rng: np.random.Generator) -> dict[str, Any]:
    side = funding_crowd(p, {"z": Z})
    tr = simulate(p, side, H, Costs())
    a, b = np.searchsorted(p.t, ts(lo)), np.searchsorted(p.t, ts(hi))
    m = (tr.entry_i - 1 >= a) & (tr.exit_i < b)
    t = tr.select(m)
    cost = Costs().round_trip
    out: dict[str, Any] = {"trades": t.n}
    for name, sel in {"all": t.side != 0, "long": t.side > 0, "short": t.side < 0}.items():
        out[name] = {
            "n": int(sel.sum()),
            "net_bps": bps(t.net[sel]),
            "price_bps": bps(t.gross[sel]),
            "funding_bps": bps(t.funding[sel]),
            "cost_bps": -cost * 1e4 if sel.any() else None,
        }
    # Exposición equivalente sin señal: mismo lado, hora al azar del mismo trimestre.
    valid = np.flatnonzero(
        np.isfinite(p.o[1:]) & np.isfinite(np.r_[p.c[H:], np.full(H, np.nan)][: p.size - 1])
    )
    valid = valid[(valid >= a) & (valid < b - H - 1)]
    q_of = (p.t[valid] // (86400 * 91)).astype(np.int64)
    pools = {int(q): valid[q_of == q] for q in np.unique(q_of)}
    fwd = np.full(p.size, np.nan)
    fwd[valid] = p.c[valid + H] / p.o[valid + 1] - 1.0
    draws = []
    for _ in range(REPS):
        g = []
        for e, s in zip(t.entry_i, t.side, strict=True):
            pool = pools.get(int(p.t[e - 1] // (86400 * 91)), np.array([], dtype=np.int64))
            if pool.size:
                g.append(s * fwd[int(rng.choice(pool))])
        draws.append(np.mean(g) if g else np.nan)
    d = np.array(draws)
    real = float(np.mean(t.gross)) if t.n else np.nan
    out["same_side_random_time"] = {
        "mean_price_bps": float(np.nanmean(d) * 1e4),
        "p95_price_bps": float(np.nanquantile(d, 0.95) * 1e4),
        "percentile_of_real": float((d < real).mean()),
        "reps": REPS,
    }
    fin = np.flatnonzero(np.isfinite(p.c[a:b])) + a  # la semana sandbox 2024-W01 falta
    c0, c1 = p.c[fin[0]], p.c[fin[-1]]
    long24 = fwd[valid]
    out["passive_long"] = {
        "buy_hold_return": float(c1 / c0 - 1.0),
        "mean_24h_bps": bps(long24),
    }
    cov = [covariates(p, int(e - 1)) for e in t.entry_i]
    inter: dict[str, Any] = {}
    for k in cov[0] if cov else []:
        v = np.array([c[k] for c in cov])
        ok = np.isfinite(v)
        if ok.sum() < 9:
            inter[k] = None
            continue
        q1, q2 = np.quantile(v[ok], [1 / 3, 2 / 3])
        inter[k] = {
            f"T{n + 1}": {"n": int(s.sum()), "price_bps": bps(t.gross[s]), "net_bps": bps(t.net[s])}
            for n, s in enumerate((ok & (v <= q1), ok & (v > q1) & (v <= q2), ok & (v > q2)))
        }
    out["interactions_terciles"] = inter
    return out


def main() -> None:
    ws = Workspace.open(ROOT)
    rng = np.random.default_rng(20261207)
    res: dict[str, Any] = {
        "variant": f"H018_FUNDING_CROWD[z={Z},h={H}] (elegida por M006 en DEV)",
        "note": "Descriptivo sobre datos ya usados; fuera de ventanas protegidas; no decide nada",
        "periods": PERIODS,
        "costs_round_trip_bps": Costs().round_trip * 1e4,
        "assets": {},
    }
    for asset in ("ETHUSDT_PERP", "BTCUSDT_PERP"):
        p = load_panel(ws, asset)
        res["assets"][asset] = {n: decompose(p, lo, hi, rng) for n, (lo, hi) in PERIODS.items()}
        for n, r in res["assets"][asset].items():
            al = r["all"]
            print(
                asset,
                n,
                r["trades"],
                f"neto {al['net_bps']}",
                f"precio {al['price_bps']}",
                f"funding {al['funding_bps']}",
                f"azar mismo lado {r['same_side_random_time']['mean_price_bps']:.1f}",
                f"pct {r['same_side_random_time']['percentile_of_real']:.2f}",
            )
    res |= {"code_version": code_version(ROOT), "written_at": datetime.now(UTC).isoformat()}
    OUT.write_text(json.dumps(res, indent=1, default=float) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

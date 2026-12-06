"""EXP-0008 (paso 1) — Descubrimiento de estrategias de FUTUROS en DEV (2022-01-01 … 2023-12-31).

Perpetuos USD-M ETHUSDT y BTCUSDT, velas de 1 h y funding real (Binance Vision). Costes: comisión
taker 0,05 % por lado (VIP 0; a verificar con la cuenta), deslizamiento 1 pb por lado y 3 pb en stops.
Stop de protección 3·ATR24 en todas las configuraciones (fijo, no se ajusta).

Selección walk-forward por familia (pliegues trimestrales 2022T3 … 2023T4 de oracle.lab.cv): en
cada pliegue se elige la configuración con mayor Sharpe diario en el entrenamiento (días anteriores
al pliegue menos 1 día). Métricas fuera de muestra (OOF) = días de prueba concatenados.

Regla mecánica de candidatas (fijada aquí, antes de ver el resultado walk-forward):
  OOF Sharpe ≥ 0,5  ∧  OOF total neto > 0  ∧  ≥ 4/6 trimestres OOF con total > 0.
Parámetros finales = mayor Sharpe en todo DEV dentro de la familia.

Uso: uv run python experiments/exp_0008_futures_discovery.py
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import numpy as np
import polars as pl

from oracle.futures.backtest import Costs, StopRule, block_bootstrap_ci, metrics, run
from oracle.futures.strategies import Bars, all_specs
from oracle.lab.cv import EMBARGO_S, FOLDS
from oracle.storage.datasets import code_version
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "experiments" / "results" / "EXP-0008_inputs.json"
OUT = ROOT / "experiments" / "results" / "EXP-0008_discovery.json"
DEV_END = int(datetime(2024, 1, 1, tzinfo=UTC).timestamp())
ASSETS = ("ETHUSDT_PERP", "BTCUSDT_PERP")


def load_market(
    ws: Workspace,
    asset: str,
    lo: int,
    hi: int,
    inputs: dict[str, Any],
    *,
    allow: tuple[str, ...] = (),
    reason: str | None = None,
) -> tuple[Bars, np.ndarray, np.ndarray]:
    mode: Literal["allow", "exclude"] = "allow" if allow else "exclude"
    k = ws.datasets.load(
        inputs["datasets"][f"{asset}|klines_monthly"]["dataset_id"],
        holdout=mode,
        allow_windows=allow,
        reason=reason,
        purpose="research",
    )
    f = ws.datasets.load(
        inputs["datasets"][f"{asset}|fundingRate_monthly"]["dataset_id"],
        holdout=mode,
        allow_windows=allow,
        reason=reason,
        purpose="research",
    )
    t = k.get_column("ts_open").dt.epoch("s").to_numpy().astype(np.int64)
    m = (t >= lo) & (t < hi)
    k = k.filter(pl.Series(m))
    b = Bars(
        k.get_column("ts_open").dt.epoch("s").to_numpy().astype(np.int64),
        k.get_column("open").to_numpy().astype(float),
        k.get_column("high").to_numpy().astype(float),
        k.get_column("low").to_numpy().astype(float),
        k.get_column("close").to_numpy().astype(float),
    )
    ft = (f.get_column("ts").dt.epoch("s").to_numpy().astype(np.int64) // 3600) * 3600
    fr = f.get_column("funding_rate").to_numpy().astype(float)
    fm = (ft >= lo) & (ft < hi)
    return b, ft[fm], fr[fm]


def daily(pnl: np.ndarray, t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    day = t // 86_400
    u, inv = np.unique(day, return_inverse=True)
    return u, np.bincount(inv, weights=pnl)


def sharpe(x: np.ndarray) -> float:
    return float(x.mean() / x.std(ddof=1) * np.sqrt(365)) if x.size > 2 and x.std() > 0 else -9.0


def main() -> None:
    ws = Workspace.open(ROOT)
    inputs = json.loads(INPUTS.read_text())
    costs, stop = Costs(), StopRule()
    specs = all_specs()
    families = sorted({s.family for s in specs})
    out: dict[str, Any] = {
        "code_version": code_version(ROOT),
        "costs": costs.__dict__,
        "stop": stop.__dict__,
        "n_configs": len(specs),
        "assets": {},
    }
    candidates = []
    for asset in ASSETS:
        b, ft, fr = load_market(ws, asset, 0, DEV_END, inputs)
        per_cfg: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        full: dict[str, Any] = {}
        for s in specs:
            res = run(b, s.side(b), ft, fr, costs=costs, stop=stop)
            per_cfg[s.key] = daily(res.pnl, b.t)
            full[s.key] = metrics(res, b.t)
        a_out: dict[str, Any] = {"full_dev_in_sample": full, "wfo": {}}
        for fam in families:
            group = [s for s in specs if s.family == fam]
            oof_days, oof_pnl, chosen, q_tot = [], [], [], []
            for fold in FOLDS:
                lim = (fold.test_start - EMBARGO_S) // 86_400
                best, best_sh = None, -1e9
                for s in group:
                    u, d = per_cfg[s.key]
                    sh = sharpe(d[u < lim])
                    if sh > best_sh:
                        best, best_sh = s, sh
                assert best is not None
                chosen.append(best.key)
                u, d = per_cfg[best.key]
                m = (u >= fold.test_start // 86_400) & (u < fold.test_end // 86_400)
                oof_days.append(u[m])
                oof_pnl.append(d[m])
                q_tot.append(float(d[m].sum()))
            od = np.concatenate(oof_pnl)
            ci = block_bootstrap_ci(od)
            eq = np.cumsum(od)
            mdd = float(
                (
                    np.maximum.accumulate(np.concatenate([[0.0], eq])) - np.concatenate([[0.0], eq])
                ).max()
            )
            oof_total, oof_sh = float(od.sum()), sharpe(od)
            res_f: dict[str, Any] = {
                "chosen_by_fold": chosen,
                "oof_total": oof_total,
                "oof_sharpe": oof_sh,
                "oof_mean_daily_ci95": ci,
                "oof_max_drawdown": mdd,
                "quarter_totals": q_tot,
            }
            ok = oof_sh >= 0.5 and oof_total > 0 and sum(q > 0 for q in q_tot) >= 4
            res_f["candidate"] = bool(ok)
            if ok:
                final = max(group, key=lambda s: sharpe(per_cfg[s.key][1]))
                res_f["final_config"] = final.key
                candidates.append(
                    {
                        "asset": asset,
                        "family": fam,
                        "spec": final.key,
                        "params": final.params,
                        "dev_oof": res_f,
                        "dev_full": full[final.key],
                    }
                )
            a_out["wfo"][fam] = res_f
            print(
                asset,
                fam,
                f"OOF total {oof_total:+.3f} sharpe {oof_sh:+.2f} q+ {sum(q > 0 for q in q_tot)}/6 cand={ok}",
                flush=True,
            )
        out["assets"][asset] = a_out
    out["candidates"] = candidates
    out["rule"] = (
        "OOF Sharpe >= 0.5 & OOF total > 0 & >= 4/6 trimestres positivos; final = mayor Sharpe en todo DEV"
    )
    OUT.write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    print("candidatas:", [(c["asset"], c["spec"]) for c in candidates])


if __name__ == "__main__":
    main()

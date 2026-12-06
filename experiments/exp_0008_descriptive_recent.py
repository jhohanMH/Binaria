"""EXP-0008 — Descriptivo (NO decide nada): configuración de monitorización TSMOM en 2024 y 2025-01..02-18.

La familia TSMOM NO superó la regla walk-forward en DEV, así que no avanza. Esto solo informa del
comportamiento reciente de la configuración elegida por el procedimiento (máximo Sharpe en todo
DEV) para el seguimiento en demo; no se usa para seleccionar ni para habilitar nada.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exp_0008_futures_discovery as D  # noqa: N812

from oracle.futures.backtest import Costs, StopRule, block_bootstrap_ci, metrics, run
from oracle.futures.strategies import Spec
from oracle.workspace import Workspace

ROOT = D.ROOT
OUT = ROOT / "experiments" / "results" / "EXP-0008_descriptive_recent.json"
CFG = {
    "ETHUSDT_PERP": Spec("TSMOM", {"L": 72.0, "H": 24.0, "z0": 0.0}),
    "BTCUSDT_PERP": Spec("TSMOM", {"L": 72.0, "H": 24.0, "z0": 0.5}),
}


def ep(s: str) -> int:
    return int(datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp())


def main() -> None:
    ws = Workspace.open(ROOT)
    inputs = json.loads(D.INPUTS.read_text())
    out = {}
    for asset, spec in CFG.items():
        # Solo datos fuera de ventanas protegidas (holdout="exclude"): ni sandbox ni reserva 2025.
        b, ft, fr = D.load_market(ws, asset, ep("2023-11-01"), ep("2025-02-19"), inputs)
        r = run(b, spec.side(b), ft, fr, costs=Costs(), stop=StopRule())
        for name, lo, hi in (
            ("2024", ep("2024-01-08"), ep("2025-01-01")),
            ("2025-01-01..02-18", ep("2025-01-01"), ep("2025-02-19")),
        ):
            mask = (b.t >= lo) & (b.t < hi)
            m = metrics(r, b.t, mask)
            day = b.t[mask] // 86_400
            _, inv = np.unique(day, return_inverse=True)
            m["mean_daily_ci95_block7"] = block_bootstrap_ci(np.bincount(inv, weights=r.pnl[mask]))
            out[f"{asset}|{spec.key}|{name}"] = m
            print(
                asset,
                spec.key,
                name,
                {
                    k: (round(v, 4) if isinstance(v, float) else v)
                    for k, v in m.items()
                    if k
                    in (
                        "total_net",
                        "sharpe_daily_ann",
                        "trades",
                        "win_rate",
                        "mean_trade_net_bps",
                        "max_drawdown",
                        "mean_daily_ci95_block7",
                    )
                },
                flush=True,
            )
    OUT.write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    main()

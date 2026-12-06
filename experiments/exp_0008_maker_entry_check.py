"""EXP-0008 — C20/C25 como futuros con ENTRADA MAKER y SALIDA a mercado a los 15 min.

Llenado conservador: la orden límite solo cuenta como ejecutada si el precio cruza el límite en al
menos 1 tick. Costes VIP0: maker 2 pb + taker 5 pb + deslizamiento de salida 1 pb = 8 pb. Velas spot
de 1 min como aproximación. Mide además la selección adversa (ventaja de las no ejecutadas).
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exp_0005_discovery as X  # noqa: N812
import exp_0006_screening as S  # noqa: N812
import exp_0007_confirmation as C  # noqa: N812

from oracle.lab import features as F  # noqa: N812
from oracle.lab.evaluate import select
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parent.parent
spec = json.loads((ROOT / "experiments/candidates/EXP-0006_candidates.json").read_text())
ws = Workspace.open(ROOT)
inputs = json.loads((ROOT / "experiments/results/EXP-0007_inputs.json").read_text())
sets = {
    "DEV": (X.load(ws), (X.FOLDS[0].test_start, S._ep("2024-01-01"))),
    "2024": (S.load_frames(ws, spec), S.PERIODS["VALIDATION"]),
    "2025R": (C.frames(ws, inputs, spec), C.RESERVE),
}
TICK = {"ETHUSDT": 0.01, "BTCUSDT": 0.10}
out: dict[str, dict[str, float | int]] = {}
for cid in ("C20", "C25"):
    c = spec["candidates"][int(cid[1:]) - 1]
    a, h = c["asset"], int(c["horizon"])
    for pname, (fs, (lo, hi)) in sets.items():
        f = fs[a]
        m = X.market(f)
        cols = F.feature_columns(f)
        xm = f.select(cols).to_numpy().astype(np.float32)
        xm = np.column_stack([xm, np.full(xm.shape[0], float(X.ASSETS.index(a)), dtype=np.float32)])
        d, _ = C.direction(c, f, xm, spec, [*cols, "asset_eth"])
        d = np.where((m.signal_ts >= lo) & (m.signal_ts < hi), d, 0).astype(np.int8)
        i = select(d, m, h)
        minute = (f.get_column("ts_open").dt.epoch("s") // 60).to_numpy()
        o = f.get_column("open").to_numpy()
        cl = f.get_column("close").to_numpy()
        hi_ = f.get_column("high").to_numpy()
        lo_ = f.get_column("low").to_numpy()
        k = h // 60
        ie = np.searchsorted(minute, minute[i] + 1)
        ix = np.searchsorted(minute, minute[i] + k)
        ok = (ie < minute.size) & (ix < minute.size)
        ie, ix, ii = ie[ok], ix[ok], i[ok]
        ok2 = (minute[ie] == minute[ii] + 1) & (minute[ix] == minute[ii] + k)
        ie, ix, ii = ie[ok2], ix[ok2], ii[ok2]
        side = d[ii].astype(float)
        limit = cl[ii]
        filled = np.where(side > 0, lo_[ie] <= limit - TICK[a], hi_[ie] >= limit + TICK[a])
        r_mk = side * np.log(cl[ix] / limit) * 1e4
        r_tk = side * np.log(cl[ix] / o[ie]) * 1e4
        nf = int(filled.sum())
        out[f"{cid}|{pname}"] = {
            "signals": int(ii.size),
            "filled": nf,
            "fill_rate": round(nf / ii.size, 4),
            "maker_gross_bps_filled": round(float(r_mk[filled].mean()), 2),
            "maker_net_bps_filled_8bps": round(float(r_mk[filled].mean() - 8), 2),
            "unfilled_gross_bps_taker_ref": round(float(r_tk[~filled].mean()), 2),
            "taker_gross_bps": round(float(r_tk.mean()), 2),
            "taker_net_bps_11bps": round(float(r_tk.mean() - 11), 2),
        }
        print(
            cid,
            a,
            pname,
            f"señales={ii.size} llenadas={nf} ({nf / ii.size:.0%}) | bruto maker|llenada={r_mk[filled].mean():+.2f} pb neto(8pb)={r_mk[filled].mean() - 8:+.2f} | bruto no llenadas (perdidas)={r_tk[~filled].mean():+.2f} | taker bruto={r_tk.mean():+.2f} neto(11pb)={r_tk.mean() - 11:+.2f}",
            flush=True,
        )
(ROOT / "experiments/results/EXP-0008_maker_entry_check.json").write_text(
    json.dumps(out, indent=1) + "\n", encoding="utf-8"
)

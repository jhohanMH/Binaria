"""EXP-0008 — Señales binarias confirmadas (C12, C13, C20, C25) evaluadas como FUTUROS.

Ventaja BRUTA por operación (pb) de cada candidata y periodo (DEV, 2024, reserva 2025) con los mismos
datos, variables y selección que EXP-0005/0006/0007 (sin ajustar nada): ¿cubre el coste de ida y
vuelta de un perpetuo (7–11 pb)? Resultado en ``results/EXP-0008_binary_signals_gross_edge.json``.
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
out = {}
for cid in ("C12", "C13", "C20", "C25"):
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
        k = h // 60
        ie = np.searchsorted(minute, minute[i] + 1)
        ix = np.searchsorted(minute, minute[i] + k)
        ok = (ie < minute.size) & (ix < minute.size)
        ie, ix, ii = ie[ok], ix[ok], i[ok]
        ok2 = (minute[ie] == minute[ii] + 1) & (minute[ix] == minute[ii] + k)
        r = np.log(cl[ix[ok2]] / o[ie[ok2]]) * 1e4 * d[ii[ok2]]
        days = np.unique(m.day[ii[ok2]]).size
        out[f"{cid}|{pname}"] = dict(
            n=int(r.size),
            per_day=round(r.size / max(days, 1), 2),
            mean_bps=round(float(r.mean()), 2),
            median_bps=round(float(np.median(r)), 2),
            hit=round(float((r > 0).mean()), 4),
            p10=round(float(np.quantile(r, 0.1)), 1),
            p90=round(float(np.quantile(r, 0.9)), 1),
            net_taker10=round(float(r.mean() - 10), 2),
            net_mixed7=round(float(r.mean() - 7), 2),
        )
        print(cid, a, h, pname, out[f"{cid}|{pname}"], flush=True)
(ROOT / "experiments/results/EXP-0008_binary_signals_gross_edge.json").write_text(
    json.dumps(out, indent=1) + "\n", encoding="utf-8"
)

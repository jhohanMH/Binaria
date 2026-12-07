"""M008 — Control de calidad de datos (no de rendimiento): base perpetuo/spot por par en el panel
de desarrollo. Escribe experiments/results/M008_basis_quality.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m007_common as cm
import m008_screen as s8


def main() -> None:
    syms = [s for s in cm.universe() if not s.startswith("1000")]
    mp = s8.load_hedged(syms, cm.DEV_START, cm.SEL_END)
    out = {}
    for i_s, i_p, s in mp.meta["pairs"]:
        both = np.isfinite(mp.c[:, i_s]) & np.isfinite(mp.c[:, i_p])
        b = np.abs(mp.c[both, i_p] / mp.c[both, i_s] - 1)
        out[s] = {
            "hours_both": int(both.sum()),
            "median_abs_bps": float(np.median(b) * 1e4) if b.size else None,
            "p99_abs_bps": float(np.quantile(b, 0.99) * 1e4) if b.size else None,
            "max_abs": float(b.max()) if b.size else None,
            "share_gt_5pct": float((b > 0.05).mean()) if b.size else None,
        }
        print(s, out[s])
    print("pares", len(out), "datasets", len(mp.meta["datasets"]))
    path = cm.RES / "M008_basis_quality.json"
    path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

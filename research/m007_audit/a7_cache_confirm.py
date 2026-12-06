"""A7 — Caché de variantes sin huella de código/costes/ventana; búsqueda de familias de la adenda
en m007_confirm; cobertura de las huellas SHA-256 del congelamiento."""

from __future__ import annotations

import ast
import shutil
from pathlib import Path

import numpy as np
from common import ROOT, synth, ts

import m007_common as cm
import m007_screen as scr
import oracle.futures.multi_families_extra as extra
from oracle.futures.multi import PortfolioCosts
from oracle.futures.multi_families import MFamily, family

tmp = Path(__file__).parent / "_tmp_cache"
cm.CACHE = tmp
try:
    mp = synth((ts("2022-06-01") - ts("2022-01-01")) // 3600, 12, seed=2)
    mp.meta = {"start": "2022-01-01", "end": "2022-06-01"}
    fam = family("M7_XS_REV")
    x1, d1, s1 = scr.run_variant(mp, fam, {"L": 24.0, "q": 0.2}, 24, "2022-01-01", "2022-06-01")
    scr.COSTS = PortfolioCosts(fee=0.0, slippage=0.0)
    x2, d2, s2 = scr.run_variant(mp, fam, {"L": 24.0, "q": 0.2}, 24, "2022-03-01", "2022-04-01")
    print(f"A7.1 otra ventana [03-01,04-01) y costes 0 → devuelve la serie en caché: días {d2.size}"
          f" (esperados 31), fees {s2['fees_total']:.4f} (esperado 0) → caché obsoleta: {np.array_equal(x1, x2)}")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
# familia de la adenda: el cribado la ve, la confirmación no
dummy = MFamily("M7_EXTRA_TEST", "prueba", family("M7_XS_REV").fn, {"L": (24,), "q": (0.2,)}, (24,))
extra.EXTRA.append(dummy)
print("A7.2 m007_screen.families() incluye la adenda:", any(f.name == "M7_EXTRA_TEST" for f in scr.families()))
try:
    family("M7_EXTRA_TEST")
    print("A7.2 multi_families.family() la encuentra")
except KeyError:
    print("A7.2 multi_families.family('M7_EXTRA_TEST') → KeyError (m007_confirm.py usaría esta función"
          " DESPUÉS de ingerir y abrir la confirmación)")
# huellas del congelamiento frente a los módulos que realmente ejecuta la confirmación
src = (ROOT / "experiments" / "m007_confirm.py").read_text()
code = ast.literal_eval(src.split("CODE = ", 1)[1].split("\n]", 1)[0] + "\n]")
used = ["src/oracle/futures/lab.py", "src/oracle/futures/multi_families_extra.py",
        "experiments/m007_common.py", "experiments/m007_data.py"]
print("A7.3 con huella:", code, "\nA7.3 usados SIN huella:", [u for u in used if u not in code])

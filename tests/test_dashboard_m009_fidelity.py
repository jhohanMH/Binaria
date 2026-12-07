"""M009: las variables z15/z5 y la ventana válida del panel (JS) coinciden con
src/oracle/lab/features.py sobre las mismas velas sintéticas."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from oracle.lab import features as F  # noqa: N812

PAGE = Path(__file__).resolve().parents[1] / "dashboard" / "m009" / "index.html"


def _js_funcs() -> str:
    src = PAGE.read_text(encoding="utf-8")
    out = []
    for name in ("zAt", "okWindow"):
        m = re.search(rf"function {name}\(.*?\n", src)
        assert m, name
        out.append(m.group(0))
    return "".join(out)


@pytest.mark.skipif(shutil.which("node") is None, reason="sin node")
def test_panel_z_matches_python(tmp_path: Path) -> None:
    rng = np.random.default_rng(7)
    n = 700
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    c = 3000 * np.exp(np.cumsum(0.001 * rng.standard_normal(n)))
    o = np.r_[c[0], c[:-1]]
    ts = [t0 + timedelta(minutes=i) for i in range(n)]
    df = pl.DataFrame(
        {
            "ts_open": pl.Series(ts, dtype=pl.Datetime("us", "UTC")),
            "open": o,
            "high": np.maximum(o, c) * 1.0005,
            "low": np.minimum(o, c) * 0.9995,
            "close": c,
            "volume_base": np.full(n, 10.0),
            "volume_quote": 10.0 * c,
            "n_trades": np.full(n, 50, dtype=np.int64),
            "taker_buy_base": np.full(n, 5.0),
            "taker_buy_quote": 5.0 * c,
        }
    )
    f = F.build(df, df)
    py15 = f.get_column("z_r15").to_numpy()
    py5 = f.get_column("z_r5").to_numpy()
    ok = f.get_column("feat_ok").to_numpy()
    k = [
        {"o_t": int(x.timestamp() * 1000), "c": float(y), "n": 50}
        for x, y in zip(ts, c, strict=True)
    ]
    js = _js_funcs() + (
        f"const k={json.dumps(k)};const out=[];"
        "for(let t=0;t<k.length;t++){out.push(okWindow(k,t)?[zAt(k,t,15),zAt(k,t,5)]:null)}"
        "console.log(JSON.stringify(out));"
    )
    (tmp_path / "t.js").write_text(js)
    res = json.loads(
        subprocess.run(
            ["node", str(tmp_path / "t.js")], capture_output=True, text=True, check=True
        ).stdout
    )
    checked = 0
    for t, r in enumerate(res):
        if r is None:
            continue
        assert ok[t], t  # el panel nunca opera donde Python no tiene ventana válida
        assert r[0] == pytest.approx(py15[t], rel=1e-9, abs=1e-9)
        assert r[1] == pytest.approx(py5[t], rel=1e-9, abs=1e-9)
        checked += 1
    assert checked > 300

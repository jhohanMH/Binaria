"""Candidatas explícitas por familia de mecanismo (reglas sin aprendizaje).

Cada regla da una dirección por decisión: +1 CALL, −1 PUT, 0 abstención, solo con variables
causales de ``oracle.lab.features`` y en filas válidas (``feat_ok``). Las rejillas de
parámetros se fijaron ANTES de ver resultados del descubrimiento (docs/research/RESEARCH_PROGRAM.md)
y toda configuración evaluada se anota en el registro de ensayos.

Familias (RESEARCH_PROGRAM §6):
- B: reversión de movimientos normalizados y de la desviación frente al VWAP.
- E: reversión condicionada a volatilidad alta.
- M: flujo tomador × precio × volumen.
- C: falsas rupturas (fade) y rupturas (continuación).
- D: compresión → expansión (continuación o fade).
- F: agotamiento de velocidad e impulso.
- L: estacionalidad (marcas de 15 y 60 min).
- X: cruce BTC↔ETH (adelanto y retardo; convergencia).
- G: secuencias (rachas).
- A: momentum largo (continuación).
"""

from __future__ import annotations

import itertools
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import polars as pl

Builder = Callable[[dict[str, float]], tuple[pl.Expr, pl.Expr]]  # → (condición CALL, condición PUT)


@dataclass(frozen=True)
class Rule:
    family: str
    name: str
    params: dict[str, float]
    builder: Builder

    @property
    def key(self) -> str:
        return f"{self.name}[" + ",".join(f"{k}={v:g}" for k, v in self.params.items()) + "]"

    def direction(self, f: pl.DataFrame) -> np.ndarray:
        call, put = self.builder(self.params)
        ok = pl.col("feat_ok")
        expr = (
            pl.when(ok & call & ~put)
            .then(1)
            .when(ok & put & ~call)
            .then(-1)
            .otherwise(0)
            .fill_null(0)
        )
        return f.select(expr.cast(pl.Int8).alias("d")).get_column("d").to_numpy()


def col(name: str) -> pl.Expr:
    return pl.col(name)


# ------------------------------------------------------------------------------ constructores
def rev_z(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    z = col(f"z_r{int(p['k'])}")
    return z <= -p["theta"], z >= p["theta"]


def rev_vwap(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    x = col("vwap_dev60")
    return x <= -p["theta"], x >= p["theta"]


def rev_z_hivol(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    call, put = rev_z(p)
    hv = col("vol_pct30d").is_finite() & (col("vol_pct30d") >= p["q"])
    return call & hv, put & hv


def rev_flow(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    """Movimiento impulsado por flujo tomador en su misma dirección → reversión."""
    z, fl = col("z_r5"), col("tbs5")
    return (z <= -p["theta"]) & (fl <= -p["phi"]), (z >= p["theta"]) & (fl >= p["phi"])


def rev_noflow(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    """Movimiento SIN flujo que lo respalde (flujo neutro o contrario) → reversión."""
    z, fl = col("z_r5"), col("tbs5")
    return (z <= -p["theta"]) & (fl >= -p["phi"]), (z >= p["theta"]) & (fl <= p["phi"])


def flow_cont(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    fl, z = col("tbs15"), col("z_r15")
    return (fl >= p["phi"]) & (z > 0), (fl <= -p["phi"]) & (z < 0)


def vol_spike_rev(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    v, z = col("lv_rel5"), col("z_r5")
    return (v >= p["nu"]) & (z <= -p["theta"]), (v >= p["nu"]) & (z >= p["theta"])


def false_break(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    call = (col("fb_ex_lo") <= -p["eps"]) & (col("fb_back_lo") >= p["beta"])
    put = (col("fb_ex_hi") >= p["eps"]) & (col("fb_back_hi") <= -p["beta"])
    return call, put


def breakout_cont(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    v = col("lv_rel1") >= p["nu"]
    return (col("brk_hi60") >= p["eps"]) & v, (col("brk_lo60") <= -p["eps"]) & v


def squeeze_break(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    sq = col("v_15_240") <= -p["kappa"]
    return sq & (col("z_r1") >= p["theta"]), sq & (col("z_r1") <= -p["theta"])


def squeeze_fade(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    call, put = squeeze_break(p)
    return put, call


def exhaust(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    z, a = col("z_r10"), col("acc1")
    return (z <= -p["theta"]) & (a >= p["alpha"]), (z >= p["theta"]) & (a <= -p["alpha"])


def impulse_cont(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    z, a = col("z_r5"), col("acc5")
    return (z >= p["theta"]) & (a >= p["alpha"]), (z <= -p["theta"]) & (a <= -p["alpha"])


def quarter_rev(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    m = col("s_m15") > 0
    return m & (col("z_r5") <= -p["theta"]), m & (col("z_r5") >= p["theta"])


def hour_rev(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    m = col("s_m60") > 0
    return m & (col("z_r15") <= -p["theta"]), m & (col("z_r15") >= p["theta"])


def leadlag(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    x, s = col("x_z_r1"), col("z_r1")
    t = p["theta"]
    return (x >= t) & (s < t / 2), (x <= -t) & (s > -t / 2)


def rel_rev(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    r = col("x_rel15")
    return r <= -p["theta"], r >= p["theta"]


def run_rev(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    u = col("updown15")
    return u <= -p["theta"], u >= p["theta"]


def mom_long(p: dict[str, float]) -> tuple[pl.Expr, pl.Expr]:
    z = col("z_r60")
    return z >= p["theta"], z <= -p["theta"]


# ---------------------------------------------------------------------------- rejillas fijas
GRIDS: dict[str, tuple[str, Builder, dict[str, tuple[float, ...]]]] = {
    "REV_Z": ("B", rev_z, {"k": (5, 15), "theta": (2.0, 2.5, 3.0, 4.0)}),
    "REV_VWAP": ("B", rev_vwap, {"theta": (2.0, 3.0, 4.0, 5.0)}),
    "REV_Z_HIVOL": ("E", rev_z_hivol, {"k": (5, 15), "theta": (2.0, 3.0), "q": (80.0, 95.0)}),
    "REV_FLOW": ("M", rev_flow, {"theta": (1.5, 2.5), "phi": (0.05, 0.10, 0.15)}),
    "REV_NOFLOW": ("M", rev_noflow, {"theta": (1.5, 2.5), "phi": (0.0, 0.05)}),
    "FLOW_CONT": ("M", flow_cont, {"phi": (0.05, 0.10, 0.15)}),
    "VOL_SPIKE_REV": ("M", vol_spike_rev, {"nu": (1.0, 1.5), "theta": (1.5, 2.5)}),
    "FALSE_BREAK": ("C", false_break, {"eps": (0.5, 1.0), "beta": (0.0, 0.5)}),
    "BREAKOUT_CONT": ("C", breakout_cont, {"eps": (0.5, 1.0), "nu": (0.5, 1.0)}),
    "SQUEEZE_BREAK": ("D", squeeze_break, {"kappa": (0.3, 0.5), "theta": (2.0, 3.0)}),
    "SQUEEZE_FADE": ("D", squeeze_fade, {"kappa": (0.3, 0.5), "theta": (2.0, 3.0)}),
    "EXHAUST": ("F", exhaust, {"theta": (2.0, 3.0), "alpha": (0.5, 1.0)}),
    "IMPULSE_CONT": ("F", impulse_cont, {"theta": (1.5, 2.5), "alpha": (0.5, 1.0)}),
    "QUARTER_REV": ("L", quarter_rev, {"theta": (1.0, 1.5, 2.0)}),
    "HOUR_REV": ("L", hour_rev, {"theta": (1.0, 2.0)}),
    "LEADLAG": ("X", leadlag, {"theta": (1.5, 2.5)}),
    "REL_REV": ("X", rel_rev, {"theta": (1.5, 2.5, 3.5)}),
    "RUN_REV": ("G", run_rev, {"theta": (7.0, 9.0, 11.0)}),
    "MOM_LONG": ("A", mom_long, {"theta": (1.5, 2.5)}),
}


def all_rules() -> list[Rule]:
    out: list[Rule] = []
    for name, (fam, b, grid) in GRIDS.items():
        keys = list(grid)
        for vals in itertools.product(*(grid[k] for k in keys)):
            out.append(Rule(fam, name, dict(zip(keys, (float(v) for v in vals), strict=True)), b))
    return out

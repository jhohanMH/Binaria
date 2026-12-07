"""Carry cubierto spot–perpetuo (Misión 008).

Operación económica: LARGO spot (sin apalancamiento) y CORTO del perpetuo USDⓈ-M del MISMO activo
(1×, margen aislado) por la misma cantidad. El precio se compensa; se cobra el funding que pagan los
largos del perpetuo (si es positivo) y se asume el riesgo de base (perpetuo − spot) y de funding.

Panel cubierto: un ``MultiPanel`` con dos columnas por activo, ``SYM:SPOT`` y ``SYM:PERP``; el
funding solo existe en la columna PERP. ``meta["pairs"]`` = [(i_spot, i_perp, símbolo)] y
``meta["fee"]`` = comisión por columna (spot 0,10 %, perpetuo 0,05 %, taker VIP 0).
Pesos: cada cobertura activa recibe +a en spot y −a en perpetuo, con a = 0,5 / K (K coberturas
como máximo): bruto ≤ 1 = efectivo para el spot + margen del perpetuo a 1×.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from oracle.futures.lab import HOUR, Panel
from oracle.futures.multi import MultiPanel, from_panels
from oracle.futures.multi_families import MFamily, age_ok, funding_sum, premium_mean

SPOT_FEE, PERP_FEE = 0.001, 0.0005


def spot_panel(asset: str, bars: Any) -> Panel:
    """Panel de un activo spot (sin funding) sobre la misma rejilla horaria completa que
    ``build_panel`` (las horas ausentes quedan en NaN). ``bars``: DataFrame ``real_bars`` de 1 h."""
    bt = np.asarray(bars.get_column("ts_open").dt.epoch("s").to_numpy(), dtype=np.int64)
    grid = np.arange(bt.min(), bt.max() + HOUR, HOUR, dtype=np.int64)
    idx = np.searchsorted(grid, bt)
    ok = (idx < grid.size) & (grid[np.minimum(idx, grid.size - 1)] == bt)

    def put(col: str) -> np.ndarray:
        out = np.full(grid.size, np.nan)
        out[idx[ok]] = np.asarray(bars.get_column(col).to_numpy(), dtype=float)[ok]
        return out

    return Panel(
        asset,
        grid,
        put("open"),
        put("high"),
        put("low"),
        put("close"),
        put("volume_base"),
        put("taker_buy_base"),
        put("n_trades"),
        np.full(grid.size, np.nan),
        {},
    )


def hedged_panel(
    perp: dict[str, Panel], spot: dict[str, Panel], start: int | None = None, end: int | None = None
) -> MultiPanel:
    """Une perpetuo y spot de los símbolos presentes en ambos (columnas emparejadas)."""
    syms = sorted(set(perp) & set(spot))
    panels: dict[str, Panel] = {}
    for s in syms:
        panels[f"{s}:PERP"] = perp[s]
        panels[f"{s}:SPOT"] = spot[s]
    mp = from_panels(panels, start=start, end=end)
    idx = {name: j for j, name in enumerate(mp.symbols)}
    pairs = [(idx[f"{s}:SPOT"], idx[f"{s}:PERP"], s) for s in syms]
    fee = np.array([SPOT_FEE if n.endswith(":SPOT") else PERP_FEE for n in mp.symbols])
    mp.meta = {"pairs": pairs, "fee": fee}
    return mp


def _pairs(mp: MultiPanel) -> list[tuple[int, int, str]]:
    pairs: list[tuple[int, int, str]] = mp.meta["pairs"]
    return pairs


MAX_BASIS = 0.05  # |perpetuo/spot − 1| máximo para abrir o mantener una cobertura


def _eligible(mp: MultiPanel, dec: np.ndarray) -> np.ndarray:
    """(K, P): hay precio spot y perpetuo en la vela de decisión, funding conocido, ≥ 30 días y
    las dos patas cotizan el mismo activo (|perpetuo/spot − 1| ≤ 5 %: protege de símbolos
    reutilizados por otro token y de dislocaciones extremas)."""
    ok_age = age_ok(mp)
    out = np.zeros((dec.size, len(_pairs(mp))), dtype=bool)
    for p, (i_s, i_p, _s) in enumerate(_pairs(mp)):
        cs, cp = mp.c[dec, i_s], mp.c[dec, i_p]
        with np.errstate(invalid="ignore", divide="ignore"):
            same = np.abs(cp / cs - 1.0) <= MAX_BASIS
        out[:, p] = (
            np.isfinite(cs)
            & np.isfinite(cp)
            & same
            & np.isfinite(mp.fund_rate[dec, i_p])
            & ok_age[dec, i_p]
        )
    return out


def hedge_spells(mp: MultiPanel, dec: np.ndarray, w: np.ndarray) -> dict[str, Any]:
    """Diagnóstico de riesgo de la pata corta (1×, margen aislado): para cada tramo continuo con
    cobertura activa, máximo del perpetuo (máximos horarios) sobre su cierre de entrada. Un corto
    a 1× se liquida hacia +90-99 %; se cuentan los tramos que superan +50 % y +80 %."""
    runups: list[float] = []
    for i_s, i_p, _s in _pairs(mp):
        del i_s
        on = w[:, i_p] < 0
        k = 0
        while k < dec.size:
            if not on[k]:
                k += 1
                continue
            j = k
            while j + 1 < dec.size and on[j + 1]:
                j += 1
            a = int(dec[k])
            b = int(dec[j + 1]) if j + 1 < dec.size else mp.T
            entry = mp.c[a, i_p]
            hi = mp.h[a + 1 : b + 1, i_p] if a + 1 < mp.T else np.array([])
            hi = hi[np.isfinite(hi)]
            if np.isfinite(entry) and entry > 0 and hi.size:
                runups.append(float(hi.max() / entry - 1.0))
            k = j + 1
    r = np.array(runups)
    return {
        "spells": int(r.size),
        "max_runup": float(r.max()) if r.size else None,
        "p99_runup": float(np.quantile(r, 0.99)) if r.size else None,
        "over_50pct": int((r > 0.5).sum()),
        "over_80pct": int((r > 0.8).sum()),
    }


def _hedge_weights(
    mp: MultiPanel, dec: np.ndarray, score: np.ndarray, enter: float, k_max: int
) -> np.ndarray:
    """Máquina de estados por par: entra si score ≥ enter; sigue mientras score ≥ enter/2.
    Entre los activos, los ``k_max`` de mayor score; cada pata a 0,5/k_max."""
    pairs = _pairs(mp)
    elig = _eligible(mp, dec)
    perm = mp.meta.get("score_perm")
    if perm is not None:  # placebo: cada par recibe la puntuación de otro par (mapa fijo)
        score = score[:, np.asarray(perm)]
    w = np.zeros((dec.size, mp.N))
    active = np.zeros(len(pairs), dtype=bool)
    a = 0.5 / k_max
    for i in range(dec.size):
        sc = np.where(elig[i], score[i], np.nan)
        on = np.isfinite(sc) & ((sc >= enter) | (active & (sc >= enter / 2)))
        chosen = np.zeros(len(pairs), dtype=bool)
        if on.any():
            order = np.argsort(-np.where(on, sc, -np.inf), kind="stable")
            chosen[order[: min(k_max, int(on.sum()))]] = True
        active = chosen
        for p in np.flatnonzero(chosen):
            i_s, i_p, _s = pairs[p]
            w[i, i_s] = a
            w[i, i_p] = -a
    return w


def carry_score(mp: MultiPanel, dec: np.ndarray, h: int) -> np.ndarray:
    """Funding liquidado de las últimas ``h`` horas, anualizado (positivo = cobran los cortos)."""
    fs = funding_sum(mp, h) * (8760.0 / h)
    return np.stack([fs[dec, i_p] for _s, i_p, _n in _pairs(mp)], axis=1)


def hedged_carry(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    return _hedge_weights(mp, dec, carry_score(mp, dec, int(k["H"])), k["enter"], int(k["K"]))


def premium_conv(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    """Entra cuando el perpetuo cotiza con prima sobre su índice (perpetuo caro): converge y el
    funding suele seguir a la prima."""
    pm = premium_mean(mp, int(k["Hp"]))
    sc = np.stack([pm[dec, i_p] for _s, i_p, _n in _pairs(mp)], axis=1)
    return _hedge_weights(mp, dec, sc, k["enter"], int(k["K"]))


def always_hedged(mp: MultiPanel, dec: np.ndarray, k: dict[str, float]) -> np.ndarray:
    """Referencia: todas las coberturas elegibles a la vez, pesos iguales."""
    del k
    elig = _eligible(mp, dec)
    w = np.zeros((dec.size, mp.N))
    for i in range(dec.size):
        n = int(elig[i].sum())
        if n == 0:
            continue
        for p in np.flatnonzero(elig[i]):
            i_s, i_p, _s = _pairs(mp)[p]
            w[i, i_s] = 0.5 / n
            w[i, i_p] = -0.5 / n
    return w


CARRY_FAMILIES: list[MFamily] = [
    MFamily(
        "M8_HEDGED_CARRY",
        "Carry cubierto: spot largo + perpetuo corto en los activos con funding alto (anualizado)",
        hedged_carry,
        {"H": (24, 72, 168), "enter": (0.10, 0.20, 0.35), "K": (3, 6)},
        (8,),
    ),
    MFamily(
        "M8_PREMIUM_CONV",
        "Carry cubierto por convergencia: perpetuo con prima sobre su índice",
        premium_conv,
        {"Hp": (8, 24), "enter": (0.0005, 0.001, 0.002), "K": (3, 6)},
        (8,),
    ),
]
CARRY_BENCHMARK = MFamily(
    "B8_ALWAYS_HEDGED", "Referencia: todas las coberturas a la vez", always_hedged, {}, (8,)
)
HOURS = HOUR

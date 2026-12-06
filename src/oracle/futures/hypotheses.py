"""Hipótesis H-018 … H-028 de la Misión 006 como generadores de señal causales.

Cada familia declara su mecanismo económico, su rejilla de parámetros FIJA (escrita antes de ver
resultados) y sus horizontes. Una señal en la vela ``i`` solo usa datos conocidos al cierre
de ``i``.
Convención: +1 LARGO, −1 CORTO, 0 FUERA. Las familias que necesitan interés abierto, ratios o prima
devuelven 0 donde esos datos faltan (nunca se rellenan).
"""

from __future__ import annotations

import numpy as np

from oracle.futures.lab import (
    HOUR,
    Family,
    Panel,
    efficiency,
    lr,
    pct_rank,
    r1,
    roll_max,
    roll_mean,
    roll_min,
    roll_std,
    taker_imbalance,
    zscore,
)

MONTH = 720  # horas de la ventana de normalización (30 días)


def _side(cond_long: np.ndarray, cond_short: np.ndarray) -> np.ndarray:
    out = np.zeros(cond_long.size)
    out[np.nan_to_num(cond_long, nan=0).astype(bool)] = 1.0
    out[np.nan_to_num(cond_short, nan=0).astype(bool)] = -1.0
    return out


def _hour(p: Panel) -> np.ndarray:
    return (p.t // HOUR) % 24


# H-018 — Funding extremo (congestión): quien paga mucho funding está concentrado;
# se espera reversión.
def funding_crowd(p: Panel, k: dict[str, float]) -> np.ndarray:
    fz = zscore(p.fund_rate, MONTH * 3)  # ~90 días de liquidaciones (constante a trozos de 8 h)
    th = k["z"]
    return _side(fz <= -th, fz >= th)


# H-019 — Prima del perpetuo sobre el índice: una prima extrema tiende a cerrarse
# (el perpetuo cede).
def premium_reversion(p: Panel, k: dict[str, float]) -> np.ndarray:
    if p.premium is None:
        return np.zeros(p.size)
    pz = zscore(p.premium, 168)
    th = k["z"]
    return _side(pz <= -th, pz >= th)


# H-020 — Interés abierto y precio: desapalancamiento (OI ↓ fuerte con precio extremo) → reversión;
# dinero nuevo (OI ↑ fuerte) → continuación (modo 1) o congestión → reversión (modo 2).
def oi_price(p: Panel, k: dict[str, float]) -> np.ndarray:
    if p.oi is None:
        return np.zeros(p.size)
    w = int(k["k"])
    zo = zscore(lr(p.oi, w), MONTH)
    zp = zscore(lr(p.c, w), MONTH)
    th, mode = k["z"], int(k["mode"])
    if mode == 0:
        return _side((zo <= -th) & (zp <= -th), (zo <= -th) & (zp >= th))
    follow = (zo >= th) & (np.abs(zp) >= th)
    s = np.where(follow, np.sign(np.nan_to_num(zp)), 0.0)
    return s if mode == 1 else -s


# H-021 — Cascada de liquidaciones: vela de 1 h extrema con caída brusca del OI (cierres forzados)
# → rebote; el proveedor de liquidez cobra una prima.
def liquidation_cascade(p: Panel, k: dict[str, float]) -> np.ndarray:
    if p.oi is None:
        return np.zeros(p.size)
    ret = r1(p)
    rz = ret / roll_std(ret, MONTH)
    doi = lr(p.oi, 1)
    th, oi_th = k["z"], k["oi_drop"]
    shock = doi <= -oi_th
    return _side(shock & (rz <= -th), shock & (rz >= th))


# H-022 — Flujo agresivo (volumen tomador): desequilibrio extremo de compras/ventas a mercado.
def taker_flow(p: Panel, k: dict[str, float]) -> np.ndarray:
    z = zscore(taker_imbalance(p, int(k["k"])), MONTH)
    th = k["z"]
    s = _side(z >= th, z <= -th)
    return s if int(k["mode"]) == 1 else -s


# H-023 — Tendencia eficiente: momentum solo cuando el recorrido es limpio
# (ratio de eficiencia alto).
def efficient_trend(p: Panel, k: dict[str, float]) -> np.ndarray:
    L = int(k["L"])  # noqa: N806
    er = efficiency(p, L)
    m = lr(p.c, L)
    return _side((er >= k["er"]) & (m > 0), (er >= k["er"]) & (m < 0))


# H-024 — Compresión de volatilidad y ruptura (modo 1 sigue la ruptura; modo −1 la desvanece).
def squeeze_breakout(p: Panel, k: dict[str, float]) -> np.ndarray:
    n = int(k["N"])
    rv = roll_std(r1(p), 24)
    calm = pct_rank(rv, MONTH)
    calm_prev = np.concatenate([[np.nan], calm[:-1]])
    hi = np.concatenate([[np.nan], roll_max(p.h, n)[:-1]])
    lo = np.concatenate([[np.nan], roll_min(p.l, n)[:-1]])
    pre = calm_prev <= k["q"]
    s = _side(pre & (p.c > hi), pre & (p.c < lo))
    return s * int(k["mode"])


# H-025 — Estacionalidad intradía: lado fijo en una hora UTC concreta (la elige el walk-forward).
def seasonal_hour(p: Panel, k: dict[str, float]) -> np.ndarray:
    return np.where(_hour(p) == int(k["hour"]), float(k["side"]), 0.0)


# H-026 — Deriva alrededor de la liquidación de funding (00/08/16 UTC): quien paga cierra antes.
# Decisión al cierre de la vela que termina ``off`` horas antes de la liquidación;
# lado según la prima.
def funding_settlement(p: Panel, k: dict[str, float]) -> np.ndarray:
    close_hour = (_hour(p) + 1) % 24
    at = ((close_hour + int(k["off"])) % 8) == 0
    sgn = np.sign(np.nan_to_num(p.premium if p.premium is not None else p.fund_rate))
    return np.where(at, -sgn * int(k["mode"]), 0.0)


# H-027 — BTC como guía de ETH: si el activo de contexto se movió fuerte y el propio no, se espera
# que lo siga (solo tiene sentido para ETH con BTC de contexto).
def lead_lag(p: Panel, k: dict[str, float]) -> np.ndarray:
    if p.ref_c is None:
        return np.zeros(p.size)
    w = int(k["k"])
    zr = zscore(lr(p.ref_c, w), MONTH)
    zo = zscore(lr(p.c, w), MONTH)
    gap = zr - zo
    th = k["z"]
    return _side((zr >= th) & (gap >= th / 2), (zr <= -th) & (gap <= -th / 2))


# H-028 — Régimen de autocorrelación (ratio de varianzas): momentum si VR > 1 + δ,
# reversión si VR < 1 − δ.
def variance_ratio(p: Panel, k: dict[str, float]) -> np.ndarray:
    w = int(k["k"])
    r = r1(p)
    var1 = roll_std(r, 168) ** 2
    rk = lr(p.c, w)
    vark = roll_mean(rk**2, 168)  # media con los datos válidos (auditoría D, hallazgo 6)
    with np.errstate(invalid="ignore", divide="ignore"):
        vr = vark / (w * var1)
    d = k["d"]
    sgn = np.sign(np.nan_to_num(rk))
    return np.where(vr > 1 + d, sgn, np.where(vr < 1 - d, -sgn, 0.0)) * (np.abs(rk) > 0)


# H-030 — Momentum de series temporales en barras DIARIAS (literatura: Liu y Tsyvinski; tendencia
# en cripto a 1-4 semanas). Decisión una vez al día (cierre de las 23:00-24:00 UTC) con el
# rendimiento de L días y filtro opcional |R| ≥ z0·σ_diaria·√L.
def daily_tsmom(p: Panel, k: dict[str, float]) -> np.ndarray:
    L = int(k["L"]) * 24  # noqa: N806
    m = lr(p.c, L)
    sig_d = roll_std(lr(p.c, 24), 24 * 90)  # desviación de rendimientos de 24 h (90 días)
    with np.errstate(invalid="ignore"):
        ok = np.abs(m) >= k["z0"] * sig_d * np.sqrt(L / 24)
    at = _hour(p) == 23
    return np.where(at & ok, np.sign(np.nan_to_num(m)), 0.0)


# H-031 — Funding muy negativo (percentil inferior de 180 días) → LARGO 24-48 h (literatura:
# efecto de 24 h tras funding extremo negativo en BTCUSDT). Solo lado largo.
def funding_negative(p: Panel, k: dict[str, float]) -> np.ndarray:
    pr = pct_rank(p.fund_rate, 24 * 180)
    return np.where(pr <= k["pct"], 1.0, 0.0)


# H-032 — Ruptura de canal en DÍAS (Donchian diario, tendencia): cierre por encima del máximo de N
# días previos → LARGO; por debajo del mínimo → CORTO. Decisión una vez al día.
def daily_donchian(p: Panel, k: dict[str, float]) -> np.ndarray:
    n = int(k["N"]) * 24
    hi = np.concatenate([[np.nan], roll_max(p.h, n)[:-1]])
    lo = np.concatenate([[np.nan], roll_min(p.l, n)[:-1]])
    at = _hour(p) == 23
    return np.where(at, _side(p.c > hi, p.c < lo), 0.0)


def families() -> list[Family]:
    return [
        Family(
            "H018_FUNDING_CROWD",
            "Funding extremo = posicionamiento congestionado; reversión",
            funding_crowd,
            {"z": (1.5, 2.0, 2.5)},
            (8, 24, 48),
        ),
        Family(
            "H019_PREMIUM_REV",
            "Prima perpetuo/índice extrema se cierra",
            premium_reversion,
            {"z": (2.0, 2.5, 3.0)},
            (4, 8, 24),
        ),
        Family(
            "H020_OI_PRICE",
            "Desapalancamiento/dinero nuevo según OI y precio",
            oi_price,
            {"k": (4.0, 24.0), "z": (1.5, 2.0), "mode": (0.0, 1.0, 2.0)},
            (8, 24),
        ),
        Family(
            "H021_LIQ_CASCADE",
            "Liquidaciones forzadas → rebote (prima de liquidez)",
            liquidation_cascade,
            {"z": (3.0, 4.0), "oi_drop": (0.01, 0.02)},
            (4, 8, 24),
        ),
        Family(
            "H022_TAKER_FLOW",
            "Desequilibrio de órdenes a mercado (seguir o desvanecer)",
            taker_flow,
            {"k": (4.0, 24.0), "z": (1.5, 2.0, 2.5), "mode": (1.0, -1.0)},
            (8, 24),
        ),
        Family(
            "H023_EFFICIENT_TREND",
            "Momentum condicionado a tendencia limpia",
            efficient_trend,
            {"L": (24.0, 72.0, 168.0), "er": (0.2, 0.3, 0.4)},
            (24, 48),
        ),
        Family(
            "H024_SQUEEZE",
            "Compresión de volatilidad → expansión (o ruptura falsa)",
            squeeze_breakout,
            {"N": (24.0, 48.0), "q": (0.1, 0.2), "mode": (1.0, -1.0)},
            (8, 24),
        ),
        Family(
            "H025_SEASONAL_HOUR",
            "Estacionalidad intradía por hora UTC",
            seasonal_hour,
            {"hour": tuple(float(x) for x in range(24)), "side": (1.0, -1.0)},
            (1, 2, 4),
        ),
        Family(
            "H026_FUNDING_SETTLE",
            "Flujo de cierre/reapertura alrededor de la liquidación de funding",
            funding_settlement,
            {"off": (0.0, 1.0, 2.0), "mode": (1.0, -1.0)},
            (1, 2, 4),
        ),
        Family(
            "H027_LEAD_LAG",
            "BTC guía a ETH (ajuste retrasado)",
            lead_lag,
            {"k": (1.0, 4.0), "z": (1.5, 2.0)},
            (4, 8),
        ),
        Family(
            "H028_VARIANCE_RATIO",
            "Régimen de autocorrelación: momentum o reversión",
            variance_ratio,
            {"k": (4.0, 12.0), "d": (0.2, 0.4)},
            (8, 24),
        ),
        # Adenda del 2026-12-06, publicada antes de ejecutar el cribado (literatura, agente A).
        Family(
            "H030_DAILY_TSMOM",
            "Momentum diario de 2-8 semanas (decisión 1 vez al día)",
            daily_tsmom,
            {"L": (14.0, 28.0, 56.0), "z0": (0.0, 0.5)},
            (24, 72, 168),
        ),
        Family(
            "H031_FUNDING_NEG",
            "Funding en el percentil inferior de 180 días → largo",
            funding_negative,
            {"pct": (0.05, 0.10, 0.20)},
            (24, 48),
        ),
        Family(
            "H032_DAILY_DONCHIAN",
            "Ruptura de canal de N días (tendencia diaria)",
            daily_donchian,
            {"N": (20.0, 55.0)},
            (72, 168),
        ),
    ]


def benchmark_long(p: Panel, k: dict[str, float]) -> np.ndarray:
    return np.ones(p.size)


def benchmarks() -> list[Family]:
    return [
        Family(
            "B_ALWAYS_LONG",
            "Referencia: siempre largo (renovado cada h)",
            benchmark_long,
            {"x": (1.0,)},
            (24,),
        )
    ]

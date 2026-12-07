"""Motor multiactivo de ORACLE (Misión 007): panel alineado de N perpetuos y simulador de carteras.

Convenciones (las mismas que ``lab.py``):
- Rejilla horaria común ``t`` (apertura de cada vela, epoch s). Una decisión en la vela ``d`` usa
  solo datos hasta su CIERRE (= apertura de ``d+1``) y se ejecuta a mercado en ``o[d+1]``.
- Contrato lineal USDT-M: una posición de ``q`` unidades gana ``q·(P_salida − P_entrada)``. El
  capital ``C = 1`` es fijo (sin reinversión): todo el PnL está en fracciones del capital.
- Funding: en cada liquidación (vela cuya APERTURA es la liquidación) la posición mantenida en ese
  instante paga ``q·P·rate`` (los largos pagan si ``rate > 0``). Una posición abierta en la apertura
  de ``e`` y cerrada en la de ``x`` paga las liquidaciones en las aperturas ``e+1 … x``.
- Costes: comisión + deslizamiento sobre el nocional negociado en cada reequilibrio; stops con
  deslizamiento propio. Los activos sin precio en la vela de ejecución no se negocian en ese
  reequilibrio. Si un activo deja de cotizar (retirada), la posición se cierra a su último cierre.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
from math import erf, exp, log, sqrt
from typing import Any

import numpy as np

from oracle.futures.lab import HOUR, Panel, block_bootstrap_p, roll_mean, tstat

DAY = 86400
EULER_GAMMA = 0.5772156649015329


# ----------------------------------------------------------------------------------- panel
@dataclass
class MultiPanel:
    symbols: list[str]
    t: np.ndarray  # (T,) apertura de cada vela horaria
    o: np.ndarray  # (T, N); NaN donde falta la vela
    h: np.ndarray
    l: np.ndarray  # noqa: E741
    c: np.ndarray
    v: np.ndarray  # volumen base
    qv: np.ndarray  # volumen en USDT (aprox. c·v si la fuente no lo trae)
    tb: np.ndarray  # volumen base comprado por tomadores
    fund_rate: np.ndarray  # último funding liquidado conocido al cierre de la vela (NaN si ninguno)
    fund_at: np.ndarray  # (T, N) tasa liquidada en la APERTURA de la vela (0 si no hay liquidación)
    premium: np.ndarray | None = None  # cierre de la prima horaria (perp/índice − 1)
    meta: dict[str, Any] = field(default_factory=dict)
    fund_mask: np.ndarray | None = None  # (T, N) True en las velas cuya apertura es liquidación

    @property
    def T(self) -> int:  # noqa: N802
        return int(self.t.size)

    @property
    def N(self) -> int:  # noqa: N802
        return len(self.symbols)


def from_panels(
    panels: dict[str, Panel], start: int | None = None, end: int | None = None
) -> MultiPanel:
    """Alinea paneles de un activo (``lab.build_panel``) en una rejilla horaria común
    [start, end)."""
    syms = sorted(panels)
    lo = min(int(p.t[0]) for p in panels.values()) if start is None else start
    hi = max(int(p.t[-1]) + HOUR for p in panels.values()) if end is None else end
    t = np.arange(lo, hi, HOUR, dtype=np.int64)
    n_t, n_a = t.size, len(syms)

    def blank() -> np.ndarray:
        return np.full((n_t, n_a), np.nan)

    o, h, l_, c, v, qv, tb, fr, prem = (blank() for _ in range(9))
    fund_at = np.zeros((n_t, n_a))
    fund_mask = np.zeros((n_t, n_a), dtype=bool)
    has_prem = False
    for j, s in enumerate(syms):
        p = panels[s]
        idx = np.searchsorted(t, p.t)
        ok = (idx < n_t) & (p.t >= lo) & (p.t < hi)
        ok &= t[np.minimum(idx, n_t - 1)] == p.t
        ii, src = idx[ok], np.flatnonzero(ok)
        for dst, arr in ((o, p.o), (h, p.h), (l_, p.l), (c, p.c), (v, p.v), (tb, p.tb)):
            dst[ii, j] = arr[src]
        fr[ii, j] = p.fund_rate[src]
        qv[ii, j] = p.c[src] * p.v[src]
        if p.premium is not None:
            prem[ii, j] = p.premium[src]
            has_prem = True
        for k, r in p.fund_at.items():
            tk = int(p.t[k])
            if lo <= tk < hi:
                fund_at[(tk - lo) // HOUR, j] = r
                fund_mask[(tk - lo) // HOUR, j] = True
    return MultiPanel(
        syms, t, o, h, l_, c, v, qv, tb, fr, fund_at, prem if has_prem else None, {}, fund_mask
    )


def decision_grid(
    mp: MultiPanel, every_h: int, start: int | None = None, end: int | None = None
) -> np.ndarray:
    """Velas cuya hora de CIERRE es múltiplo de ``every_h`` horas UTC (decisiones del reequilibrio),
    con decisión dentro de [start, end) (por hora de cierre) y ejecución dentro de la rejilla."""
    close = mp.t + HOUR
    m = (close % (every_h * HOUR)) == 0
    m &= np.arange(mp.T) < mp.T - 1
    if start is not None:
        m &= close >= start
    if end is not None:
        m &= close < end
    return np.flatnonzero(m)


def atr_rel_matrix(mp: MultiPanel, w: int = 24) -> np.ndarray:
    out = np.full((mp.T, mp.N), np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        rng = (mp.h - mp.l) / mp.c
    for j in range(mp.N):
        out[:, j] = roll_mean(rng[:, j], w)
    return out


# ----------------------------------------------------------------------------------- simulación
@dataclass(frozen=True)
class PortfolioCosts:
    fee: float = 0.0005  # comisión taker por lado (VIP 0)
    slippage: float = 0.0001  # por lado
    stop_slippage: float = 0.0003


@dataclass
class PortfolioRun:
    t: np.ndarray
    price: np.ndarray  # (T,) PnL de precio por vela (fracción del capital)
    fees: np.ndarray  # (T,) costes (negativos)
    funding: np.ndarray  # (T,) funding (signo del PnL)
    turnover: np.ndarray  # (K,) nocional negociado en cada reequilibrio / capital
    gross: np.ndarray  # (K,) exposición bruta tras cada reequilibrio
    npos: np.ndarray  # (K,) posiciones abiertas tras cada reequilibrio
    stops: int = 0
    delist_closes: int = 0
    valid: np.ndarray | None = None  # (T,) hay dato de al menos un activo en la vela
    first_active: int = -1  # primera vela con posición abierta (−1 si nunca)

    @property
    def net(self) -> np.ndarray:
        return np.asarray(self.price + self.fees + self.funding)


def _marks(mp: MultiPanel) -> tuple[np.ndarray, np.ndarray]:
    """Precio de valoración en cada apertura (rellenado hacia delante) y última vela válida."""
    m = mp.o.copy()
    last = np.full(mp.N, -1, dtype=np.int64)
    for j in range(mp.N):
        ok = np.flatnonzero(np.isfinite(mp.c[:, j]))
        if ok.size:
            last[j] = ok[-1]
    # antes de cada hueco (o de la retirada) la valoración es el último cierre: la posición se
    # cierra ahí (auditoría M007, hallazgo 5) y nunca se arrastra un salto a través del hueco
    gap_next = np.isfinite(mp.c[:-1]) & ~np.isfinite(mp.o[1:])
    m[1:][gap_next] = mp.c[:-1][gap_next]
    # relleno hacia delante por columnas
    idx = np.where(np.isfinite(m), np.arange(mp.T)[:, None], 0)
    np.maximum.accumulate(idx, axis=0, out=idx)
    filled = m[idx, np.arange(mp.N)[None, :]]
    filled[~np.isfinite(filled)] = np.nan
    return filled, last


def simulate_portfolio(  # noqa: PLR0912, PLR0915, PLR0917
    mp: MultiPanel,
    dec: np.ndarray,
    weights: np.ndarray,
    costs: PortfolioCosts = PortfolioCosts(),
    stop_k: float | None = None,
    atr: np.ndarray | None = None,
    band: float = 0.25,
    tick: np.ndarray | None = None,
    fee: np.ndarray | None = None,
) -> PortfolioRun:
    """Simula una cartera con pesos objetivo ``weights[k]`` (fracciones con signo del capital)
    decididos al cierre de ``dec[k]`` y ejecutados en ``o[dec[k]+1]``. Entre reequilibrios la
    cantidad de cada activo es constante (salvo stop o retirada).

    - Exposición bruta objetivo ≤ 1 (1×): si una fila la supera, error (sin apalancamiento
      oculto).
    - ``band``: banda de no negociación; si el activo mantiene el lado y su peso actual difiere del
      objetivo menos de ``band`` × |objetivo|, no se negocia (evita microajustes y su coste).
    - ``stop_k``: stop de protección por activo a ``stop_k × ATR relativo`` (de la vela de
      decisión) desde el precio de ejecución; se fija al abrir o redimensionar la posición y se
      revisa con el máximo/mínimo de cada vela. Tras saltar, el activo queda plano hasta el
      siguiente reequilibrio.
    - ``tick``: tamaño de tick por activo (NaN si se desconoce). El deslizamiento de cada orden es
      max(``costs.slippage``, ½ tick / precio): los ticks gruesos cuestan al menos medio tick.
    - ``fee``: comisión por columna (p. ej., spot 0,10 % y perpetuo 0,05 % en una cartera
      cubierta); por defecto ``costs.fee`` para todas.
    - Huecos de datos: una posición se cierra al último cierre antes del hueco (con costes) y el
      activo queda plano hasta un reequilibrio con dato; igual en una retirada.
    """
    n_t, n_a = mp.T, mp.N
    dec = np.asarray(dec, dtype=np.int64)
    weights = np.nan_to_num(np.asarray(weights, dtype=float))
    if weights.shape != (dec.size, n_a):
        raise ValueError("weights debe tener forma (len(dec), N)")
    if dec.size and (np.any(np.diff(dec) <= 0) or dec[-1] + 1 >= n_t):
        raise ValueError("dec debe ser creciente y dejar una vela de ejecución")
    if np.any(np.abs(weights).sum(axis=1) > 1 + 1e-9):
        raise ValueError("exposición bruta objetivo > 1× (apalancamiento no permitido)")
    marks, last = _marks(mp)
    if stop_k is not None and atr is None:
        atr = atr_rel_matrix(mp)
    price = np.zeros(n_t)
    fees = np.zeros(n_t)
    fund = np.zeros(n_t)
    turnover = np.zeros(dec.size)
    gross = np.zeros(dec.size)
    npos = np.zeros(dec.size, dtype=np.int64)
    q = np.zeros(n_a)
    stop_px = np.full(n_a, np.nan)
    n_stops = n_delist = 0
    first_active = -1
    half_tick = np.zeros(n_a) if tick is None else np.nan_to_num(np.asarray(tick) / 2.0)
    fee_vec = np.full(n_a, costs.fee) if fee is None else np.asarray(fee, dtype=float)

    def slip(px_row: np.ndarray) -> np.ndarray:
        with np.errstate(invalid="ignore", divide="ignore"):
            ht = np.where(np.isfinite(px_row) & (px_row > 0), half_tick / px_row, 0.0)
        return np.asarray(np.maximum(costs.slippage, ht))

    dmarks = np.nan_to_num(np.diff(marks, axis=0))  # (T-1, N): marks[j+1] − marks[j]
    fund_val = np.nan_to_num(marks) * mp.fund_at  # (T, N)
    for k, d in enumerate(dec):
        e = int(d) + 1
        x = int(dec[k + 1]) + 1 if k + 1 < dec.size else n_t - 1
        px = mp.o[e]
        tradable = np.isfinite(px) & (last >= e)
        safe_px = np.where(tradable, px, 1.0)
        cur_w = q * safe_px
        tgt_w = weights[k]
        keep = (np.sign(cur_w) == np.sign(tgt_w)) & (tgt_w != 0)
        keep &= np.abs(cur_w - tgt_w) < band * np.abs(tgt_w)
        target = np.where(tradable & ~keep, tgt_w / safe_px, q)
        dq = target - q
        traded = np.abs(dq) * np.where(tradable, px, 0.0)
        fees[e] -= float((traded * (fee_vec + slip(px))).sum())
        turnover[k] = float(traded.sum())
        changed = tradable & (np.abs(dq) > 0)
        q = np.where(np.abs(target) > 0, target, 0.0)
        if stop_k is not None and atr is not None:
            new_sp = px * (1 - np.sign(q) * stop_k * atr[d])
            stop_px = np.where(changed, new_sp, stop_px)
            stop_px = np.where(q == 0, np.nan, stop_px)
        gross[k] = float(np.abs(q * np.where(tradable, px, np.nan_to_num(marks[e]))).sum())
        npos[k] = int(np.count_nonzero(q))
        if not np.any(q):
            continue
        if first_active < 0:
            first_active = e
        held = q != 0
        no_gap = bool(np.isfinite(mp.o[e : x + 1][:, held]).all())
        if stop_k is None and no_gap and np.all(last[held] >= x):
            # tramo sin stops ni retiradas: cálculo vectorial
            price[e:x] += dmarks[e:x] @ q
            fund[e + 1 : x + 1] -= fund_val[e + 1 : x + 1] @ q
            continue
        for j in range(e, x):
            held = q != 0
            if not held.any():
                break
            gone = held & ~np.isfinite(mp.o[j])
            if gone.any():  # hueco o retirada: cierre al último cierre (= marca de la vela)
                mk = marks[j, gone]
                fees[j] -= float(
                    (np.abs(q[gone]) * mk * (fee_vec[gone] + slip(marks[j])[gone])).sum()
                )
                q[gone] = 0.0
                stop_px[gone] = np.nan
                n_delist += int(gone.sum())
                held = q != 0
                if not held.any():
                    break
            if stop_k is not None:
                hit = held & (((q > 0) & (mp.l[j] <= stop_px)) | ((q < 0) & (mp.h[j] >= stop_px)))
                if hit.any():
                    gap = np.where(q > 0, np.fmin(mp.o[j], stop_px), np.fmax(mp.o[j], stop_px))
                    exit_px = np.where((j == e) & changed, stop_px, gap)
                    price[j] += float((q[hit] * (exit_px[hit] - marks[j, hit])).sum())
                    fees[j] -= float(
                        (
                            np.abs(q[hit])
                            * exit_px[hit]
                            * (fee_vec[hit] + np.maximum(costs.stop_slippage, slip(exit_px)[hit]))
                        ).sum()
                    )
                    q[hit] = 0.0
                    stop_px[hit] = np.nan
                    n_stops += int(hit.sum())
            price[j] += float(dmarks[j] @ q)
            fund[j + 1] -= float(fund_val[j + 1] @ q)
    valid = np.isfinite(mp.c).any(axis=1)
    return PortfolioRun(
        mp.t, price, fees, fund, turnover, gross, npos, n_stops, n_delist, valid, first_active
    )


# ----------------------------------------------------------------------------------- estadística
def daily(
    run: PortfolioRun, lo: int, hi: int, from_active: bool = False
) -> tuple[np.ndarray, np.ndarray]:
    """PnL neto diario (días UTC con inicio en [lo, hi)) y los días correspondientes.

    Se omiten los días sin ningún dato (p. ej., la semana sandbox excluida). Con ``from_active``
    se omiten también los días anteriores a la primera posición (calentamiento sin operar).
    """
    day = run.t // DAY
    m = (run.t >= lo) & (run.t < hi)
    if from_active:
        if run.first_active < 0:
            return np.zeros(0), np.zeros(0, dtype=np.int64)
        m &= run.t >= (run.t[run.first_active] // DAY) * DAY
    if not m.any():
        return np.zeros(0), np.zeros(0, dtype=np.int64)
    d0 = int(day[m][0])
    idx = (day[m] - d0).astype(np.int64)
    out = np.bincount(idx, weights=run.net[m], minlength=int(idx.max()) + 1)
    days = d0 + np.arange(out.size, dtype=np.int64)
    if run.valid is not None:
        has = np.bincount(idx, weights=run.valid[m].astype(float), minlength=out.size) > 0
        return out[has], days[has]
    return out, days


def summary(x: np.ndarray) -> dict[str, Any]:
    if x.size < 3:
        return {"days": int(x.size), "mean_bps_day": None}
    eq = np.concatenate([[0.0], np.cumsum(x)])
    ci_lo, ci_hi, p = block_bootstrap_p(x)
    sd = float(x.std(ddof=1))
    z = (x - x.mean()) / sd if sd > 0 else np.zeros_like(x)
    return {
        "days": int(x.size),
        "mean_bps_day": float(x.mean() * 1e4),
        "ann_return": float(x.mean() * 365),
        "ann_vol": float(sd * sqrt(365)),
        "sharpe_ann": float(x.mean() / sd * sqrt(365)) if sd > 0 else None,
        "t": tstat(x),
        "p_mean_le_0": p,
        "ci95_mean_bps_day": [ci_lo * 1e4, ci_hi * 1e4],
        "max_drawdown": float(np.max(np.maximum.accumulate(eq) - eq)),
        "total": float(x.sum()),
        "pos_days": float((x > 0).mean()),
        "skew": float((z**3).mean()),
        "kurt": float((z**4).mean()),
    }


def _phi(z: float) -> float:
    return 0.5 * (1 + erf(z / sqrt(2)))


def _phi_inv(p: float) -> float:
    """Inversa de la normal estándar (Acklam; error < 1e-9 tras un paso de Newton)."""
    if not 0 < p < 1:
        raise ValueError("p fuera de (0, 1)")
    a = (
        -39.69683028665376,
        220.9460984245205,
        -275.9285104469687,
        138.3577518672690,
        -30.66479806614716,
        2.506628277459239,
    )
    b = (
        -54.47609879822406,
        161.5858368580409,
        -155.6989798598866,
        66.80131188771972,
        -13.28068155288572,
    )
    c = (
        -0.007784894002430293,
        -0.3223964580411365,
        -2.400758277161838,
        -2.549732539343734,
        4.374664141464968,
        2.938163982698783,
    )
    dd = (0.007784695709041462, 0.3224671290700398, 2.445134137142996, 3.754408661907416)
    lo_, hi_ = 0.02425, 1 - 0.02425
    if p < lo_:
        qq = sqrt(-2 * log(p))
        x = (((((c[0] * qq + c[1]) * qq + c[2]) * qq + c[3]) * qq + c[4]) * qq + c[5]) / (
            (((dd[0] * qq + dd[1]) * qq + dd[2]) * qq + dd[3]) * qq + 1
        )
    elif p > hi_:
        qq = sqrt(-2 * log(1 - p))
        x = -(((((c[0] * qq + c[1]) * qq + c[2]) * qq + c[3]) * qq + c[4]) * qq + c[5]) / (
            (((dd[0] * qq + dd[1]) * qq + dd[2]) * qq + dd[3]) * qq + 1
        )
    else:
        qq = p - 0.5
        r = qq * qq
        x = (
            (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5])
            * qq
            / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)
        )
    e = _phi(x) - p
    u = e * sqrt(2 * np.pi) * exp(x * x / 2)
    return float(x - u / (1 + x * u / 2))


def deflated_sharpe(x: np.ndarray, n_trials: int, var_sr_trials: float) -> dict[str, float]:
    """Deflated Sharpe Ratio (Bailey y López de Prado, 2014) con el Sharpe DIARIO.

    ``n_trials``: número de variantes probadas; ``var_sr_trials``: varianza de sus Sharpe diarios.
    Devuelve el umbral SR0, la probabilidad DSR = P(SR verdadero > SR0) y el Sharpe observado.
    """
    n = x.size
    sd = float(x.std(ddof=1))
    if n < 3 or sd == 0:
        return {"sr": float("nan"), "sr0": float("nan"), "dsr": float("nan")}
    sr = float(x.mean() / sd)
    z = (x - x.mean()) / sd
    g3, g4 = float((z**3).mean()), float((z**4).mean())
    if n_trials > 1:
        sr0 = sqrt(max(var_sr_trials, 0.0)) * (
            (1 - EULER_GAMMA) * _phi_inv(1 - 1 / n_trials)
            + EULER_GAMMA * _phi_inv(1 - 1 / (n_trials * np.e))
        )
    else:
        sr0 = 0.0
    den = sqrt(max(1 - g3 * sr + (g4 - 1) / 4 * sr**2, 1e-12))
    return {"sr": sr, "sr0": float(sr0), "dsr": _phi((sr - sr0) * sqrt(n - 1) / den)}


def pbo_cscv(m: np.ndarray, s: int = 16) -> dict[str, float]:
    """Probability of Backtest Overfitting por CSCV (Bailey et al., 2017).

    ``m``: (días × variantes) de PnL diario. Se divide en ``s`` bloques contiguos; para cada mitad
    de bloques como «dentro de muestra» se elige la variante de mayor Sharpe y se mide su rango
    relativo ω fuera de muestra; PBO = P(logit(ω) ≤ 0).
    """
    n_d, n_v = m.shape
    if n_v < 2 or n_d < 2 * s:
        return {"pbo": float("nan"), "combos": 0}
    bounds = np.linspace(0, n_d, s + 1).astype(int)
    sums = np.array([m[bounds[i] : bounds[i + 1]].sum(axis=0) for i in range(s)])
    sq = np.array([(m[bounds[i] : bounds[i + 1]] ** 2).sum(axis=0) for i in range(s)])
    cnt = np.diff(bounds).astype(float)
    lam = []
    for ins in combinations(range(s), s // 2):
        is_m = np.zeros(s, dtype=bool)
        is_m[list(ins)] = True

        def sharpe(mask: np.ndarray) -> np.ndarray:
            n = cnt[mask].sum()
            mu = sums[mask].sum(axis=0) / n
            var = sq[mask].sum(axis=0) / n - mu**2
            return np.asarray(mu / np.sqrt(np.maximum(var, 1e-18)))

        sr_is, sr_oos = sharpe(is_m), sharpe(~is_m)
        best = int(np.argmax(sr_is))
        rank = float((sr_oos < sr_oos[best]).sum() + 1) / (n_v + 1)
        lam.append(log(rank / (1 - rank)))
    arr = np.asarray(lam)
    return {
        "pbo": float((arr <= 0).mean()),
        "combos": int(arr.size),
        "logit_median": float(np.median(arr)),
    }


def holm(pvals: dict[str, float]) -> dict[str, float]:
    """p ajustados de Holm (paso a paso descendente)."""
    items = sorted(((float(p) if np.isfinite(p) else 1.0, k) for k, p in pvals.items()))
    out: dict[str, float] = {}
    run = 0.0
    m = len(items)
    for i, (p, k) in enumerate(items):
        run = max(run, min(1.0, (m - i) * p))
        out[k] = run
    return out


# ----------------------------------------------------------------------------------- walk-forward
@dataclass(frozen=True)
class Fold:
    lo: int  # epoch s (inclusive)
    hi: int  # epoch s (exclusive)


def quarterly_folds(start: str, end: str) -> list[Fold]:
    from datetime import UTC, datetime  # noqa: PLC0415

    a = datetime.fromisoformat(start).replace(tzinfo=UTC)
    b = datetime.fromisoformat(end).replace(tzinfo=UTC)
    out = []
    y, mth = a.year, a.month
    while True:
        lo = datetime(y, mth, 1, tzinfo=UTC)
        mth2, y2 = (mth + 3, y) if mth <= 9 else (mth - 9, y + 1)
        hi = datetime(y2, mth2, 1, tzinfo=UTC)
        if lo >= b:
            break
        out.append(Fold(int(max(lo, a).timestamp()), int(min(hi, b).timestamp())))
        y, mth = y2, mth2
    return out


def walk_forward(
    daily_by_variant: dict[str, tuple[np.ndarray, np.ndarray]],
    folds: list[Fold],
    train_start: int,
    embargo_days: int = 2,
    min_train_days: int = 90,
) -> dict[str, Any]:
    """Elige en cada pliegue la variante con mayor t del PnL diario en [train_start, pliegue −
    embargo) y concatena su PnL diario fuera de muestra. ``daily_by_variant``: clave → (pnl, días).
    """
    picks: list[dict[str, Any]] = []
    oof: list[np.ndarray] = []
    oof_days: list[np.ndarray] = []
    means: list[float] = []
    for f in folds:
        lo_d, hi_d = f.lo // DAY, f.hi // DAY
        tr_hi = lo_d - embargo_days
        best, best_t = None, -np.inf
        for key, (x, days) in daily_by_variant.items():
            m = (days >= train_start // DAY) & (days < tr_hi)
            if m.sum() < min_train_days:
                continue
            tt = tstat(x[m])
            if np.isfinite(tt) and tt > best_t:
                best, best_t = key, tt
        if best is None:
            continue
        x, days = daily_by_variant[best]
        m = (days >= lo_d) & (days < hi_d)
        picks.append(
            {
                "fold": [f.lo, f.hi],
                "variant": best,
                "train_t": best_t,
                "oof_days": int(m.sum()),
                "oof_mean_bps": float(x[m].mean() * 1e4) if m.any() else None,
            }
        )
        oof.append(x[m])
        oof_days.append(days[m])
        means.append(float(x[m].mean()) if m.any() else 0.0)
    xs = np.concatenate(oof) if oof else np.zeros(0)
    ds = np.concatenate(oof_days) if oof_days else np.zeros(0, dtype=np.int64)
    pos_folds = sum(1 for mu in means if mu > 0)
    return {
        "picks": picks,
        "oof": xs,
        "oof_days": ds,
        "positive_folds": pos_folds,
        "folds": len(picks),
    }

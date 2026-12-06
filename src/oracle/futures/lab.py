"""Laboratorio de descubrimiento de futuros (Misión 006).

Piezas:
- ``Panel``: serie horaria del perpetuo (OHLC, volumen, volumen tomador comprador, número de
  operaciones), funding liquidado, prima del perpetuo sobre el índice e interés abierto/ratios de
  posicionamiento (alineados SIN mirar el futuro: un dato solo se usa si existía al cierre de la
  vela).
- Variables causales: cada valor en la vela ``i`` usa solo información ≤ cierre de ``i``.
- Hipótesis H-018+ como generadores de señal LARGO/CORTO/FUERA con parámetros en rejilla fija.
- ``simulate``: operaciones de horizonte fijo sin solape. Entrada en la apertura siguiente a la
  decisión, salida al cierre de la vela ``i + h``; stop opcional por máximo/mínimo; costes
  (comisión + deslizamiento por lado) y funding liquidado durante la tenencia.
- ``walk_forward``: por familia, en cada pliegue elige el parámetro con datos ANTERIORES al pliegue
  (menos un embargo) y lo evalúa en el pliegue. El resultado fuera de muestra es el de la familia,
  no el del mejor parámetro a posteriori.
"""

from __future__ import annotations

import warnings
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from itertools import product
from typing import Any

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

HOUR = 3600


# ----------------------------------------------------------------------------------- panel
@dataclass
class Panel:
    asset: str
    t: np.ndarray  # apertura de cada vela horaria (epoch s)
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray  # noqa: E741
    c: np.ndarray
    v: np.ndarray  # volumen base
    tb: np.ndarray  # volumen base comprado por tomadores
    n: np.ndarray  # número de operaciones
    fund_rate: np.ndarray  # último funding liquidado conocido al cierre de la vela (NaN si ninguno)
    fund_at: dict[int, float] = field(default_factory=dict)  # vela cuya APERTURA es una liquidación
    premium: np.ndarray | None = None  # cierre de la prima horaria (perp/índice − 1)
    oi: np.ndarray | None = None  # interés abierto (valor USDT) conocido al cierre
    ls_global: np.ndarray | None = None
    ls_top_pos: np.ndarray | None = None
    ref_c: np.ndarray | None = None  # cierre de un activo de contexto (BTC para ETH)

    @property
    def size(self) -> int:
        return int(self.t.size)

    def slice(self, lo: int, hi: int) -> Panel:
        def s(x: np.ndarray | None) -> np.ndarray | None:
            return None if x is None else x[lo:hi]

        return Panel(
            self.asset,
            self.t[lo:hi],
            self.o[lo:hi],
            self.h[lo:hi],
            self.l[lo:hi],
            self.c[lo:hi],
            self.v[lo:hi],
            self.tb[lo:hi],
            self.n[lo:hi],
            self.fund_rate[lo:hi],
            {k - lo: r for k, r in self.fund_at.items() if lo <= k < hi},
            s(self.premium),
            s(self.oi),
            s(self.ls_global),
            s(self.ls_top_pos),
            s(self.ref_c),
        )


def align_last_known(
    t_bar: np.ndarray, t_obs: np.ndarray, x: np.ndarray, lag_s: int, max_age_s: int | None = None
) -> np.ndarray:
    """Valor de ``x`` con ``t_obs ≤ cierre de la vela − lag_s`` (el último conocido), o NaN.

    Con ``max_age_s``, un dato más antiguo que eso al cierre de la vela se trata como ausente.
    """
    close = t_bar + HOUR - lag_s
    idx = np.searchsorted(t_obs, close, side="right") - 1
    out = np.full(t_bar.size, np.nan)
    ok = idx >= 0
    if max_age_s is not None:
        ok &= (close - t_obs[np.maximum(idx, 0)]) <= max_age_s
    out[ok] = x[idx[ok]]
    return out


def drop_overlaps(tr: Trades) -> Trades:
    """Ordena por entrada y descarta operaciones que empiezan antes de que termine la anterior
    conservada (al cambiar de variante entre pliegues; auditoría D, hallazgo 5)."""
    if tr.n == 0:
        return tr
    order = np.argsort(tr.entry_i, kind="stable")
    tr = tr.select(order)
    keep = np.zeros(tr.n, dtype=bool)
    last_exit = -1
    for k in range(tr.n):
        if tr.entry_i[k] > last_exit:
            keep[k] = True
            last_exit = int(tr.exit_i[k])
    return tr.select(keep)


# ----------------------------------------------------------------------------------- variables
def lr(x: np.ndarray, k: int) -> np.ndarray:
    out = np.full(x.size, np.nan)
    if k < x.size:
        out[k:] = np.log(x[k:] / x[:-k])
    return out


MIN_VALID = 0.8  # fracción mínima de observaciones válidas en una ventana (huecos protegidos)


def _valid(x: np.ndarray, w: int) -> np.ndarray:
    ok = np.isfinite(x).astype(float)
    cs = np.cumsum(np.concatenate([[0.0], ok]))
    out = np.zeros(x.size)
    if w <= x.size:
        out[w - 1 :] = cs[w:] - cs[:-w]
    return out


def roll_sum(x: np.ndarray, w: int) -> np.ndarray:
    """Suma móvil; NaN si la ventana tiene menos del 80 % de datos válidos (no se rellena nada)."""
    out = np.full(x.size, np.nan)
    if w <= x.size:
        cs = np.cumsum(np.concatenate([[0.0], np.nan_to_num(x)]))
        out[w - 1 :] = cs[w:] - cs[:-w]
    out[_valid(x, w) < MIN_VALID * w] = np.nan
    return out


def roll_mean(x: np.ndarray, w: int) -> np.ndarray:
    n = _valid(x, w)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.asarray(roll_sum(x, w) / n, dtype=float)


def _nanwin(x: np.ndarray, w: int, fn: Callable[..., np.ndarray]) -> np.ndarray:
    out = np.full(x.size, np.nan)
    if w <= x.size:
        with np.errstate(invalid="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            out[w - 1 :] = fn(sliding_window_view(x, w), axis=1)
    out[_valid(x, w) < MIN_VALID * w] = np.nan
    return out


def roll_std(x: np.ndarray, w: int) -> np.ndarray:
    return _nanwin(x, w, lambda a, axis: np.asarray(np.nanstd(a, axis=axis, ddof=1)))


def roll_max(x: np.ndarray, w: int) -> np.ndarray:
    return _nanwin(x, w, np.nanmax)


def roll_min(x: np.ndarray, w: int) -> np.ndarray:
    return _nanwin(x, w, np.nanmin)


def zscore(x: np.ndarray, w: int) -> np.ndarray:
    m, s = roll_mean(x, w), roll_std(x, w)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.asarray((x - m) / s, dtype=float)


def pct_rank(x: np.ndarray, w: int) -> np.ndarray:
    """Percentil del valor actual dentro de las últimas ``w`` observaciones (incluida la actual)."""
    out = np.full(x.size, np.nan)
    if w <= x.size:
        win = sliding_window_view(x, w)
        with np.errstate(invalid="ignore"):
            cnt = np.isfinite(win).sum(axis=1)
            out[w - 1 :] = (win <= win[:, -1:]).sum(axis=1) / np.maximum(cnt, 1)
    out[(_valid(x, w) < MIN_VALID * w) | ~np.isfinite(x)] = np.nan
    return out


def r1(p: Panel) -> np.ndarray:
    return np.diff(np.log(p.c), prepend=np.nan)


def efficiency(p: Panel, k: int) -> np.ndarray:
    """|rendimiento de k h| / suma de |rendimientos horarios| (0 = ruido, 1 = tendencia limpia)."""
    path = roll_sum(np.abs(r1(p)), k)  # sin rellenar: un hueco anula la ventana (hallazgo 6)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.asarray(np.abs(lr(p.c, k)) / path, dtype=float)


def taker_imbalance(p: Panel, k: int) -> np.ndarray:
    """Proporción de volumen comprado por tomadores en k h, centrada en 0 (−0,5 … +0,5)."""
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.asarray(roll_sum(p.tb, k) / roll_sum(p.v, k) - 0.5, dtype=float)


def atr_rel(p: Panel, w: int = 24) -> np.ndarray:
    return roll_mean((p.h - p.l) / p.c, w)


# ----------------------------------------------------------------------------------- simulación
@dataclass(frozen=True)
class Costs:
    fee: float = 0.0005  # por lado (taker VIP 0)
    slippage: float = 0.0001  # por lado
    stop_slippage: float = 0.0003

    @property
    def round_trip(self) -> float:
        return 2 * (self.fee + self.slippage)


@dataclass
class Trades:
    entry_i: np.ndarray
    exit_i: np.ndarray
    side: np.ndarray
    gross: np.ndarray
    funding: np.ndarray
    net: np.ndarray
    stopped: np.ndarray

    @property
    def n(self) -> int:
        return int(self.net.size)

    def select(self, mask: np.ndarray) -> Trades:
        return Trades(
            *(
                x[mask]
                for x in (
                    self.entry_i,
                    self.exit_i,
                    self.side,
                    self.gross,
                    self.funding,
                    self.net,
                    self.stopped,
                )
            )
        )


def simulate(  # noqa: PLR0917
    p: Panel,
    side: np.ndarray,
    h: int,
    costs: Costs = Costs(),
    stop_k: float | None = None,
    atr_w: int = 24,
) -> Trades:
    """Operaciones sin solape: decisión al cierre de ``i``, entrada en ``o[i+1]``, salida en
    ``c[i+h]``.

    Stop opcional a ``stop_k`` × ATR relativo (de la vela de decisión) desde la entrada, evaluado
    con
    máximo/mínimo desde la vela de entrada; ejecución al peor entre apertura y stop, con
    deslizamiento de stop. Funding: liquidaciones en aperturas de velas ``i+2 … i+h`` (la de la
    apertura de entrada ocurre antes de entrar; la de ``i+h+1`` después de salir).
    """
    n = p.size
    atr = atr_rel(p, atr_w) if stop_k else None
    ei, xi, sd, gr, fu, ne, st = [], [], [], [], [], [], []
    rt = costs.round_trip
    sig = np.flatnonzero((np.nan_to_num(side) != 0) & (np.arange(n) < n - h - 1))
    free = 0  # primera vela en la que se puede decidir (sin posición abierta)
    for i in (int(x) for x in sig):
        if i < free:
            continue
        s = int(np.sign(side[i]))
        entry = p.o[i + 1]
        exit_px = p.c[i + h]
        if not (
            np.isfinite(entry)
            and np.isfinite(exit_px)
            and np.isfinite(p.l[i + 1 : i + h + 1]).all()
        ):
            continue  # hueco de datos dentro de la tenencia: no se opera
        stopped = False
        extra = 0.0
        if stop_k and atr is not None and np.isfinite(atr[i]):
            stop_px = entry * (1 - s * stop_k * atr[i])
            for j in range(i + 1, i + h + 1):
                hit = p.l[j] <= stop_px if s > 0 else p.h[j] >= stop_px
                if hit:
                    base = (
                        stop_px
                        if j == i + 1
                        else (min(p.o[j], stop_px) if s > 0 else max(p.o[j], stop_px))
                    )
                    exit_px = base
                    extra = costs.stop_slippage - costs.slippage
                    stopped = True
                    last = j
                    break
            else:
                last = i + h
        else:
            last = i + h
        # Contrato lineal USDT-M: PnL por unidad de nocional = lado · (salida/entrada − 1)
        # (auditoría D, hallazgo 1: el rendimiento logarítmico sesgaba a favor de los cortos).
        gross = s * (exit_px / entry - 1.0)
        # Funding: liquidaciones en las aperturas i+2 … (salida). La salida por horizonte ocurre
        # en la apertura de i+h+1, DESPUÉS de esa liquidación, así que también se paga
        # (hallazgo 2). Con stop en la vela j se pagan las de i+2 … j.
        settle_end = last + 2 if not stopped else last + 1
        fund = -s * sum(p.fund_at.get(j, 0.0) for j in range(i + 2, settle_end))
        ei.append(i + 1)
        xi.append(last)
        sd.append(s)
        gr.append(gross)
        fu.append(fund)
        ne.append(gross - rt - extra + fund)
        st.append(stopped)
        free = last  # la siguiente decisión es al cierre de la vela de salida
    a = np.asarray
    return Trades(
        a(ei, dtype=np.int64),
        a(xi, dtype=np.int64),
        a(sd, dtype=np.int64),
        a(gr, dtype=float),
        a(fu, dtype=float),
        a(ne, dtype=float),
        a(st, dtype=bool),
    )


# ----------------------------------------------------------------------------------- métricas
def daily_pnl(p: Panel, tr: Trades, lo: int, hi: int) -> np.ndarray:
    """PnL diario (netos por día de SALIDA) en [t[lo], t[hi]), incluidos los días sin operación."""
    if hi <= lo:
        return np.zeros(0)
    d0, d1 = p.t[lo] // 86_400, (p.t[hi - 1] // 86_400) + 1
    out = np.zeros(int(d1 - d0))
    if tr.n:
        d = p.t[tr.exit_i] // 86_400 - d0
        ok = (d >= 0) & (d < out.size)
        np.add.at(out, d[ok].astype(np.int64), tr.net[ok])
    return out


def block_bootstrap_p(
    x: np.ndarray, block: int = 7, reps: int = 4000, seed: int = 20261206
) -> tuple[float, float, float]:
    """IC 95 % de la media y p unilateral de media ≤ 0 (bootstrap circular por bloques)."""
    if x.size < 2 * block:
        return float("nan"), float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(x.size / block))
    starts = rng.integers(0, x.size, size=(reps, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % x.size
    means = x[idx.reshape(reps, -1)[:, : x.size]].mean(axis=1)
    centered = means - means.mean() + 0.0
    p = float((centered >= x.mean()).mean())
    return float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975)), p


def summarize(p: Panel, tr: Trades, lo: int, hi: int) -> dict[str, Any]:
    dly = daily_pnl(p, tr, lo, hi)
    eq = np.cumsum(dly)
    dd = (
        float(
            np.max(np.maximum.accumulate(np.concatenate([[0.0], eq])) - np.concatenate([[0.0], eq]))
        )
        if eq.size
        else 0.0
    )
    ci_lo, ci_hi, pval = block_bootstrap_p(dly)
    return {
        "trades": tr.n,
        "mean_net_bps": float(tr.net.mean() * 1e4) if tr.n else None,
        "median_net_bps": float(np.median(tr.net) * 1e4) if tr.n else None,
        "mean_gross_bps": float(tr.gross.mean() * 1e4) if tr.n else None,
        "hit_rate": float((tr.net > 0).mean()) if tr.n else None,
        "total_net": float(tr.net.sum()),
        "funding_total": float(tr.funding.sum()),
        "days": int(dly.size),
        "sharpe_daily_ann": float(dly.mean() / dly.std(ddof=1) * np.sqrt(365))
        if dly.size > 2 and dly.std() > 0
        else None,
        "max_drawdown": dd,
        "daily_mean_ci95": [ci_lo, ci_hi],
        "p_mean_le_0": pval,
        "long_share": float((tr.side > 0).mean()) if tr.n else None,
        "stop_share": float(tr.stopped.mean()) if tr.n else None,
    }


# ----------------------------------------------------------------------------------- walk-forward
@dataclass(frozen=True)
class Variant:
    family: str
    params: tuple[tuple[str, float], ...]

    @property
    def key(self) -> str:
        return f"{self.family}[" + ",".join(f"{k}={v:g}" for k, v in self.params) + "]"

    def kw(self) -> dict[str, float]:
        return dict(self.params)


SignalFn = Callable[[Panel, dict[str, float]], np.ndarray]


@dataclass
class Family:
    name: str
    mechanism: str
    fn: SignalFn
    grid: dict[str, tuple[float, ...]]
    horizons: tuple[int, ...]

    def variants(self) -> Iterable[tuple[Variant, int]]:
        keys = sorted(self.grid)
        for combo in product(*(self.grid[k] for k in keys)):
            for hz in self.horizons:
                yield Variant(self.name, (*zip(keys, combo, strict=True), ("h", float(hz)))), hz


def tstat(x: np.ndarray) -> float:
    return (
        float(x.mean() / (x.std(ddof=1) / np.sqrt(x.size))) if x.size > 2 and x.std() > 0 else -99.0
    )


def walk_forward(
    p: Panel,
    fam: Family,
    folds: list[tuple[int, int]],
    *,
    embargo_s: int = 2 * 86_400,
    min_train_trades: int = 20,
    costs: Costs = Costs(),
    cache: dict[str, Trades] | None = None,
) -> dict[str, Any]:
    """OOF de una familia: en cada pliegue [t0, t1) elige el parámetro con mayor t de la media neta
    por operación entre las operaciones que TERMINAN antes de t0 − embargo, y lo aplica en el
    pliegue."""
    cache = {} if cache is None else cache
    sims: dict[str, tuple[Variant, Trades]] = {}
    for v, hz in fam.variants():
        if v.key not in cache:
            cache[v.key] = simulate(p, fam.fn(p, v.kw()), hz, costs)
        sims[v.key] = (v, cache[v.key])
    picks: list[dict[str, Any]] = []
    oof_parts: list[Trades] = []
    for t0, t1 in folds:
        best, best_score = None, -np.inf
        for key, (_, tr) in sims.items():
            m = p.t[tr.exit_i] + HOUR <= t0 - embargo_s
            if m.sum() < min_train_trades:
                continue
            sc = tstat(tr.net[m])
            if sc > best_score:
                best, best_score = key, sc
        if best is None:
            picks.append({"fold": [int(t0), int(t1)], "variant": None})
            continue
        tr = sims[best][1]
        m = (p.t[tr.entry_i] >= t0) & (p.t[tr.entry_i] < t1)
        oof_parts.append(tr.select(m))
        picks.append(
            {
                "fold": [int(t0), int(t1)],
                "variant": best,
                "train_t": best_score,
                "oof_trades": int(m.sum()),
                "oof_net": float(tr.net[m].sum()),
            }
        )
    if oof_parts:
        oof = drop_overlaps(
            Trades(
                *(
                    np.concatenate([getattr(x, f) for x in oof_parts])
                    for f in ("entry_i", "exit_i", "side", "gross", "funding", "net", "stopped")
                )
            )
        )
    else:
        oof = Trades(
            *(
                np.zeros(0, dtype=d)
                for d in (np.int64, np.int64, np.int64, float, float, float, bool)
            )
        )
    lo = int(np.searchsorted(p.t, folds[0][0]))
    hi = int(np.searchsorted(p.t, folds[-1][1]))
    summ = summarize(p, oof, lo, hi)
    summ["positive_folds"] = int(sum(1 for x in picks if x.get("oof_net", 0) > 0))
    summ["folds"] = len(folds)
    return {
        "family": fam.name,
        "mechanism": fam.mechanism,
        "n_variants": len(sims),
        "picks": picks,
        "oof": summ,
        "oof_trades_obj": oof,  # objeto Trades (no serializable): quitar antes de guardar en JSON
    }


def quarter_folds(start: str, end: str) -> list[tuple[int, int]]:
    """Trimestres naturales [start, end) como pares de epoch s (UTC)."""
    from datetime import UTC, datetime  # noqa: PLC0415

    y, m = int(start[:4]), int(start[5:7])
    ey, em = int(end[:4]), int(end[5:7])
    out = []
    while (y, m) < (ey, em):
        ny, nm = (y, m + 3) if m + 3 <= 12 else (y + 1, m + 3 - 12)
        out.append(
            (
                int(datetime(y, m, 1, tzinfo=UTC).timestamp()),
                int(datetime(ny, nm, 1, tzinfo=UTC).timestamp()),
            )
        )
        y, m = ny, nm
    return out


# ----------------------------------------------------------------------------------- construcción
def build_panel(  # noqa: PLR0917
    asset: str,
    bars: Any,
    funding: Any,
    premium: Any | None = None,
    positioning: Any | None = None,
    ref_bars: Any | None = None,
    *,
    positioning_lag_s: int = 300,
) -> Panel:
    """Panel horario sobre una rejilla COMPLETA de horas (las horas ausentes quedan en NaN).

    ``bars`` (real_bars 1 h), ``funding`` (real_funding), ``premium`` (real_premium 1 h),
    ``positioning`` (real_positioning 5 min) y ``ref_bars`` son DataFrames de polars. El
    posicionamiento se toma con un retraso de ``positioning_lag_s`` respecto al cierre de la vela.
    """
    import polars as pl  # noqa: PLC0415

    def ep(df: Any, col: str) -> np.ndarray:
        return np.asarray(df.get_column(col).dt.epoch("s").to_numpy(), dtype=np.int64)

    bt = ep(bars, "ts_open")
    grid = np.arange(bt.min(), bt.max() + HOUR, HOUR, dtype=np.int64)

    def put(col: str, src: Any = bars, tcol: str = "ts_open") -> np.ndarray:
        out = np.full(grid.size, np.nan)
        ts = ep(src, tcol)
        idx = np.searchsorted(grid, ts)
        ok = (idx < grid.size) & (grid[np.minimum(idx, grid.size - 1)] == ts)
        out[idx[ok]] = np.asarray(src.get_column(col).to_numpy(), dtype=float)[ok]
        return out

    funding = funding.sort("ts")
    ft = (ep(funding, "ts") // HOUR) * HOUR
    fr = np.asarray(funding.get_column("funding_rate").to_numpy(), dtype=float)
    # liquidado ≥ 60 s antes de decidir y con antigüedad ≤ 9 h (si falta una liquidación, NaN)
    fund_last = align_last_known(grid, ft, fr, lag_s=60, max_age_s=9 * HOUR)
    fund_at: dict[int, float] = {}
    idx = np.searchsorted(grid, ft)
    for i, t_f, r in zip(idx, ft, fr, strict=True):
        if i < grid.size and grid[i] == t_f:
            fund_at[int(i)] = float(r)
    prem = put("close", premium) if premium is not None else None
    oi = ls_g = ls_t = None
    if positioning is not None and positioning.height:
        pt = ep(positioning, "ts")
        order = np.argsort(pt, kind="stable")
        pt = pt[order]

        def last(col: str) -> np.ndarray:
            x = np.asarray(positioning.get_column(col).to_numpy(), dtype=float)[order]
            # El origen publica tramos con OI = 0 (cortes: 143 filas en DEV, 18 días en 2022-2025).
            # Un OI o una ratio ≤ 0 no son observaciones válidas: cuentan como ausentes,
            # sin rellenar.
            x = np.where(x > 0, x, np.nan)
            return align_last_known(grid, pt, x, lag_s=positioning_lag_s, max_age_s=HOUR)

        oi, ls_g, ls_t = (
            last("open_interest_value"),
            last("global_ls_accounts"),
            last("top_trader_ls_positions"),
        )
    ref = put("close", ref_bars) if ref_bars is not None else None
    _ = pl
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
        fund_last,
        fund_at,
        prem,
        oi,
        ls_g,
        ls_t,
        ref,
    )

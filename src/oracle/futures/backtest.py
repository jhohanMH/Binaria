"""Backtest de futuros perpetuos con costes: comisiones, deslizamiento, funding real y stop.

Convenciones (idénticas a las del motor ``oracle.live``):
- ``target[i]`` = lado decidido al CIERRE de la vela i; rige desde la APERTURA de la vela i+1.
- Entradas y salidas por señal: orden a mercado en la apertura, con deslizamiento ``slippage_bps``
  en contra y comisión ``taker_fee`` sobre el nocional de cada lado.
- Stop de protección: distancia d = k · ATR24 (media de (máx − mín)/cierre de las 24 velas previas a
  la decisión), fijado al entrar. Se activa si el mínimo (largo) o el máximo (corto) de una vela lo
  alcanza. Precio de salida: el stop, o la apertura si la vela abre más allá (hueco), con
  ``stop_slippage_bps`` en contra. Tras un stop no se reentra hasta que cambie el objetivo.
- Funding: en cada liquidación (00/08/16 UTC) con posición abierta, PnL −= lado · tasa · nocional
  (tasa positiva: los largos pagan).
- PnL en unidades de nocional (1 = 100 % del nocional, que es fijo; sin capitalización).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from oracle.futures.strategies import Bars


@dataclass(frozen=True)
class Costs:
    taker_fee: float = 0.0005  # por lado (VIP 0 estándar; el motor usa la tasa real de la cuenta)
    slippage_bps: float = 1.0  # por lado, entradas y salidas a mercado
    stop_slippage_bps: float = 3.0


@dataclass(frozen=True)
class StopRule:
    k_atr: float = 3.0
    atr_window: int = 24


@dataclass
class Trade:
    side: int
    entry_i: int
    entry_t: int
    entry_px: float
    stop_px: float
    stop_dist: float
    exit_i: int = -1
    exit_t: int = -1
    exit_px: float = float("nan")
    reason: str = ""
    funding: float = 0.0
    fees: float = 0.0

    @property
    def gross(self) -> float:
        return self.side * (self.exit_px / self.entry_px - 1.0)

    @property
    def net(self) -> float:
        return self.gross - self.fees + self.funding


def atr_rel(b: Bars, w: int) -> np.ndarray:
    rng = (b.high - b.low) / b.close
    out = np.full(b.t.size, np.nan)
    c = np.cumsum(np.concatenate([[0.0], rng]))
    out[w - 1 :] = (c[w:] - c[:-w]) / w
    return out


@dataclass
class Result:
    trades: list[Trade] = field(default_factory=list)
    pnl: np.ndarray = field(default_factory=lambda: np.zeros(0))  # por vela, unidades de nocional


def run(  # noqa: PLR0915 (bucle de simulación: una sola pasada, deliberadamente explícita)
    b: Bars,
    target: np.ndarray,
    funding_t: np.ndarray,
    funding_rate: np.ndarray,
    *,
    costs: Costs = Costs(),
    stop: StopRule | None = StopRule(),
) -> Result:
    n = b.t.size
    atr = atr_rel(b, stop.atr_window) if stop else np.full(n, np.nan)
    f_idx = np.searchsorted(b.t, funding_t, "left")  # vela que contiene cada liquidación
    fund_at: dict[int, float] = {}
    for k, i in enumerate(f_idx):
        if 0 <= i < n and funding_t[k] == b.t[i]:  # liquidación en el inicio de la vela i
            fund_at[int(i)] = float(funding_rate[k])
    res = Result(pnl=np.zeros(n))
    cur: Trade | None = None
    mark = np.nan
    slip = costs.slippage_bps / 1e4
    sslip = costs.stop_slippage_bps / 1e4
    for i in range(1, n):
        desired = int(target[i - 1])
        changed = i >= 2 and int(target[i - 1]) != int(target[i - 2])
        o, hi, lo, c = b.open[i], b.high[i], b.low[i], b.close[i]
        # 1) funding en el inicio de la vela (antes de operar en su apertura)
        if cur is not None and i in fund_at:
            f = -cur.side * fund_at[i] * (o / cur.entry_px)
            cur.funding += f
            res.pnl[i] += f
        # 2) cambios por señal en la apertura
        if cur is not None and desired != cur.side:
            px = o * (1 - slip * cur.side)
            res.pnl[i] += cur.side * (px - mark) / cur.entry_px - costs.taker_fee
            cur.fees += costs.taker_fee
            cur.exit_i, cur.exit_t, cur.exit_px, cur.reason = i, int(b.t[i]), px, "signal"
            res.trades.append(cur)
            cur = None
        if cur is None and desired != 0 and (changed or i == 1 or _just_flat_by_signal(res, i)):
            d = stop.k_atr * atr[i - 1] if stop else np.nan
            if not stop or np.isfinite(d):
                px = o * (1 + slip * desired)
                stop_px = px * (1 - desired * d) if stop else np.nan
                cur = Trade(desired, i, int(b.t[i]), px, stop_px, float(d) if stop else np.nan)
                cur.fees += costs.taker_fee
                res.pnl[i] -= costs.taker_fee
                mark = px
        # 3) stop dentro de la vela
        if cur is not None and stop is not None:
            hit = (cur.side > 0 and lo <= cur.stop_px) or (cur.side < 0 and hi >= cur.stop_px)
            if hit:
                base = min(o, cur.stop_px) if cur.side > 0 else max(o, cur.stop_px)
                if cur.entry_i == i:  # entró en esta apertura: el stop solo puede tocarse después
                    base = cur.stop_px
                px = base * (1 - sslip * cur.side)
                res.pnl[i] += cur.side * (px - mark) / cur.entry_px - costs.taker_fee
                cur.fees += costs.taker_fee
                cur.exit_i, cur.exit_t, cur.exit_px, cur.reason = i, int(b.t[i]), px, "stop"
                res.trades.append(cur)
                cur = None
                continue
        # 4) valoración al cierre
        if cur is not None:
            res.pnl[i] += cur.side * (c - mark) / cur.entry_px
            mark = c
    if cur is not None:  # cierre forzoso al final de los datos
        px = b.close[-1] * (1 - slip * cur.side)
        res.pnl[-1] += cur.side * (px - mark) / cur.entry_px - costs.taker_fee
        cur.fees += costs.taker_fee
        cur.exit_i, cur.exit_t, cur.exit_px, cur.reason = n - 1, int(b.t[-1]), px, "end"
        res.trades.append(cur)
    return res


def _just_flat_by_signal(res: Result, i: int) -> bool:
    """Tras una salida por SEÑAL en esta misma apertura, la nueva posición puede abrirse ya
    (inversión de lado). Tras un STOP no: hay que esperar a que cambie el objetivo."""
    return bool(res.trades) and res.trades[-1].exit_i == i and res.trades[-1].reason == "signal"


def metrics(res: Result, t: np.ndarray, mask: np.ndarray | None = None) -> dict[str, Any]:
    """Métricas en unidades de nocional. ``mask`` restringe las velas (p. ej., un periodo)."""
    m = np.ones(t.size, bool) if mask is None else mask
    pnl = res.pnl[m]
    day = (t[m] // 86_400).astype(np.int64)
    uniq, inv = np.unique(day, return_inverse=True)
    daily = np.bincount(inv, weights=pnl) if pnl.size else np.zeros(0)
    eq = np.cumsum(pnl)
    dd = (
        float(
            (np.maximum.accumulate(np.concatenate([[0.0], eq])) - np.concatenate([[0.0], eq])).max()
        )
        if pnl.size
        else 0.0
    )
    sel = [tr for tr in res.trades if m[min(tr.exit_i, t.size - 1)]]
    nets = np.array([tr.net for tr in sel]) if sel else np.zeros(0)
    gains, losses = nets[nets > 0].sum(), -nets[nets < 0].sum()
    return {
        "total_net": float(pnl.sum()),
        "days": int(uniq.size),
        "sharpe_daily_ann": float(daily.mean() / daily.std(ddof=1) * np.sqrt(365))
        if daily.size > 2 and daily.std() > 0
        else None,
        "max_drawdown": dd,
        "trades": int(nets.size),
        "win_rate": float((nets > 0).mean()) if nets.size else None,
        "mean_trade_net_bps": float(nets.mean() * 1e4) if nets.size else None,
        "median_trade_net_bps": float(np.median(nets) * 1e4) if nets.size else None,
        "profit_factor": float(gains / losses) if losses > 0 else None,
        "stop_exits": int(sum(tr.reason == "stop" for tr in sel)),
        "fees_total": float(sum(tr.fees for tr in sel)),
        "funding_total": float(sum(tr.funding for tr in sel)),
        "mean_stop_dist": float(np.nanmean([tr.stop_dist for tr in sel])) if sel else None,
    }


def block_bootstrap_ci(
    daily: np.ndarray, block: int = 7, reps: int = 2000, seed: int = 20261206
) -> tuple[float, float]:
    """IC 95 % de la media diaria con bootstrap por bloques (semanas)."""
    if daily.size < 2 * block:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(daily.size / block))
    starts = rng.integers(0, daily.size - block + 1, size=(reps, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(reps, -1)[:, : daily.size]
    means = daily[idx].mean(axis=1)
    return float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))

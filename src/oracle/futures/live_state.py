"""Estado en vivo de una estrategia congelada calculado con datos de la API OFICIAL de Binance.

Para las familias cuya señal depende solo del funding (H-018, H-031), la señal se calcula sobre una
rejilla horaria de ~100 días construida con el historial de funding (la API da hasta 1.000
liquidaciones por llamada) y los precios solo hacen falta en una ventana corta reciente (posición
abierta, stop y operaciones simuladas recientes). Usa exactamente las mismas funciones que el
backtest (``build_panel``/``align_last_known``, la familia, ``simulate``).

Nada de aquí envía órdenes: produce un diccionario que el panel móvil muestra.
"""

from __future__ import annotations

from dataclasses import asdict
from decimal import Decimal
from typing import Any

import numpy as np

from oracle.futures.hypotheses import families
from oracle.futures.lab import HOUR, Costs, Panel, align_last_known, atr_rel, simulate
from oracle.live.filters import SymbolFilters
from oracle.live.sizing import SizingRules, size_position

SIDE_TXT = {1: "LARGO", -1: "CORTO", 0: "FUERA"}


def panel_from_api(
    asset: str,
    klines: list[list[Any]],
    funding: list[dict[str, Any]],
    *,
    now_s: int,
    hours: int = 2400,
) -> Panel:
    """Rejilla de las ``hours`` últimas velas CERRADAS antes de ``now_s``; precios donde la ventana
    de velas los da (NaN antes), funding liquidado con la misma alineación que el backtest."""
    last_open = (now_s // HOUR) * HOUR - HOUR  # última vela cerrada
    grid = np.arange(last_open - (hours - 1) * HOUR, last_open + HOUR, HOUR, dtype=np.int64)
    cols = {k: np.full(grid.size, np.nan) for k in ("o", "h", "l", "c", "v", "tb", "n")}
    for k in klines:
        t = int(k[0]) // 1000
        if t > last_open:
            continue  # vela aún abierta
        i = int(np.searchsorted(grid, t))
        if i < grid.size and grid[i] == t:
            cols["o"][i], cols["h"][i], cols["l"][i], cols["c"][i] = (
                float(k[1]),
                float(k[2]),
                float(k[3]),
                float(k[4]),
            )
            cols["v"][i], cols["n"][i], cols["tb"][i] = float(k[5]), float(k[8]), float(k[9])
    ft = np.array([(int(f["fundingTime"]) // 1000 // HOUR) * HOUR for f in funding], dtype=np.int64)
    fr = np.array([float(f["fundingRate"]) for f in funding], dtype=float)
    order = np.argsort(ft, kind="stable")
    ft, fr = ft[order], fr[order]
    fund_last = align_last_known(grid, ft, fr, lag_s=60, max_age_s=9 * HOUR)
    fund_at = {
        int(i): float(r)
        for i, r, t in zip(np.searchsorted(grid, ft), fr, ft, strict=True)
        if i < grid.size and grid[i] == t
    }
    return Panel(
        asset,
        grid,
        cols["o"],
        cols["h"],
        cols["l"],
        cols["c"],
        cols["v"],
        cols["tb"],
        cols["n"],
        fund_last,
        fund_at,
    )


def open_position(
    p: Panel, side: np.ndarray, h: int, stop_k: float, costs: Costs
) -> dict[str, Any] | None:
    """Réplica de ``simulate`` que devuelve la operación aún abierta (o pendiente) al final."""
    done = simulate(p, side, h, costs, stop_k=stop_k)
    free = int(done.exit_i[-1]) if done.n else 0
    atr = atr_rel(p, 24)
    n = p.size
    for i in (int(x) for x in np.flatnonzero(np.nan_to_num(side) != 0)):
        if i < free or i < n - h - 1:
            continue
        s = int(np.sign(side[i]))
        pending = i + 1 >= n
        entry = float(p.c[i]) if pending else float(p.o[i + 1])
        if not np.isfinite(entry) or not np.isfinite(atr[i]):
            return None
        stop = entry * (1 - s * stop_k * float(atr[i]))
        bars = p.h[i + 1 : n] if s < 0 else p.l[i + 1 : n]
        hit = bool(np.any(bars >= stop)) if s < 0 else bool(np.any(bars <= stop))
        return {
            "side": s,
            "decision_bar_open_s": int(p.t[i]),
            "entry_time_s": int(p.t[i] + HOUR),
            "entry_price": entry,
            "entry_is_estimate": pending,
            "stop_price": stop,
            "stop_dist": float(stop_k * atr[i]),
            "exit_time_s": int(p.t[i] + (h + 1) * HOUR),
            "stopped_since_entry": hit,
            "last_close": float(p.c[-1]),
            "unrealized_frac": float(s * (p.c[-1] / entry - 1.0)) if not pending else 0.0,
        }
    return None


def live_state(
    spec: dict[str, Any],
    klines: list[list[Any]],
    funding: list[dict[str, Any]],
    exchange_info: dict[str, Any] | None,
    *,
    now_s: int,
    capital_usdt: float = 50.0,
) -> dict[str, Any]:
    fam = next(f for f in families() if f.name == spec["family"])
    params = {k: float(v) for k, v in spec["params"].items() if k != "h"}
    h, stop_k = int(spec["params"]["h"]), float(spec["stop_k"])
    p = panel_from_api(spec["asset"], klines, funding, now_s=now_s)
    side = fam.fn(p, params)
    costs = Costs()
    trades = simulate(p, side, h, costs, stop_k=stop_k)
    pos = open_position(p, side, h, stop_k, costs)
    recent = [
        {
            "entry_time_s": int(p.t[e]),
            "exit_time_s": int(p.t[x] + HOUR),
            "side": SIDE_TXT[int(s)],
            "net_bps": float(nv * 1e4),
            "stopped": bool(st),
        }
        for e, x, s, nv, st in zip(
            trades.entry_i, trades.exit_i, trades.side, trades.net, trades.stopped, strict=True
        )
    ][-20:]
    out: dict[str, Any] = {
        "computed_at_s": now_s,
        "last_bar_open_s": int(p.t[-1]),
        "signal_now": SIDE_TXT[int(np.sign(side[-1]))] if np.isfinite(side[-1]) else "FUERA",
        "funding_last": float(p.fund_rate[-1]) if np.isfinite(p.fund_rate[-1]) else None,
        "position": pos,
        "recent_simulated_trades": recent,
        "data_source": "API oficial de Binance (conector del usuario, solo lectura)",
    }
    from oracle.futures.lab import zscore  # noqa: PLC0415

    fz = zscore(p.fund_rate, 2160)
    out["funding_z"] = float(fz[-1]) if np.isfinite(fz[-1]) else None
    if exchange_info is not None and pos is not None:
        f = SymbolFilters.from_exchange_info(exchange_info, spec["asset"].split("_")[0])
        sz = size_position(capital_usdt, pos["entry_price"], pos["stop_dist"], f, SizingRules())
        out["sizing_50usdt"] = {
            k: (str(v) if isinstance(v, Decimal) else v) for k, v in asdict(sz).items()
        } | {"ok": sz.ok}
    return out

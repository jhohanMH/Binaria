"""Motor INDEPENDIENTE del linaje ETH TREND (M009, línea B). No reutiliza código del paquete.

Semántica documentada en docs/research/ETH_TREND_LINEAGE.md §3:
- **Velas de 8 h** (00, 08 y 16 UTC) agregadas desde velas de 1 h.
- **Indicadores:** EMA(n) del cierre con α = 2/(n+1) y semilla SMA; ATR de Wilder; volatilidad =
  desviación poblacional de 90 log-rendimientos de 8 h × √1095.
- **Entrada** (al cierre t): C > EMA + b_in·ATR y BTC > EMA_BTC. Orden a mercado en la apertura
  siguiente.
- **Salida** (al cierre t): C < EMA − b_out·ATR o BTC ≤ EMA_BTC. Con b = 0 es v8: C ≤ EMA.
- **Stop:** inicial = C_señal − 3·ATR. Al cierre: mejor = máx(cierres desde la entrada) y
  stop = máx(stop, mejor − 3·ATR). Se evalúa DENTRO de la vela con las velas de 1 h; se llena en
  mín(apertura de la hora, stop).
- **Reentrada:** tras una salida, solo cuando la condición de entrada se haya apagado al menos un
  cierre.
- **Tamaño fijo en la entrada:** exposición = mín(máx, objetivo/vol) × k, sobre el capital del
  momento.
- **Costes:** comisión por lado, deslizamiento por orden y funding real en cada liquidación con
  posición abierta. El largo paga el funding positivo, con el precio de la hora de liquidación.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np

H8 = 8 * 3600


@dataclass(frozen=True)
class TrendSpec:
    name: str
    ema_n: int = 90
    atr_n: int = 14
    band_in: float = 0.0
    band_out: float = 0.0
    btc_filter: bool = True
    stop_k: float = 3.0
    vol_target: float = 0.40
    max_expo: float = 1.0
    k: float = 1.0
    vol_n: int = 90
    ann: float = 1095.0
    fee: float = 0.0005
    slip: float = 0.0002
    funding: bool = True
    intrabar: bool = True  # stop evaluado con velas de 1 h (si no, con el mínimo de 8 h)
    blocked_entries: frozenset[int] = field(default_factory=frozenset)  # para reejecuciones
    block_episode: bool = False  # True: se pierde TODO el episodio de tendencia


V8 = TrendSpec("v8")
V81 = TrendSpec("v8.1", band_in=0.5, band_out=0.5)
V83 = replace(V81, name="v8.3")
V83_K125 = replace(V81, name="v8.3_k1.25", k=1.25)


def ema(x: np.ndarray, n: int) -> np.ndarray:
    out = np.full(x.size, np.nan)
    if x.size < n:
        return out
    a = 2.0 / (n + 1.0)
    out[n - 1] = float(np.mean(x[:n]))
    for i in range(n, x.size):
        out[i] = a * x[i] + (1 - a) * out[i - 1]
    return out


def atr(h: np.ndarray, lo: np.ndarray, c: np.ndarray, n: int) -> np.ndarray:
    tr = np.maximum(
        h - lo, np.maximum(np.abs(h - np.r_[np.nan, c[:-1]]), np.abs(lo - np.r_[np.nan, c[:-1]]))
    )
    tr[0] = h[0] - lo[0]
    out = np.full(c.size, np.nan)
    if c.size < n:
        return out
    out[n - 1] = float(np.mean(tr[:n]))
    for i in range(n, c.size):
        out[i] = (out[i - 1] * (n - 1) + tr[i]) / n
    return out


def vol(c: np.ndarray, n: int, ann: float) -> np.ndarray:
    lr = np.r_[np.nan, np.log(c[1:] / c[:-1])]
    out = np.full(c.size, np.nan)
    for i in range(n, c.size):
        out[i] = float(np.std(lr[i - n + 1 : i + 1])) * np.sqrt(ann)
    return out


def to_8h(
    t1: np.ndarray, o: np.ndarray, h: np.ndarray, lo: np.ndarray, c: np.ndarray
) -> dict[str, np.ndarray]:
    """Agrega velas de 1 h (apertura en época s) a 8 h completas (exige las 8 horas)."""
    b = (t1 // H8) * H8
    keys, start = np.unique(b, return_index=True)
    end = np.r_[start[1:], b.size]
    full = (end - start) == 8
    k, s, e = keys[full], start[full], end[full]
    return {
        "t": k,
        "o": o[s],
        "h": np.array([h[i:j].max() for i, j in zip(s, e, strict=True)]),
        "l": np.array([lo[i:j].min() for i, j in zip(s, e, strict=True)]),
        "c": c[e - 1],
        "i0": s,  # índice de la primera hora de cada vela de 8 h
    }


def simulate(  # noqa: PLR0912, PLR0915, PLR0917
    spec: TrendSpec,
    eth1: dict[str, np.ndarray],
    btc8: dict[str, np.ndarray] | None,
    funding: dict[int, float] | None,
    start: int,
    end: int,
    capital: float = 100.0,
) -> dict[str, Any]:
    """Simula [start, end) con equity compuesta. ``eth1``: velas de 1 h (t, o, h, l, c);
    ``btc8``: velas de 8 h de BTC alineadas por t; ``funding``: {época s: tasa}."""
    e8 = to_8h(eth1["t"], eth1["o"], eth1["h"], eth1["l"], eth1["c"])
    t8, c8 = e8["t"], e8["c"]
    em, at = ema(c8, spec.ema_n), atr(e8["h"], e8["l"], c8, spec.atr_n)
    vo = vol(c8, spec.vol_n, spec.ann)
    if spec.btc_filter and btc8 is not None:
        bmap = dict(
            zip(btc8["t"].tolist(), (btc8["c"] > ema(btc8["c"], spec.ema_n)).tolist(), strict=True)
        )
        btc_ok = np.array([bool(bmap.get(int(x), False)) for x in t8])
    else:
        btc_ok = np.ones(t8.size, dtype=bool)
    enter = (c8 > em + spec.band_in * at) & btc_ok
    leave = (c8 < em - spec.band_out * at) | ~btc_ok
    fund = funding or {}
    cash, qty, epx, stop, best = capital, 0.0, 0.0, np.nan, np.nan
    armed, pend = True, None
    trades: list[dict[str, Any]] = []
    eq_close: list[tuple[int, float]] = []
    eq_low: list[float] = []
    cur: dict[str, Any] = {}
    for i in range(t8.size - 1):
        if t8[i] < start - H8:
            continue
        if t8[i] >= end:
            break
        # 1) Ejecución pendiente en la apertura de esta vela (decidida al cierre anterior)
        if pend is not None and t8[i] >= start:
            kind, q, st0 = pend
            px = e8["o"][i]
            if kind == "open":
                epx = px * (1 + spec.slip)
                qty, stop, best = q, st0, c8[i - 1]
                cash -= qty * epx * spec.fee
                cur = {
                    "stop0": st0,
                    "equity_at_entry": cash + qty * 0.0,
                    "entry_ts": int(t8[i]),
                    "entry_px": epx,
                    "qty": qty,
                    "fees": qty * epx * spec.fee,
                    "funding": 0.0,
                    "mae": 0.0,
                    "mfe": 0.0,
                    "signal_bar": i - 1,
                }
            else:
                xpx = px * (1 - spec.slip)
                cash += qty * (xpx - epx) - qty * xpx * spec.fee
                cur |= {"exit_ts": int(t8[i]), "exit_px": xpx, "reason": "senal"}
                cur["fees"] += qty * xpx * spec.fee
                trades.append(cur)
                qty, cur = 0.0, {}
        pend = None
        # 2) Dentro de la vela: funding por hora de liquidación y stop con velas de 1 h
        low_eq = cash + qty * (e8["l"][i] - epx) if qty else cash
        if qty and t8[i] >= start:
            for j in range(e8["i0"][i], e8["i0"][i] + 8):
                ts = int(eth1["t"][j])
                if spec.funding and ts in fund and ts != cur["entry_ts"]:  # la de la entrada no
                    f = qty * eth1["o"][j] * fund[ts]
                    cash -= f
                    cur["funding"] += f
                lo_j = eth1["l"][j] if spec.intrabar else e8["l"][i]
                cur["mae"] = min(cur["mae"], lo_j / epx - 1)
                cur["mfe"] = max(cur["mfe"], eth1["h"][j] / epx - 1)
                if np.isfinite(stop) and lo_j <= stop:
                    xpx = min(eth1["o"][j], stop) * (1 - spec.slip)
                    cash += qty * (xpx - epx) - qty * xpx * spec.fee
                    cur |= {"exit_ts": ts, "exit_px": xpx, "reason": "stop"}
                    cur["fees"] += qty * xpx * spec.fee
                    trades.append(cur)
                    qty, cur, armed = 0.0, {}, False
                    break
        mark = cash + qty * (c8[i] - epx) if qty else cash
        if t8[i] >= start:
            eq_close.append((int(t8[i]), mark))
            eq_low.append(min(low_eq, mark))
        # 3) Decisión al cierre de la vela i
        if not enter[i]:
            armed = True
        if qty:
            best = max(best, c8[i])
            if np.isfinite(at[i]):
                stop = max(stop, best - spec.stop_k * at[i])
            if leave[i]:
                pend = ("close", 0.0, np.nan)
        elif enter[i] and armed and np.isfinite(vo[i]) and vo[i] > 0:
            if i in spec.blocked_entries:  # reejecución sin esta entrada
                armed = not spec.block_episode  # episodio: no reentra hasta que la señal se apague
            else:
                ex = min(spec.max_expo, spec.vol_target / vo[i]) * spec.k
                pend = ("open", mark * ex / c8[i], c8[i] - spec.stop_k * at[i])
                armed = False
    for tr in trades:
        tr["net"] = tr["qty"] * (tr["exit_px"] - tr["entry_px"]) - tr["fees"] - tr["funding"]
    return {
        "trades": trades,
        "eq_close": eq_close,
        "eq_low": eq_low,
        "final": eq_close[-1][1] if eq_close else capital,
        "open_qty": qty,
    }


def metrics(res: dict[str, Any], capital: float = 100.0) -> dict[str, Any]:
    ec = np.array([v for _t, v in res["eq_close"]])
    el = np.array(res["eq_low"])
    t = np.array([x for x, _v in res["eq_close"]])
    if ec.size < 4:
        return {}
    days = (t[-1] - t[0]) / 86400
    daily = ec[(t + H8) % 86400 == 0]  # cierres a las 00:00
    r = np.diff(np.log(daily))
    peak = np.maximum.accumulate(ec)
    nets = np.array([x["net"] for x in res["trades"]])
    return {
        "final": float(ec[-1]),
        "cagr": float((ec[-1] / capital) ** (365 / days) - 1),
        "sharpe": float(r.mean() / r.std(ddof=1) * np.sqrt(365))
        if r.size > 2 and r.std() > 0
        else None,
        "max_dd_intrabar": float(np.max(1 - el / np.maximum.accumulate(np.maximum(ec, el)))),
        "max_dd_close": float(np.max(1 - ec / peak)),
        "trades": len(res["trades"]),
        "winners": int((nets > 0).sum()),
        "net": float(nets.sum()),
        "fees": float(sum(x["fees"] for x in res["trades"])),
        "funding": float(sum(x["funding"] for x in res["trades"])),
        "stops": int(sum(x["reason"] == "stop" for x in res["trades"])),
    }

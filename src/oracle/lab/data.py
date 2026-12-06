"""Datos del laboratorio: velas de 1 min con flujo tomador y etiquetas de contrato.

Velas de 1 min construidas SOLO desde velas de 1 s con operaciones (equivalentes a las velas de
1 min publicadas por Binance: AUD-0007 y AUD-0008). Todas las columnas son calculables también
desde las velas de 1 min publicadas, que es lo único disponible en la reserva de confirmación y en
la prueba prospectiva.

Etiquetas (resultado del contrato visto como CALL: CALL_WIN si el precio final > inicial):

* **MA0** (primaria del programa, DEC-033): contrato alineado al minuto con latencia 0. Entrada =
  apertura de la vela que empieza en ``signal_ts`` (primera operación ≥ signal_ts); liquidación =
  cierre de la vela que termina en ``signal_ts + h`` (última operación < T_x). Precios
  redondeados a 0,01; iguales → TIE; vela ausente → NOT_EVALUABLE. Calculable con velas de 1 min.
* **L1** (robustez): DEC-027 con latencia 1 s y referencias estrictas, desde velas de 1 s
  (``oracle.simulation.engine``). Solo existe donde hay velas de 1 s (hasta 2025-02-18).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import polars as pl

from oracle.domain import UseCase
from oracle.simulation.engine import TimingSpec, contract_table
from oracle.simulation.second_prices import SecondPrices
from oracle.workspace import Workspace

HORIZONS = (60, 300, 900)
L1_TIMING = TimingSpec(
    latencies=(1,),
    horizons=HORIZONS,
    entry_max_age_s=5,
    settle_max_age_s={60: 5, 300: 10, 900: 20},
    decimals=2,
)
# Periodos del programa (DEC-031/DEC-033). Meses de datasets de 1 s que carga cada uno.
PERIOD_MONTHS: dict[str, tuple[str, str]] = {
    "DISCOVERY": ("2022-01", "2023-12"),
    "SCREENING": ("2024-01", "2025-02"),
}
MINUTE_COLUMNS = (
    "ts_open",
    "open",
    "high",
    "low",
    "close",
    "volume_base",
    "volume_quote",
    "n_trades",
    "taker_buy_base",
    "taker_buy_quote",
)


def minute_frame(sec: pl.DataFrame) -> pl.DataFrame:
    """Velas de 1 min desde velas de 1 s CON operaciones (sin relleno de minutos vacíos)."""
    d = sec.filter(pl.col("n_trades") > 0).sort("ts_open")
    return (
        d.group_by_dynamic("ts_open", every="1m", closed="left", label="left")
        .agg(
            pl.col("open").first(),
            pl.col("high").max(),
            pl.col("low").min(),
            pl.col("close").last(),
            pl.col("volume_base").sum(),
            pl.col("volume_quote").sum(),
            pl.col("n_trades").sum(),
            pl.col("taker_buy_base").sum(),
            pl.col("taker_buy_quote").sum(),
        )
        .select(MINUTE_COLUMNS)
    )


def ma0_outcomes(ts_open: pl.Series, open_: np.ndarray, close: np.ndarray, h: int) -> np.ndarray:
    """Resultado MA0 para la decisión al cierre de cada vela (ver docstring del módulo)."""
    if h % 60:
        raise ValueError("MA0 requiere horizontes múltiplos de 60 s")
    minute = (ts_open.dt.epoch("s") // 60).to_numpy().astype(np.int64)
    if minute.size > 1 and (np.diff(minute) <= 0).any():
        raise ValueError("velas no ordenadas o duplicadas")
    k = h // 60
    out = np.full(minute.size, "NOT_EVALUABLE", dtype=object)
    i_e = np.searchsorted(minute, minute + 1)
    i_x = np.searchsorted(minute, minute + k)
    je, jx = np.clip(i_e, 0, minute.size - 1), np.clip(i_x, 0, minute.size - 1)
    ok = (
        (i_e < minute.size)
        & (i_x < minute.size)
        & (minute[je] == minute + 1)
        & (minute[jx] == minute + k)
    )
    e = np.round(open_[je], 2)
    x = np.round(close[jx], 2)
    out[ok & (x > e)] = "CALL_WIN"
    out[ok & (x < e)] = "PUT_WIN"
    out[ok & (x == e)] = "TIE"
    return out


@dataclass(frozen=True)
class MonthRef:
    month: str  # "YYYY-MM"
    dataset_id: str


def month_refs(inputs_file: Path, asset: str, period: str) -> list[MonthRef]:
    lo, hi = PERIOD_MONTHS[period]
    d = json.loads(inputs_file.read_text(encoding="utf-8"))
    refs = [MonthRef(m["first"][:7], m["dataset_id"]) for m in d["assets"][asset]]
    sel = [r for r in refs if lo <= r.month <= hi]
    expected = [str(m) for m in np.arange(np.datetime64(lo), np.datetime64(hi) + 1)]
    if [r.month for r in sel] != expected:
        raise RuntimeError(f"{asset}/{period}: meses incompletos")
    return sel


def build_period(ws: Workspace, refs: list[MonthRef], *, with_l1: bool = True) -> pl.DataFrame:
    """Velas de 1 min y etiquetas L1 de los meses dados (más la hora siguiente de cada mes, solo
    dentro del mismo periodo). Las etiquetas MA0 se calculan después sobre el periodo completo."""

    def load(r: MonthRef) -> pl.DataFrame:
        return ws.datasets.load(
            r.dataset_id, holdout="exclude", purpose="research", use=UseCase.HISTORICAL_RESEARCH
        )

    parts: list[pl.DataFrame] = []
    nxt = load(refs[0])
    for k in range(len(refs)):
        cur = nxt
        nxt = load(refs[k + 1]) if k + 1 < len(refs) else cur.head(0)
        if cur.filter(pl.col("n_trades") > 0).height == 0:
            continue
        mf = minute_frame(cur)
        if with_l1:
            head = nxt.filter(
                pl.col("ts_open") < cur.get_column("ts_open").max() + pl.duration(hours=1)
            )
            prices = SecondPrices.from_klines(pl.concat([cur, head]) if head.height else cur)
            dec = (mf.get_column("ts_open").dt.epoch("s") + 60).to_numpy().astype(np.int64)
            tab = contract_table(prices, dec, L1_TIMING)
            mf = mf.with_columns(
                pl.Series(f"out_l1_{h}", tab.outcome[(1, h, "STRICT")].astype(str))
                for h in HORIZONS
            )
        parts.append(mf)
    out = pl.concat(parts)
    ts = out.get_column("ts_open")
    if not ts.is_sorted() or ts.n_unique() != out.height:
        raise RuntimeError("velas de 1 min no ordenadas o duplicadas")
    return with_ma0(out)


def with_ma0(frame: pl.DataFrame) -> pl.DataFrame:
    o = frame.get_column("open").to_numpy().astype(float)
    c = frame.get_column("close").to_numpy().astype(float)
    ts = frame.get_column("ts_open")
    return frame.with_columns(
        pl.Series(f"out_ma0_{h}", ma0_outcomes(ts, o, c, h).astype(str)) for h in HORIZONS
    )


def lab_frame(
    ws: Workspace, root: Path, asset: str, period: str, *, refresh: bool = False
) -> pl.DataFrame:
    """Marco del laboratorio para un activo y periodo, con caché en data/derived/lab."""
    cache = root / "data" / "derived" / "lab" / f"{asset}_{period}.parquet"
    if cache.exists() and not refresh:
        return pl.read_parquet(cache)
    refs = month_refs(root / "experiments" / "results" / "EXP-0004_inputs.json", asset, period)
    df = build_period(ws, refs).with_columns(pl.lit(asset).alias("asset"))
    cache.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(cache)
    return df

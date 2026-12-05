"""Núcleo de evaluación de contratos para decisiones tomadas al cierre de velas de 1 min.

Para cada instante de decisión D (segundo entero = cierre de la vela de señal) y latencia L:
    T_e = D + L                     instante de entrada
    entrada (STRICT)  = primera operación con ts >= T_e, si existe en [T_e, T_e + a_e)
    entrada (VWAP5)   = VWAP de las operaciones en [T_e, T_e + 5 s)
    T_x = T_e + h                   vencimiento
    liquidación (STRICT) = última operación con ts < T_x, si existe en [T_x − a_h, T_x)
    liquidación (VWAP5)  = VWAP de las operaciones en [T_x − 5 s, T_x)
    resultado = comparación de precios redondeados (CALL_WIN / PUT_WIN / TIE / NOT_EVALUABLE)
La entrada es "posible" si existe el precio de entrada STRICT (se sabe a lo sumo a_e s después de
T_e). Ningún cálculo usa información posterior a T_x para el resultado ni posterior a T_e + a_e
para la selección.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from oracle.labels.contract import outcomes_from_prices
from oracle.simulation.second_prices import SecondPrices
from oracle.simulation.selection import select_non_overlapping

VWAP_WINDOW_S = 5


@dataclass(frozen=True)
class TimingSpec:
    latencies: tuple[int, ...]
    horizons: tuple[int, ...]
    entry_max_age_s: int
    settle_max_age_s: dict[int, int]
    decimals: int


@dataclass
class ContractTable:
    """Resultados por decisión. Claves: (L,) → disponibilidad; (L, h, ref) → resultados/precios."""

    decision_ts: np.ndarray
    entry_available: dict[int, np.ndarray]
    outcome: dict[tuple[int, int, str], np.ndarray]
    entry_price: dict[int, np.ndarray]
    settle_price: dict[tuple[int, int], np.ndarray]


def contract_table(
    prices: SecondPrices, decision_ts: np.ndarray, timing: TimingSpec
) -> ContractTable:
    d = np.asarray(decision_ts, dtype=np.int64)
    avail: dict[int, np.ndarray] = {}
    outc: dict[tuple[int, int, str], np.ndarray] = {}
    e_price: dict[int, np.ndarray] = {}
    s_price: dict[tuple[int, int], np.ndarray] = {}
    for lat in timing.latencies:
        te = d + lat
        e_first = prices.first_at_or_after(te, timing.entry_max_age_s)
        e_vwap = prices.vwap(te, te + VWAP_WINDOW_S)
        avail[lat] = np.isfinite(e_first)
        e_price[lat] = e_first
        for h in timing.horizons:
            tx = te + h
            s_last = prices.last_strictly_before(tx, timing.settle_max_age_s[h])
            s_vwap = prices.vwap(tx - VWAP_WINDOW_S, tx)
            outc[(lat, h, "STRICT")] = outcomes_from_prices(e_first, s_last, timing.decimals)[
                0
            ].astype(str)
            outc[(lat, h, "VWAP5")] = outcomes_from_prices(e_vwap, s_vwap, timing.decimals)[
                0
            ].astype(str)
            s_price[(lat, h)] = s_last
    return ContractTable(d, avail, outc, e_price, s_price)


def concat_tables(tables: list[ContractTable]) -> ContractTable:
    first = tables[0]
    return ContractTable(
        decision_ts=np.concatenate([t.decision_ts for t in tables]),
        entry_available={
            k: np.concatenate([t.entry_available[k] for t in tables]) for k in first.entry_available
        },
        outcome={k: np.concatenate([t.outcome[k] for t in tables]) for k in first.outcome},
        entry_price={
            k: np.concatenate([t.entry_price[k] for t in tables]) for k in first.entry_price
        },
        settle_price={
            k: np.concatenate([t.settle_price[k] for t in tables]) for k in first.settle_price
        },
    )


def select_trades(
    direction: np.ndarray,
    table: ContractTable,
    latency: int,
    horizon: int,
    full_frequency: bool = False,
) -> np.ndarray:
    """Índices (ordenados) de las decisiones convertidas en contratos simulados."""
    dirs = np.asarray(direction, dtype=object)
    cand = np.flatnonzero(np.isin(dirs, ["CALL", "PUT"]))
    if full_frequency:
        return np.asarray(cand[table.entry_available[latency][cand]], dtype=np.int64)
    entry = table.decision_ts[cand] + latency
    sel = select_non_overlapping(entry, entry + horizon, table.entry_available[latency][cand])
    return np.asarray(cand[sel], dtype=np.int64)

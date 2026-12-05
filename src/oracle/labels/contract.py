"""Etiquetado de contratos binarios hipotéticos con reglas contractuales explícitas.

Para cada instante de decisión ``t``:

* apertura objetivo   ``t_e = t + latencia``
* vencimiento objetivo ``t_x = t_e + horizonte``
* precio de entrada   = observación elegida en ``t_e`` según ``entry_rule``
* precio de liquidación = observación elegida en ``t_x`` según ``settlement_rule``
* ambos se redondean a ``price_decimals`` (precisión contractual) y se comparan:
  mayor => CALL_WIN, menor => PUT_WIN, igual => TIE.
* Si falta la observación o su antigüedad respecto del instante objetivo supera
  ``max_staleness_seconds`` => NOT_EVALUABLE. Nunca se rellena ni interpola.

Cada etiqueta registra ``label_start`` (decisión) y ``label_end`` (momento en que se conoce el
precio de liquidación): son los intervalos necesarios para purga y embargo en la validación
cronológica, porque las etiquetas de decisiones cercanas se solapan.

Importante: una etiqueta reconstruida con velas es APPROXIMATE_BAR y no puede presentarse como
liquidación exacta. En el dominio REAL no existe contrato: estas etiquetas son un *contrato de
referencia* de investigación, no la liquidación de ninguna plataforma.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

import numpy as np
import polars as pl

from oracle.domain import LabelResolution, Market, Outcome, PriceSelectionRule
from oracle.schemas import OTC_QUOTES, REAL_BARS, REAL_QUOTES, REAL_TRADES, TS, TableSchema


@dataclass(frozen=True)
class ContractSpec:
    market: Market
    horizon_seconds: int
    entry_latency_seconds: float
    max_staleness_seconds: float
    price_decimals: int
    entry_rule: PriceSelectionRule = PriceSelectionRule.LAST_AT_OR_BEFORE
    settlement_rule: PriceSelectionRule = PriceSelectionRule.LAST_AT_OR_BEFORE

    def __post_init__(self) -> None:
        if self.horizon_seconds <= 0:
            raise ValueError("horizonte debe ser positivo")
        if self.entry_latency_seconds < 0:
            raise ValueError("latencia no puede ser negativa")
        if not 0 < self.max_staleness_seconds < self.horizon_seconds:
            raise ValueError("max_staleness_seconds debe estar en (0, horizonte)")
        if not 0 <= self.price_decimals <= 10:
            raise ValueError("price_decimals fuera de rango")


@dataclass(frozen=True)
class PriceSeries:
    """Serie de precios de un único activo y dominio, con su resolución declarada."""

    frame: pl.DataFrame  # columnas: ts (Datetime us UTC), price (Float64); ordenada por ts
    market: Market
    asset: str
    resolution: LabelResolution
    description: str


def price_series(df: pl.DataFrame, schema: TableSchema) -> PriceSeries:
    """Extrae la serie de precios adecuada para etiquetar a partir de una tabla normalizada."""
    if df.height == 0:
        raise ValueError("tabla vacía")
    assets = df.get_column("asset").unique().to_list()
    if len(assets) != 1:
        raise ValueError(f"la serie debe contener un único activo; encontrado {assets}")
    if schema is REAL_TRADES:
        frame = df.select("ts", "price")
        res, desc = LabelResolution.EXACT_TICK, "último precio negociado (operaciones individuales)"
    elif schema is REAL_QUOTES:
        frame = df.select("ts", ((pl.col("bid") + pl.col("ask")) / 2).alias("price"))
        res, desc = LabelResolution.EXACT_TICK, "mid-price (bid+ask)/2 por cotización"
    elif schema is OTC_QUOTES:
        frame = df.select("ts", pl.col("quote").alias("price"))
        res, desc = (
            LabelResolution.EXACT_TICK,
            "cotización de plataforma OTC (no liquidación acreditada)",
        )
    elif schema is REAL_BARS:
        frame = df.select(pl.col("ts_open").alias("ts"), pl.col("open").alias("price"))
        res = LabelResolution.APPROXIMATE_BAR
        desc = "apertura de vela como aproximación del primer precio >= instante (APROXIMADO)"
    else:
        raise ValueError(f"esquema no soportado para etiquetas: {schema.name}")
    if frame.get_column("ts").dtype != TS:
        raise ValueError("ts debe ser Datetime(us, UTC)")
    frame = frame.sort("ts", maintain_order=True)
    return PriceSeries(frame, schema.market, str(assets[0]), res, desc)


def decision_grid(start: datetime, end: datetime, every_seconds: int) -> pl.DataFrame:
    """Rejilla regular de instantes de decisión [start, end) en UTC."""
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("start/end deben llevar zona horaria UTC")
    s = pl.datetime_range(
        start,
        end,
        interval=f"{every_seconds}s",
        closed="left",
        time_unit="us",
        time_zone="UTC",
        eager=True,
    )
    return pl.DataFrame({"decision_ts": s})


def _select(
    prices: pl.DataFrame,
    targets: pl.DataFrame,
    target_col: str,
    rule: PriceSelectionRule,
    prefix: str,
) -> pl.DataFrame:
    if rule is PriceSelectionRule.LAST_AT_OR_BEFORE:
        right = prices.unique("ts", keep="last", maintain_order=True)
        strategy: Literal["backward", "forward"] = "backward"
    else:
        right = prices.unique("ts", keep="first", maintain_order=True)
        strategy = "forward"
    right = right.select(
        pl.col("ts").alias(f"{prefix}_obs_ts"), pl.col("price").alias(f"{prefix}_price")
    )
    return targets.join_asof(
        right, left_on=target_col, right_on=f"{prefix}_obs_ts", strategy=strategy
    )


def label_contracts(
    series: PriceSeries, decisions: pl.DataFrame, spec: ContractSpec
) -> pl.DataFrame:
    """Etiqueta cada decisión. ``decisions`` debe tener la columna ``decision_ts``."""
    if series.market is not spec.market:
        raise ValueError(
            f"dominio de la serie ({series.market}) distinto del contrato ({spec.market})"
        )
    if "decision_ts" not in decisions.columns or decisions.schema["decision_ts"] != TS:
        raise ValueError("decisions requiere la columna decision_ts de tipo Datetime(us, UTC)")

    lat_us = round(spec.entry_latency_seconds * 1_000_000)
    hor_us = spec.horizon_seconds * 1_000_000
    stale_us = round(spec.max_staleness_seconds * 1_000_000)
    scale = 10**spec.price_decimals

    base = (
        decisions.select("decision_ts")
        .sort("decision_ts")
        .with_columns(
            (pl.col("decision_ts") + pl.duration(microseconds=lat_us)).alias("entry_target_ts")
        )
        .with_columns(
            (pl.col("entry_target_ts") + pl.duration(microseconds=hor_us)).alias("expiry_target_ts")
        )
    )
    base = _select(series.frame, base, "entry_target_ts", spec.entry_rule, "entry")
    base = base.sort("expiry_target_ts")
    base = _select(series.frame, base, "expiry_target_ts", spec.settlement_rule, "settle")
    base = base.sort("decision_ts")

    def _age(obs: str, target: str) -> pl.Expr:
        return (pl.col(obs).dt.epoch("us") - pl.col(target).dt.epoch("us")).abs()

    entry_ok = pl.col("entry_price").is_not_null() & (
        _age("entry_obs_ts", "entry_target_ts") <= stale_us
    )
    settle_ok = pl.col("settle_price").is_not_null() & (
        _age("settle_obs_ts", "expiry_target_ts") <= stale_us
    )
    e_int = (pl.col("entry_price") * scale).round(0).cast(pl.Int64)
    s_int = (pl.col("settle_price") * scale).round(0).cast(pl.Int64)

    out = (
        base.with_columns(
            (s_int - e_int).alias("move_ticks"),
            (entry_ok & settle_ok).alias("_ok"),
        )
        .with_columns(
            pl.when(~pl.col("_ok"))
            .then(pl.lit(Outcome.NOT_EVALUABLE.value))
            .when(pl.col("move_ticks") > 0)
            .then(pl.lit(Outcome.CALL_WIN.value))
            .when(pl.col("move_ticks") < 0)
            .then(pl.lit(Outcome.PUT_WIN.value))
            .otherwise(pl.lit(Outcome.TIE.value))
            .alias("outcome"),
            pl.when(pl.col("_ok")).then(pl.col("move_ticks")).otherwise(None).alias("move_ticks"),
            pl.col("decision_ts").alias("label_start"),
            pl.max_horizontal("expiry_target_ts", "settle_obs_ts").alias("label_end"),
        )
        .drop("_ok")
    )

    return out.with_columns(
        pl.lit(spec.market.value).alias("market"),
        pl.lit(series.asset).alias("asset"),
        pl.lit(spec.horizon_seconds, dtype=pl.Int32).alias("horizon_seconds"),
        pl.lit(series.resolution.value).alias("resolution"),
    )


def outcome_counts(labels: pl.DataFrame) -> dict[str, int]:
    counts = {o.value: 0 for o in Outcome}
    for row in labels.group_by("outcome").len().iter_rows():
        counts[str(row[0])] = int(row[1])
    return counts


def outcomes_from_prices(
    entry: np.ndarray, settle: np.ndarray, decimals: int
) -> tuple[np.ndarray, np.ndarray]:
    """Resultado contractual a partir de precios ya seleccionados (NaN ⇒ NOT_EVALUABLE).

    Misma regla de redondeo y comparación que ``label_contracts``; para análisis de sensibilidad
    con referencias de precio alternativas (mediana, VWAP...), que NO son liquidaciones.
    """
    e = np.asarray(entry, dtype=float)
    s = np.asarray(settle, dtype=float)
    if e.shape != s.shape:
        raise ValueError("entry y settle deben tener la misma forma")
    scale = 10.0**decimals
    ok = np.isfinite(e) & np.isfinite(s)
    move = np.full(e.shape, np.nan)
    move[ok] = np.round(s[ok] * scale) - np.round(e[ok] * scale)
    out = np.full(e.shape, Outcome.NOT_EVALUABLE.value, dtype=object)
    out[ok & (move > 0)] = Outcome.CALL_WIN.value
    out[ok & (move < 0)] = Outcome.PUT_WIN.value
    out[ok & (move == 0)] = Outcome.TIE.value
    return out, move

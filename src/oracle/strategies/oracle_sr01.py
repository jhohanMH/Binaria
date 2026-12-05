"""ORACLE-SR-01 — Volatility-Normalized Shock & Recovery Reversal (hipótesis H-016).

Definiciones (vela de 1 min t, CERRADA; todas las magnitudes usan solo velas <= t):
    r_k              = ln(C_k / C_{k−1})
    sigma_pre        = std(r_{t−64}, …, r_{t−5})              60 retornos, ddof = 1
    L5, H5           = min(L_{t−4..t}), max(H_{t−4..t})
    down_shock_z     = ln(L5 / C_{t−5}) / (sigma_pre·√5)
    up_shock_z       = ln(H5 / C_{t−5}) / (sigma_pre·√5)
    recovery_frac    = (C_t − L5) / (C_{t−5} − L5)            solo si C_{t−5} > L5
    retracement_frac = (H5 − C_t) / (H5 − C_{t−5})            solo si H5 > C_{t−5}
    CALL  ⇔ válido ∧ down_shock_z <= −z* ∧ recovery_frac >= ρ ∧ C_t > C_{t−1}
    PUT   ⇔ válido ∧ up_shock_z >= z*   ∧ retracement_frac >= ρ ∧ C_t < C_{t−1}
    CALL ∧ PUT ⇒ ABSTAIN (ambigua);  no válido ⇒ ABSTAIN.
"válido": las 66 velas t−65..t existen y son minutos consecutivos (sin huecos), sigma_pre es
finita y > 0, y todas las magnitudes son finitas. La señal se conoce al cierre de la vela t
(``signal_ts = ts_open_t + 60 s``); la entrada ocurre después (DEC-027).
"""

from __future__ import annotations

import math
from datetime import date
from pathlib import Path
from typing import Literal

import polars as pl
import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

LOOKBACK_BARS = 66  # t−65 … t (C_{t−65} es necesario para r_{t−64})
NO_RECOVERY = "SHOCK_WITHOUT_RECOVERY_OR_CONFIRMATION"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TimingCfg(_Strict):
    primary_latency_seconds: int = Field(ge=0)
    latency_sensitivity_seconds: list[int]
    entry_reference: Literal["FIRST_AT_OR_AFTER"]
    entry_max_age_seconds: int = Field(ge=1)
    settlement_reference: Literal["LAST_STRICTLY_BEFORE"]
    settlement_max_age_seconds: dict[int, int]
    reference_sensitivity: Literal["VWAP_5S"]
    price_decimals: int = Field(ge=0, le=8)


class SelectionCfg(_Strict):
    policy: Literal["NON_OVERLAPPING_FIRST_COME"]
    secondary_full_frequency: bool


class PayoutCfg(_Strict):
    scenarios_net: list[float]
    primary_net: float
    tie_rules: list[Literal["REFUND", "LOSS"]]
    primary_tie_rule: Literal["REFUND", "LOSS"]


class RegimeCfg(_Strict):
    window_days: int = Field(ge=1)
    min_coverage_fraction: float = Field(gt=0, le=1)
    bounds_percentile: dict[Literal["LOW", "NORMAL", "HIGH"], float]


class BootstrapCfg(_Strict):
    unit: Literal["DAY"]
    replications: int = Field(ge=100)
    seed: int


class StatsCfg(_Strict):
    alpha_familywise: float = Field(gt=0, lt=1)
    family: str
    correction: Literal["HOLM"]
    bootstrap: BootstrapCfg
    random_benchmark_replications: int = Field(ge=100)


class SR01Config(_Strict):
    strategy_id: Literal["ORACLE-SR-01"]
    version: str
    hypothesis_id: str
    assets: list[str]
    bar_seconds: Literal[60]
    sigma_window_returns: int = Field(ge=2)
    shock_bars: int = Field(ge=1)
    shock_z_threshold: float = Field(gt=0)
    recovery_threshold: float = Field(ge=0, le=1)
    require_confirmation_bar: bool
    horizons_seconds: list[int]
    primary_horizon_seconds: int
    timing: TimingCfg
    selection: SelectionCfg
    payout: PayoutCfg
    regime: RegimeCfg
    periods: dict[Literal["DEVELOPMENT", "VALIDATION", "ADDITIONAL"], tuple[date, date]]
    statistics: StatsCfg

    @model_validator(mode="after")
    def _coherent(self) -> SR01Config:
        if self.primary_horizon_seconds not in self.horizons_seconds:
            raise ValueError("el horizonte primario debe estar entre los horizontes")
        if set(self.timing.settlement_max_age_seconds) != set(self.horizons_seconds):
            raise ValueError("falta antigüedad máxima de liquidación para algún horizonte")
        if self.payout.primary_net not in self.payout.scenarios_net:
            raise ValueError("el pago primario debe estar entre los escenarios")
        if self.sigma_window_returns != 60 or self.shock_bars != 5:
            # El índice LOOKBACK_BARS y las fórmulas documentadas asumen 60 y 5.
            raise ValueError("SR-01 v1 está definida para 60 retornos y 5 velas de shock")
        return self


def load_sr01_config(path: Path | str) -> SR01Config:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return SR01Config.model_validate(data)


def _contiguous_window() -> pl.Expr:
    """True si las 66 velas t−65..t son minutos consecutivos (requiere ts_open único y ordenado)."""
    minute = pl.col("ts_open").dt.epoch("s") // 60
    return (minute - minute.shift(LOOKBACK_BARS - 1)) == (LOOKBACK_BARS - 1)


def sr01_signals(
    bars: pl.DataFrame, cfg: SR01Config, *, low_col: str = "low", high_col: str = "high"
) -> pl.DataFrame:
    """Señales SR-01 por vela cerrada. ``low_col``/``high_col`` permiten diagnósticos de robustez
    (p. ej. ``min_close_1s``) SIN cambiar la estrategia primaria."""
    for col in ("ts_open", "close", low_col, high_col):
        if col not in bars.columns:
            raise ValueError(f"falta la columna {col}")
    ts = bars.get_column("ts_open")
    if ts.n_unique() != bars.height or not ts.is_sorted():
        raise ValueError("ts_open debe ser único y creciente")
    z, rho, k = cfg.shock_z_threshold, cfg.recovery_threshold, cfg.shock_bars
    c = pl.col("close")
    r = (c / c.shift(1)).log()
    sigma = r.rolling_std(cfg.sigma_window_returns, ddof=1).shift(k)
    c_lag = c.shift(k)
    l5 = pl.col(low_col).rolling_min(k)
    h5 = pl.col(high_col).rolling_max(k)
    denom = pl.col("sigma_pre") * math.sqrt(k)
    df = (
        bars.select("ts_open", "close", low_col, high_col)
        .with_columns(
            sigma.alias("sigma_pre"),
            c_lag.alias("c_lag5"),
            l5.alias("l5"),
            h5.alias("h5"),
            _contiguous_window().fill_null(False).alias("window_ok"),
            (c > c.shift(1)).alias("conf_up"),
            (c < c.shift(1)).alias("conf_down"),
        )
        .with_columns(
            ((pl.col("l5") / pl.col("c_lag5")).log() / denom).alias("down_shock_z"),
            ((pl.col("h5") / pl.col("c_lag5")).log() / denom).alias("up_shock_z"),
            pl.when(pl.col("c_lag5") > pl.col("l5"))
            .then((pl.col("close") - pl.col("l5")) / (pl.col("c_lag5") - pl.col("l5")))
            .otherwise(None)
            .alias("recovery_fraction"),
            pl.when(pl.col("h5") > pl.col("c_lag5"))
            .then((pl.col("h5") - pl.col("close")) / (pl.col("h5") - pl.col("c_lag5")))
            .otherwise(None)
            .alias("retracement_fraction"),
        )
    )
    # Finitud explícita: en polars NaN compara como mayor que cualquier número (NaN >= x es True),
    # así que un precio NaN podría pasar una condición. Toda magnitud usada debe ser finita.
    valid = (
        pl.col("window_ok")
        & pl.col("close").is_finite()
        & pl.col("close").shift(1).is_finite()
        & pl.col("c_lag5").is_finite()
        & pl.col("l5").is_finite()
        & pl.col("h5").is_finite()
        & pl.col("sigma_pre").is_not_null()
        & pl.col("sigma_pre").is_finite()
        & (pl.col("sigma_pre") > 0)
        & pl.col("down_shock_z").is_finite()
        & pl.col("up_shock_z").is_finite()
    ).fill_null(False)
    conf_up = pl.col("conf_up") if cfg.require_confirmation_bar else pl.lit(True)
    conf_dn = pl.col("conf_down") if cfg.require_confirmation_bar else pl.lit(True)
    rec_ok = pl.col("recovery_fraction").is_finite() & (pl.col("recovery_fraction") >= rho)
    ret_ok = pl.col("retracement_fraction").is_finite() & (pl.col("retracement_fraction") >= rho)
    call = (valid & (pl.col("down_shock_z") <= -z) & rec_ok & conf_up).fill_null(False)
    put = (valid & (pl.col("up_shock_z") >= z) & ret_ok & conf_dn).fill_null(False)
    shock_dn = (valid & (pl.col("down_shock_z") <= -z)).fill_null(False)
    shock_up = (valid & (pl.col("up_shock_z") >= z)).fill_null(False)
    return df.with_columns(
        valid.alias("valid"),
        call.alias("call"),
        put.alias("put"),
        shock_dn.alias("shock_down"),
        shock_up.alias("shock_up"),
    ).with_columns(
        pl.when(pl.col("call") & ~pl.col("put"))
        .then(pl.lit("CALL"))
        .when(pl.col("put") & ~pl.col("call"))
        .then(pl.lit("PUT"))
        .otherwise(None)
        .alias("direction"),
        pl.when(~pl.col("valid"))
        .then(pl.lit("INVALID_DATA"))
        .when(pl.col("call") & pl.col("put"))
        .then(pl.lit("AMBIGUOUS"))
        .when(pl.col("call") | pl.col("put"))
        .then(pl.lit("SIGNAL"))
        .when(pl.col("shock_down") | pl.col("shock_up"))
        .then(pl.lit(NO_RECOVERY))
        .otherwise(pl.lit("NO_SHOCK"))
        .alias("status"),
        (pl.col("ts_open") + pl.duration(seconds=60)).alias("signal_ts"),
    )


def simple_reversal_directions(sig: pl.DataFrame) -> pl.Series:
    """Benchmark B3: reversión simple tras el shock, SIN confirmación de recuperación."""
    out = sig.select(
        pl.when(pl.col("shock_down") & ~pl.col("shock_up"))
        .then(pl.lit("CALL"))
        .when(pl.col("shock_up") & ~pl.col("shock_down"))
        .then(pl.lit("PUT"))
        .otherwise(None)
        .alias("d")
    )
    return out.get_column("d")


def momentum5_directions(sig: pl.DataFrame, bars: pl.DataFrame) -> pl.Series:
    """Benchmark B2: momentum a 5 min (C_t frente a C_{t−5}) sobre las mismas velas válidas."""
    c = bars.get_column("close")
    lag = c.shift(5)
    df = pl.DataFrame({"valid": sig.get_column("valid"), "c": c, "lag": lag})
    out = df.select(
        pl.when(pl.col("valid") & (pl.col("c") > pl.col("lag")))
        .then(pl.lit("CALL"))
        .when(pl.col("valid") & (pl.col("c") < pl.col("lag")))
        .then(pl.lit("PUT"))
        .otherwise(None)
        .alias("d")
    )
    return out.get_column("d")

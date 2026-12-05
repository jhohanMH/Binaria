"""Pruebas de integridad de datos normalizados.

Los validadores NO modifican ni eliminan datos: solo informan. Cualquier corrección debe hacerse
explícitamente en un importador y producir una nueva versión del conjunto de datos.

Severidad:
* FAIL: el conjunto no es apto para investigación (estructura rota, precios imposibles,
  orden temporal roto, claves en conflicto, timestamps futuros...).
* WARN: anomalías que deben conocerse y cuantificarse (huecos, saltos, cotizaciones cruzadas
  esporádicas, datos obsoletos), pero que no invalidan el conjunto por sí solas.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

import numpy as np
import polars as pl

from oracle.domain import QualityStatus
from oracle.schemas import (
    OTC_CONTRACTS,
    OTC_QUOTES,
    REAL_BARS,
    REAL_FUNDING,
    REAL_QUOTES,
    REAL_TRADES,
    SchemaError,
    TableSchema,
    validate_frame,
)

_ORDER = {QualityStatus.PASS: 0, QualityStatus.WARN: 1, QualityStatus.FAIL: 2}


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: QualityStatus
    count: int
    detail: str
    examples: list[str] = field(default_factory=list)


@dataclass
class QualityReport:
    table: str
    n_rows: int
    time_start: str | None
    time_end: str | None
    checks: list[CheckResult]
    generated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    @property
    def status(self) -> QualityStatus:
        if not self.checks:
            return QualityStatus.PASS
        return max((c.status for c in self.checks), key=lambda s: _ORDER[s])

    def check(self, name: str) -> CheckResult:
        for c in self.checks:
            if c.name == name:
                return c
        raise KeyError(name)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status.value
        for c in d["checks"]:
            c["status"] = c["status"].value
        return d


@dataclass(frozen=True)
class QualityParams:
    """Umbrales de las comprobaciones (documentados en DATA_DICTIONARY)."""

    jump_robust_z: float = 15.0  # velas: |z robusto| de log-retornos considerado movimiento anormal
    # Ticks/operaciones: impresión atípica si |p - mediana local| > z·MAD local + gamma·mediana.
    # (enfoque de vecindad local en la línea de Brownlees & Gallo, 2006). Ver DEF-001.
    outlier_window: int = 51
    outlier_z: float = 10.0
    outlier_gamma_rel: float = 5e-4
    max_crossed_fraction: float = 0.001  # fracción de cotizaciones cruzadas tolerada como WARN
    stale_seconds: float | None = None  # hueco máximo entre observaciones antes de avisar
    max_examples: int = 5


def _num(value: object) -> float:
    """Convierte un agregado escalar de polars (p. ej. ``Series.max()``) a float."""
    if not isinstance(value, (int, float)):
        raise TypeError(f"se esperaba un número, se obtuvo {type(value).__name__}")
    return float(value)


def _ok(name: str, detail: str = "ok") -> CheckResult:
    return CheckResult(name, QualityStatus.PASS, 0, detail)


def _examples(df: pl.DataFrame, cols: list[str], n: int) -> list[str]:
    return [str(r) for r in df.select(cols).head(n).iter_rows(named=True)]


# ----------------------------------------------------------------------- comprobaciones
def check_sorted(df: pl.DataFrame, ts: str, p: QualityParams) -> CheckResult:
    diffs = df.get_column(ts).dt.epoch("us").diff().drop_nulls()
    bad = int((diffs < 0).sum()) if diffs.len() else 0
    if bad:
        return CheckResult("time_sorted", QualityStatus.FAIL, bad, f"{bad} retrocesos temporales")
    return _ok("time_sorted")


def check_future(df: pl.DataFrame, ts: str, p: QualityParams) -> CheckResult:
    now = datetime.now(UTC)
    fut = df.filter(pl.col(ts) > now)
    if fut.height:
        return CheckResult(
            "no_future_ts",
            QualityStatus.FAIL,
            fut.height,
            "timestamps posteriores al momento actual",
            _examples(fut, [ts], p.max_examples),
        )
    return _ok("no_future_ts")


def check_duplicates(df: pl.DataFrame, schema: TableSchema, p: QualityParams) -> CheckResult:
    key = list(schema.key)
    dup_keys = df.filter(pl.struct(key).is_duplicated())
    if dup_keys.height == 0:
        return _ok("unique_key")
    exact = df.filter(pl.struct(df.columns).is_duplicated()).height
    conflicting = dup_keys.height - exact
    status = QualityStatus.FAIL
    detail = (
        f"{dup_keys.height} filas con clave {key} repetida ({exact} duplicados exactos, "
        f"{conflicting} en conflicto)"
    )
    return CheckResult(
        "unique_key", status, dup_keys.height, detail, _examples(dup_keys, key, p.max_examples)
    )


def check_nulls(df: pl.DataFrame, cols: list[str], p: QualityParams) -> CheckResult:
    counts = {c: df.get_column(c).null_count() for c in cols}
    counts.update(
        {
            c: int(df.get_column(c).is_nan().sum()) + counts[c]
            for c in cols
            if df.schema[c] in (pl.Float64, pl.Float32)
        }
    )
    bad = {c: n for c, n in counts.items() if n}
    if bad:
        return CheckResult("no_nulls", QualityStatus.FAIL, sum(bad.values()), f"nulos/NaN: {bad}")
    return _ok("no_nulls")


def check_positive(df: pl.DataFrame, cols: list[str], p: QualityParams) -> CheckResult:
    bad = df.filter(pl.any_horizontal([pl.col(c) <= 0 for c in cols]))
    if bad.height:
        return CheckResult(
            "positive_prices",
            QualityStatus.FAIL,
            bad.height,
            "precios <= 0",
            _examples(bad, cols, p.max_examples),
        )
    return _ok("positive_prices")


def check_ohlc(df: pl.DataFrame, p: QualityParams) -> CheckResult:
    bad = df.filter(
        (pl.col("high") < pl.max_horizontal("open", "close"))
        | (pl.col("low") > pl.min_horizontal("open", "close"))
        | (pl.col("low") > pl.col("high"))
    )
    if bad.height:
        return CheckResult(
            "ohlc_consistent",
            QualityStatus.FAIL,
            bad.height,
            "velas con high/low incoherentes",
            _examples(bad, ["ts_open", "open", "high", "low", "close"], p.max_examples),
        )
    return _ok("ohlc_consistent")


def check_bar_bounds(df: pl.DataFrame, p: QualityParams) -> CheckResult:
    """ts_close debe ser ts_open + intervalo - 1 µs (convención de límites inclusivos)."""
    expected = (
        pl.col("ts_open")
        + pl.duration(seconds=pl.col("interval_seconds"))
        - pl.duration(microseconds=1)
    )
    bad = df.filter(pl.col("ts_close") != expected)
    if bad.height:
        return CheckResult(
            "bar_bounds",
            QualityStatus.FAIL,
            bad.height,
            "ts_close no coincide con ts_open + intervalo - 1µs",
            _examples(bad, ["ts_open", "ts_close", "interval_seconds"], p.max_examples),
        )
    return _ok("bar_bounds")


def check_bar_alignment(df: pl.DataFrame, p: QualityParams) -> CheckResult:
    us = pl.col("ts_open").dt.epoch("us")
    bad = df.filter((us % (pl.col("interval_seconds").cast(pl.Int64) * 1_000_000)) != 0)
    if bad.height:
        return CheckResult(
            "bar_alignment",
            QualityStatus.FAIL,
            bad.height,
            "velas no alineadas a su intervalo",
            _examples(bad, ["ts_open"], p.max_examples),
        )
    return _ok("bar_alignment")


def check_bar_gaps(df: pl.DataFrame, p: QualityParams) -> CheckResult:
    if df.height < 2:
        return _ok("bar_gaps", "menos de 2 velas")
    interval = int(df.get_column("interval_seconds")[0])
    step = df.get_column("ts_open").dt.epoch("us").diff().drop_nulls() // (interval * 1_000_000)
    missing = int((step.filter(step > 1) - 1).sum())
    if missing:
        longest = int(_num(step.max())) - 1
        n_gaps = int((step > 1).sum())
        return CheckResult(
            "bar_gaps",
            QualityStatus.WARN,
            missing,
            f"{missing} velas ausentes en {n_gaps} huecos; hueco máximo {longest} velas",
        )
    return _ok("bar_gaps")


def _robust_jumps(prices: pl.Series, threshold: float) -> np.ndarray:
    x = prices.to_numpy().astype(float)
    if x.size < 3 or np.any(x <= 0):
        return np.zeros(0, dtype=int)
    r = np.diff(np.log(x))
    med = float(np.median(r))
    dev = np.abs(r - med)
    scale = 1.4826 * float(np.median(dev))
    if scale == 0.0:
        scale = float(np.mean(dev)) * math.sqrt(math.pi / 2)  # ~sigma para normales
    if scale == 0.0:
        return np.zeros(0, dtype=int)
    return np.flatnonzero(dev / scale > threshold) + 1  # índice de la observación tras el salto


def check_jumps(df: pl.DataFrame, price_col: str, ts: str, p: QualityParams) -> CheckResult:
    idx = _robust_jumps(df.get_column(price_col), p.jump_robust_z)
    if idx.size:
        ex = df[idx[: p.max_examples].tolist()].select([ts, price_col])
        return CheckResult(
            "abnormal_jumps",
            QualityStatus.WARN,
            int(idx.size),
            f"log-retornos con |z robusto| > {p.jump_robust_z} (marcados, no eliminados)",
            [str(r) for r in ex.iter_rows(named=True)],
        )
    return _ok("abnormal_jumps")


def outlier_mask(prices: pl.Series, p: QualityParams) -> pl.Series:
    """Máscara booleana de impresiones atípicas (ver ``check_outlier_prints``)."""
    k = p.outlier_window
    if prices.len() < k:
        return pl.Series("outlier", [False] * prices.len())
    df = pl.DataFrame({"p": prices})
    med = pl.col("p").rolling_median(window_size=k, center=True, min_samples=k // 2 + 1)
    out = (
        df.with_columns(med.alias("_med"))
        .with_columns((pl.col("p") - pl.col("_med")).abs().alias("_dev"))
        .with_columns(
            (
                pl.col("_dev").rolling_median(window_size=k, center=True, min_samples=k // 2 + 1)
                * 1.4826
            ).alias("_mad")
        )
        .select(
            (pl.col("_dev") > p.outlier_z * pl.col("_mad") + p.outlier_gamma_rel * pl.col("_med"))
            .fill_null(False)
            .alias("outlier")
        )
    )
    return out.get_column("outlier")


def check_outlier_prints(
    df: pl.DataFrame, price_col: str, ts: str, p: QualityParams
) -> CheckResult:
    """Impresiones aisladas alejadas de su vecindad (posibles errores de dato).

    Para datos tick a tick no sirve un umbral sobre retornos consecutivos: la mayoría son cero y
    la escala robusta degenera (DEF-001). Aquí se compara cada precio con la mediana de una
    ventana centrada de ``outlier_window`` observaciones; un movimiento sostenido (tendencia,
    desplome) desplaza la mediana y no se marca, una impresión aislada sí.
    """
    k = p.outlier_window
    if df.height < k:
        return _ok("outlier_prints", f"menos de {k} observaciones")
    mask = outlier_mask(df.get_column(price_col), p)
    flagged = (
        df.select(ts, price_col)
        .with_columns(
            pl.col(price_col)
            .rolling_median(window_size=k, center=True, min_samples=k // 2 + 1)
            .alias("_med")
        )
        .filter(mask)
    )
    if flagged.height:
        return CheckResult(
            "outlier_prints",
            QualityStatus.WARN,
            flagged.height,
            f"precios alejados de la mediana local (ventana {k}, z={p.outlier_z}, "
            f"gamma={p.outlier_gamma_rel}); marcados, no eliminados",
            _examples(flagged, [ts, price_col, "_med"], p.max_examples),
        )
    return _ok("outlier_prints")


def check_staleness(df: pl.DataFrame, ts: str, p: QualityParams) -> CheckResult:
    if p.stale_seconds is None or df.height < 2:
        return _ok("staleness", "no aplicado")
    gaps_s = df.get_column(ts).dt.epoch("us").diff().drop_nulls() / 1e6
    over = gaps_s.filter(gaps_s > p.stale_seconds)
    if over.len():
        return CheckResult(
            "staleness",
            QualityStatus.WARN,
            over.len(),
            f"{over.len()} intervalos sin observaciones > {p.stale_seconds}s; "
            f"máximo {_num(over.max()):.1f}s",
        )
    return _ok("staleness")


def check_crossed(df: pl.DataFrame, p: QualityParams) -> CheckResult:
    crossed = df.filter(pl.col("ask") < pl.col("bid"))
    locked = df.filter(pl.col("ask") == pl.col("bid")).height
    if crossed.height:
        frac = crossed.height / max(df.height, 1)
        status = QualityStatus.FAIL if frac > p.max_crossed_fraction else QualityStatus.WARN
        return CheckResult(
            "bid_le_ask",
            status,
            crossed.height,
            f"{crossed.height} cotizaciones cruzadas ({frac:.4%}); {locked} bloqueadas",
            _examples(crossed, ["ts", "bid", "ask"], p.max_examples),
        )
    if locked:
        return CheckResult(
            "bid_le_ask", QualityStatus.WARN, locked, f"{locked} cotizaciones bid == ask"
        )
    return _ok("bid_le_ask")


def check_single_provenance(df: pl.DataFrame, cols: list[str], p: QualityParams) -> CheckResult:
    multi = {c: df.get_column(c).n_unique() for c in cols if df.get_column(c).n_unique() > 1}
    if multi:
        return CheckResult(
            "single_provenance",
            QualityStatus.FAIL,
            len(multi),
            f"un conjunto debe tener una sola procedencia; valores múltiples: {multi}",
        )
    return _ok("single_provenance")


def check_trade_ids(df: pl.DataFrame, p: QualityParams) -> CheckResult:
    """En aggTrades de Binance los identificadores agregados son consecutivos."""
    if df.height < 2:
        return _ok("trade_id_sequence")
    d = df.get_column("trade_id").diff().drop_nulls()
    backwards = int((d <= 0).sum())
    missing = int((d.filter(d > 1) - 1).sum())
    if backwards:
        return CheckResult(
            "trade_id_sequence",
            QualityStatus.FAIL,
            backwards,
            f"{backwards} identificadores no crecientes",
        )
    if missing:
        return CheckResult(
            "trade_id_sequence",
            QualityStatus.WARN,
            missing,
            f"{missing} identificadores ausentes en la secuencia",
        )
    return _ok("trade_id_sequence")


def check_otc_contracts(df: pl.DataFrame, p: QualityParams) -> list[CheckResult]:
    out: list[CheckResult] = []
    bad_time = df.filter(
        (pl.col("open_ts") < pl.col("decision_ts")) | (pl.col("expiry_ts") <= pl.col("open_ts"))
    )
    out.append(
        CheckResult(
            "contract_times",
            QualityStatus.FAIL,
            bad_time.height,
            "orden decisión <= apertura < vencimiento violado",
        )
        if bad_time.height
        else _ok("contract_times")
    )
    bad_dir = df.filter(~pl.col("direction").is_in(["CALL", "PUT"]))
    out.append(
        CheckResult(
            "contract_direction",
            QualityStatus.FAIL,
            bad_dir.height,
            "dirección distinta de CALL/PUT",
        )
        if bad_dir.height
        else _ok("contract_direction")
    )
    bad_pay = df.filter((pl.col("payout_offered") <= 0) | (pl.col("payout_offered") > 2))
    out.append(
        CheckResult(
            "contract_payout", QualityStatus.FAIL, bad_pay.height, "pago neto fuera de (0, 2]"
        )
        if bad_pay.height
        else _ok("contract_payout")
    )
    # Coherencia entre precios acreditados y resultado acreditado.
    up = pl.col("settlement_price_contract") > pl.col("open_price_contract")
    down = pl.col("settlement_price_contract") < pl.col("open_price_contract")
    implied = (
        pl.when(up & (pl.col("direction") == "CALL"))
        .then(pl.lit("WIN"))
        .when(down & (pl.col("direction") == "PUT"))
        .then(pl.lit("WIN"))
        .when(~up & ~down)
        .then(pl.lit("TIE"))
        .otherwise(pl.lit("LOSS"))
    )
    chk = df.with_columns(implied.alias("_implied"))
    incons = chk.filter(
        ~(
            (pl.col("_implied") == pl.col("result_credited"))
            | ((pl.col("_implied") == "TIE") & pl.col("result_credited").is_in(["REFUND", "LOSS"]))
        )
    )
    out.append(
        CheckResult(
            "credited_vs_prices",
            QualityStatus.FAIL,
            incons.height,
            "resultado acreditado incoherente con los precios acreditados",
            _examples(
                incons,
                [
                    "contract_id",
                    "direction",
                    "open_price_contract",
                    "settlement_price_contract",
                    "result_credited",
                ],
                p.max_examples,
            ),
        )
        if incons.height
        else _ok("credited_vs_prices")
    )
    return out


# --------------------------------------------------------------------------- orquestador
def assess(
    df: pl.DataFrame, schema: TableSchema, params: QualityParams | None = None
) -> QualityReport:
    """Ejecuta todas las comprobaciones aplicables al esquema y devuelve un informe."""
    p = params or QualityParams()
    ts = schema.time_column
    try:
        validate_frame(df, schema)
    except SchemaError as exc:
        return QualityReport(
            schema.name,
            df.height,
            None,
            None,
            [CheckResult("schema", QualityStatus.FAIL, 1, str(exc))],
        )
    checks: list[CheckResult] = [_ok("schema")]
    t0 = df.get_column(ts).min() if df.height else None
    t1 = df.get_column(ts).max() if df.height else None
    report = QualityReport(
        schema.name,
        df.height,
        t0.isoformat() if isinstance(t0, datetime) else None,
        t1.isoformat() if isinstance(t1, datetime) else None,
        checks,
    )
    if df.height == 0:
        checks.append(CheckResult("non_empty", QualityStatus.FAIL, 0, "conjunto vacío"))
        return report

    checks += [check_sorted(df, ts, p), check_future(df, ts, p), check_duplicates(df, schema, p)]

    if schema is REAL_BARS:
        prices = ["open", "high", "low", "close"]
        checks += [
            check_nulls(df, [*prices, "ts_open", "ts_close"], p),
            check_positive(df, prices, p),
            check_ohlc(df, p),
            check_bar_bounds(df, p),
            check_bar_alignment(df, p),
            check_bar_gaps(df, p),
            # DEF-010: con velas de menos de 1 min los retornos son casi siempre nulos y la
            # escala robusta degenera (como DEF-001 con operaciones); se usa la mediana local.
            check_jumps(df, "close", ts, p)
            if int(df.get_column("interval_seconds")[0]) >= 60
            else check_outlier_prints(df.filter(pl.col("n_trades") > 0), "close", ts, p),
            check_single_provenance(df, ["source", "venue", "asset", "interval_seconds"], p),
        ]
    elif schema is REAL_TRADES:
        checks += [
            check_nulls(df, ["ts", "price", "qty", "trade_id"], p),
            check_positive(df, ["price", "qty"], p),
            check_trade_ids(df, p),
            check_outlier_prints(df, "price", ts, p),
            check_staleness(df, ts, p),
            check_single_provenance(df, ["source", "venue", "asset"], p),
        ]
    elif schema is REAL_QUOTES:
        checks += [
            check_nulls(df, ["ts", "bid", "ask"], p),
            check_positive(df, ["bid", "ask"], p),
            check_crossed(df, p),
            check_staleness(df, ts, p),
            check_single_provenance(df, ["source", "venue", "asset"], p),
        ]
        mid = df.select(((pl.col("bid") + pl.col("ask")) / 2).alias("mid"), ts)
        checks.append(check_outlier_prints(mid, "mid", ts, p))
    elif schema is REAL_FUNDING:
        checks += [
            check_nulls(df, ["ts", "funding_rate", "funding_interval_hours"], p),
            check_single_provenance(df, ["source", "venue", "asset"], p),
        ]
        extreme = df.filter(pl.col("funding_rate").abs() > 0.05)
        checks.append(
            CheckResult(
                "funding_rate_bounds",
                QualityStatus.WARN,
                extreme.height,
                "|funding_rate| > 5 % por periodo (inusual; marcado, no eliminado)",
            )
            if extreme.height
            else _ok("funding_rate_bounds")
        )
    elif schema is OTC_QUOTES:
        checks += [
            check_nulls(df, ["ts", "quote"], p),
            check_positive(df, ["quote"], p),
            check_staleness(df, ts, p),
            check_outlier_prints(df, "quote", ts, p),
            check_single_provenance(df, ["platform", "asset", "capture_method"], p),
        ]
    elif schema is OTC_CONTRACTS:
        checks += [
            check_nulls(
                df,
                [
                    "decision_ts",
                    "open_ts",
                    "expiry_ts",
                    "open_price_contract",
                    "settlement_price_contract",
                    "payout_offered",
                ],
                p,
            ),
            check_positive(df, ["open_price_contract", "settlement_price_contract", "stake"], p),
            *check_otc_contracts(df, p),
            check_single_provenance(df, ["platform"], p),
        ]
    return report

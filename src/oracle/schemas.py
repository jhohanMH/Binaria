"""Esquemas tabulares normalizados, separados por dominio de mercado.

Cada fila conserva ``market``, ``source`` y ``asset``: el coste de almacenamiento en Parquet es
despreciable (codificación por diccionario) y permite detectar mezclas accidentales de dominio,
proveedor o activo en cualquier punto del flujo.

Convenciones:
* Todos los instantes son ``Datetime("us", "UTC")``.
* ``ts_open``/``ts_close`` de una vela son el primer y el último microsegundo del intervalo.
* Un precio de cierre de vela NUNCA se interpreta como precio de liquidación contractual.
"""

from __future__ import annotations

from dataclasses import dataclass

import polars as pl

from oracle.domain import Market

SCHEMA_VERSION = "1.1.0"  # 1.1.0: real_quotes.seq y tabla real_funding (DEC-019)

TS = pl.Datetime("us", "UTC")

# Polars acepta tanto clases (pl.Float64) como instancias (pl.Datetime("us", "UTC")).
DType = pl.DataType | type[pl.DataType]

_META_REAL: dict[str, DType] = {
    "market": pl.String,
    "source": pl.String,
    "venue": pl.String,
    "asset": pl.String,
    "price_type": pl.String,
    "volume_type": pl.String,
}


@dataclass(frozen=True)
class TableSchema:
    """Esquema con nombre, dominio, columnas tipadas y clave de unicidad."""

    name: str
    market: Market
    columns: dict[str, DType]
    key: tuple[str, ...]
    time_column: str

    @property
    def polars_schema(self) -> pl.Schema:
        return pl.Schema(self.columns)


class SchemaError(ValueError):
    """El DataFrame no cumple el esquema declarado."""


# ------------------------------------------------------------------------------- REAL
REAL_BARS = TableSchema(
    name="real_bars",
    market=Market.REAL,
    columns={
        "ts_open": TS,
        "ts_close": TS,
        "open": pl.Float64,
        "high": pl.Float64,
        "low": pl.Float64,
        "close": pl.Float64,
        "volume_base": pl.Float64,
        "volume_quote": pl.Float64,
        "n_trades": pl.Int64,
        "taker_buy_base": pl.Float64,
        "taker_buy_quote": pl.Float64,
        "interval_seconds": pl.Int32,
        **_META_REAL,
    },
    key=("asset", "ts_open"),
    time_column="ts_open",
)

REAL_TRADES = TableSchema(
    name="real_trades",
    market=Market.REAL,
    columns={
        "ts": TS,
        "trade_id": pl.Int64,  # para aggTrades: identificador de operación agregada
        "price": pl.Float64,
        "qty": pl.Float64,
        "first_trade_id": pl.Int64,
        "last_trade_id": pl.Int64,
        "is_buyer_maker": pl.Boolean,
        **_META_REAL,
    },
    key=("asset", "trade_id"),
    time_column="ts",
)

REAL_QUOTES = TableSchema(
    name="real_quotes",
    market=Market.REAL,
    columns={
        "ts": TS,
        "seq": pl.Int64,  # secuencia del proveedor (update_id) u orden en el archivo si no existe
        "bid": pl.Float64,
        "ask": pl.Float64,
        "bid_size": pl.Float64,  # nulo si el proveedor no lo publica
        "ask_size": pl.Float64,
        **_META_REAL,
    },
    key=("asset", "seq"),
    time_column="ts",
)

REAL_FUNDING = TableSchema(
    name="real_funding",
    market=Market.REAL,
    columns={
        "ts": TS,  # instante de cálculo del cobro (calc_time)
        "funding_interval_hours": pl.Int32,
        "funding_rate": pl.Float64,  # 0.0001 = 0,01 %; positivo: los largos pagan a los cortos
        "market": pl.String,
        "source": pl.String,
        "venue": pl.String,
        "asset": pl.String,
    },
    key=("asset", "ts"),
    time_column="ts",
)

# -------------------------------------------------------------------------------- OTC
_META_OTC: dict[str, DType] = {
    "market": pl.String,
    "platform": pl.String,
    "asset": pl.String,
    "capture_method": pl.String,  # cómo se obtuvo legítimamente la observación
}

OTC_QUOTES = TableSchema(
    name="otc_quotes",
    market=Market.OTC,
    columns={
        "ts": TS,
        "quote": pl.Float64,  # cotización mostrada por la plataforma (PLATFORM_QUOTE)
        **_META_OTC,
    },
    key=("asset", "ts"),
    time_column="ts",
)

OTC_CONTRACTS = TableSchema(
    name="otc_contracts",
    market=Market.OTC,
    columns={
        "contract_id": pl.String,
        "decision_ts": TS,
        "open_ts": TS,
        "expiry_ts": TS,
        "direction": pl.String,  # CALL | PUT
        "open_price_contract": pl.Float64,  # precio de apertura acreditado por la plataforma
        "settlement_price_contract": pl.Float64,  # precio de liquidación acreditado
        "payout_offered": pl.Float64,  # pago neto ofrecido al abrir (0.80 = +80 %)
        "stake": pl.Float64,
        "tie_rule": pl.String,
        "result_credited": pl.String,  # WIN | LOSS | TIE | REFUND según la plataforma
        "net_pnl_credited": pl.Float64,
        **_META_OTC,
    },
    key=("platform", "contract_id"),
    time_column="decision_ts",
)

# Posicionamiento del perpetuo USD-M (archivo diario ``metrics`` de Binance Vision, cada 5 min).
# Las ratios pueden faltar en tramos de 2022 (el origen las deja vacías): se guardan como nulos.
REAL_POSITIONING = TableSchema(
    name="real_positioning",
    market=Market.REAL,
    columns={
        "ts": TS,
        "open_interest": pl.Float64,  # contratos abiertos en unidades del activo base
        "open_interest_value": pl.Float64,  # en USDT
        "top_trader_ls_accounts": pl.Float64,  # count_toptrader_long_short_ratio
        "top_trader_ls_positions": pl.Float64,  # sum_toptrader_long_short_ratio
        "global_ls_accounts": pl.Float64,  # count_long_short_ratio
        "taker_ls_volume": pl.Float64,  # sum_taker_long_short_vol_ratio
        "market": pl.String,
        "source": pl.String,
        "venue": pl.String,
        "asset": pl.String,
    },
    key=("asset", "ts"),
    time_column="ts",
)

# Índice de prima del perpetuo (premiumIndexKlines): (perpetuo − índice) / índice; puede ser < 0.
REAL_PREMIUM = TableSchema(
    name="real_premium",
    market=Market.REAL,
    columns={
        "ts_open": TS,
        "ts_close": TS,
        "open": pl.Float64,
        "high": pl.Float64,
        "low": pl.Float64,
        "close": pl.Float64,
        "interval": pl.String,
        "market": pl.String,
        "source": pl.String,
        "venue": pl.String,
        "asset": pl.String,
    },
    key=("asset", "interval", "ts_open"),
    time_column="ts_open",
)

ALL_SCHEMAS: dict[str, TableSchema] = {
    s.name: s
    for s in (
        REAL_BARS,
        REAL_TRADES,
        REAL_QUOTES,
        REAL_FUNDING,
        REAL_POSITIONING,
        REAL_PREMIUM,
        OTC_QUOTES,
        OTC_CONTRACTS,
    )
}


def validate_frame(df: pl.DataFrame, schema: TableSchema) -> None:
    """Comprueba columnas, tipos, zona horaria y dominio. Lanza ``SchemaError``.

    No corrige nada: la corrección es responsabilidad explícita del importador.
    """
    expected = schema.columns
    actual = dict(df.schema)
    missing = [c for c in expected if c not in actual]
    extra = [c for c in actual if c not in expected]
    if missing or extra:
        raise SchemaError(f"{schema.name}: faltan {missing}; sobran {extra}")
    wrong = {c: (str(actual[c]), str(t)) for c, t in expected.items() if actual[c] != t}
    if wrong:
        raise SchemaError(f"{schema.name}: tipos incorrectos (actual, esperado): {wrong}")
    if df.height == 0:
        return
    markets = df.get_column("market").unique().to_list()
    if markets != [schema.market.value]:
        raise SchemaError(
            f"{schema.name}: el dominio debe ser exclusivamente {schema.market.value}; "
            f"encontrado {sorted(map(str, markets))}"
        )
    for meta in ("source", "platform", "asset"):
        if meta in expected and df.get_column(meta).null_count() > 0:
            raise SchemaError(f"{schema.name}: la columna de procedencia {meta!r} contiene nulos")


def empty_frame(schema: TableSchema) -> pl.DataFrame:
    return pl.DataFrame(schema=schema.polars_schema)

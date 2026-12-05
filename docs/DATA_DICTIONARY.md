# Diccionario de datos

**Versión del documento:** 1.1 (2026-12-05) · v1.0 en `docs/history/v1.0/DATA_DICTIONARY.md`.
Versión de esquema: `1.1.0` (`oracle.schemas.SCHEMA_VERSION`). Todos los instantes son `Datetime(us, UTC)`.

**Cambios 1.0.0 → 1.1.0 (DEC-019):**
- `real_quotes` añade `seq` y su clave pasa a `(asset, seq)`;
- nueva tabla `real_funding`;
- nuevos activos de futuros USD-M (`*_PERP`, `*_PERP_INDEX`, `*_PERP_MARK`).

No había datasets 1.0.0 de cotizaciones que migrar.
Cada fila lleva su procedencia (`market`, `source`/`platform`, `asset`) para detectar mezclas.

## Capas de almacenamiento

| Capa | Ruta | Contenido | Mutabilidad |
|---|---|---|---|
| RAW | `data/raw/{real_market,otc}/{source}/{asset}/{data_type}/` | Bytes originales + `*.manifest.json` | Inmutable, solo lectura |
| Normalizada | `data/normalized/{real_market,otc}/{tabla}/{asset}/{dataset_id}.parquet` | Parquet zstd + manifiesto + `*.quality_history.jsonl` | Inmutable; la calidad se reevalúa por anexión |
| Registro de holdout | `logs/holdout_access.jsonl` | Accesos autorizados al holdout | Solo anexión |
| Hipótesis | `knowledge/hypotheses/registry.jsonl` | Eventos encadenados por hash | Solo anexión (versionado en git) |

`dataset_id = {tabla}.{activo}.{primeros 16 hex del SHA-256 del Parquet}`.

## Manifiesto de dataset
`dataset_id, table, schema_version, market, source, asset, created_at, time_start, time_end, n_rows, sha256, relpath, parents (raw:{sha256}:{ruta}), transform, code_version (commit git, +dirty si hay cambios), quality_status, quality`.

## Tablas del dominio REAL

### `real_bars` — clave (`asset`, `ts_open`)
| Columna | Tipo | Significado |
|---|---|---|
| ts_open | ts | Primer microsegundo del intervalo |
| ts_close | ts | `ts_open + intervalo − 1 µs` (normalizado; la fuente usa −1 ms en datos en ms) |
| open, high, low, close | f64 | Precios de **operaciones** (`price_type = LAST_TRADE`), no bid/ask |
| volume_base, volume_quote | f64 | Volumen negociado **en ese exchange** |
| n_trades | i64 | Número de operaciones |
| taker_buy_base, taker_buy_quote | f64 | Volumen iniciado por compradores |
| interval_seconds | i32 | Duración de la vela |
| market, source, venue, asset, price_type, volume_type | str | Procedencia y semántica |

El cierre de una vela **no** es un precio de liquidación.

### `real_trades` — clave (`asset`, `trade_id`)
| Columna | Tipo | Significado |
|---|---|---|
| ts | ts | Instante de la operación (agregada) |
| trade_id | i64 | Id de operación agregada (consecutivo en Binance) |
| price, qty | f64 | Precio y cantidad |
| first_trade_id, last_trade_id | i64 | Rango de operaciones individuales agregadas |
| is_buyer_maker | bool | `True` ⇒ el agresor fue vendedor |

### `real_quotes` — clave (`asset`, `seq`) [1.1.0]
`ts, seq, bid, ask, bid_size, ask_size` (+ procedencia).
- `seq` = secuencia del proveedor (`update_id` en bookTicker) u orden en el archivo si no existe. Las actualizaciones del libro que solo cambian cantidades pueden repetir `(ts, bid, ask)`.
- `mid = (bid+ask)/2` y `spread = ask−bid` se derivan; no se almacenan.
- Fuente actual: bookTicker de futuros USD-M (un día, BTCUSDT_PERP). Forex sigue sin fuente.

### `real_funding` — clave (`asset`, `ts`) [1.1.0]
| Columna | Tipo | Significado |
|---|---|---|
| ts | ts | Instante de cálculo del cobro (`calc_time`) |
| funding_interval_hours | i32 | Horas entre cobros (8 en 2022–2025) |
| funding_rate | f64 | Tasa por periodo (0.0001 = 0,01 %); positiva: los largos pagan a los cortos |
| market, source, venue, asset | str | Procedencia |

### Activos del dominio REAL (1.1.0)
| Activo | Venue | price_type | Nota |
|---|---|---|---|
| BTCUSDT, ETHUSDT | BINANCE_SPOT | LAST_TRADE | Base de los contratos de referencia |
| BTCUSDT_PERP, ETHUSDT_PERP | BINANCE_USDM_FUTURES | LAST_TRADE | Perpetuo: instrumento distinto; nunca se mezcla con el spot |
| *_PERP_INDEX | BINANCE_USDM_FUTURES | REFERENCE | Índice de precio de Binance (vela de 1 min); `volume_type NONE` |
| *_PERP_MARK | BINANCE_USDM_FUTURES | REFERENCE | Precio de marca del perpetuo (vela de 1 min) |

## Tablas del dominio OTC

### `otc_quotes` — clave (`asset`, `ts`)
`ts, quote` (cotización mostrada por la plataforma, `PLATFORM_QUOTE`), `platform, asset, capture_method`.

### `otc_contracts` — clave (`platform`, `contract_id`)
`contract_id, decision_ts, open_ts, expiry_ts, direction (CALL|PUT), open_price_contract, settlement_price_contract, payout_offered (neto), stake, tie_rule, result_credited (WIN|LOSS|TIE|REFUND), net_pnl_credited, platform, asset, capture_method`.
Los precios son los **acreditados por la plataforma**; nunca se sustituyen por precios de otra fuente.

## Etiquetas (`oracle.labels.contract.label_contracts`)
| Columna | Significado |
|---|---|
| decision_ts | Instante de decisión |
| entry_target_ts / expiry_target_ts | Decisión + latencia / + horizonte |
| entry_obs_ts, entry_price | Observación elegida para la entrada |
| settle_obs_ts, settle_price | Observación elegida para la liquidación |
| move_ticks | Diferencia en unidades de precisión contractual (nulo si no evaluable) |
| outcome | `CALL_WIN`, `PUT_WIN`, `TIE`, `NOT_EVALUABLE` |
| label_start, label_end | Intervalo de información de la etiqueta (para purga y embargo) |
| resolution | `EXACT_TICK` o `APPROXIMATE_BAR` |
| market, asset, horizon_seconds | Contexto |

## Comprobaciones de calidad

| Comprobación | Tablas | Severidad | Regla |
|---|---|---|---|
| schema | todas | FAIL | Columnas, tipos, UTC, dominio único, procedencia no nula |
| time_sorted | todas | FAIL | Sin retrocesos temporales |
| no_future_ts | todas | FAIL | Ningún instante posterior a "ahora" |
| unique_key | todas | FAIL | Clave única (distingue duplicados exactos de conflictos) |
| no_nulls | todas | FAIL | Sin nulos ni NaN en campos críticos |
| positive_prices | todas | FAIL | Precios > 0 |
| ohlc_consistent | bars | FAIL | high ≥ max(open, close), low ≤ min(open, close) |
| bar_bounds / bar_alignment | bars | FAIL | Límites y alineación con el intervalo |
| bar_gaps | bars | WARN | Velas ausentes (se cuentan, no se rellenan) |
| abnormal_jumps | bars | WARN | \|z robusto\| de log-retornos > 15 |
| outlier_prints | trades, quotes, otc_quotes | WARN | \|p − mediana local(51)\| > 10·MAD local + 5 pb·mediana. **Informativa (DEC-022):** detecta errores aislados ≥ 10 pb, pero también barridos legítimos de ≤ 25 operaciones; nunca justifica excluir datos |
| funding_rate_bounds | funding | WARN | \|tasa\| > 5 % por periodo |
| trade_id_sequence | trades | FAIL / WARN | Ids no crecientes / ausentes |
| staleness | trades, quotes, otc_quotes | WARN | Hueco entre observaciones > umbral (60 s en trades) |
| bid_le_ask | quotes | FAIL / WARN | Cruces > 0,1 % / esporádicos; bloqueos bid = ask |
| single_provenance | todas | FAIL | Una sola fuente, venue, activo e intervalo |
| contract_* / credited_vs_prices | otc_contracts | FAIL | Orden temporal, dirección, pago y coherencia entre resultado y precios acreditados |

Un dataset con calidad FAIL no se registra para investigación.

## Registro de accesos a ventanas protegidas (`logs/holdout_access.jsonl`)
`ts, market, window, kind, target (dataset o contexto de ingesta), purpose (research | methodology | ingestion), rows_in_window, access_number, reason, blind_status (BLIND_FIRST_ACCESS | NO_LONGER_BLIND | null)`.

## Incidencias conocidas de la fuente
- **bookTicker USD-M:** archivos diarios en bloques no cronológicos. Se reordenan solo si `update_id` lo confirma (DEC-020).
- **Velas USD-M:** las de 1h no coinciden con la suma de las de 15m en 2023-11-10 15:00–16:00 (BTC) y 2025-01-29 01:00–02:00 (BTC y ETH) (DEC-023). Arbitraje pendiente.

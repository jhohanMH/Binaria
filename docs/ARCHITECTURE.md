# Arquitectura

**Versión:** 1.1 (2026-12-05, post-auditoría) · v1.0 en `docs/history/v1.0/ARCHITECTURE.md`.

**Cambios respecto a v1.0:**
- ventanas protegidas múltiples con propósito de acceso;
- guarda en la ingesta;
- registro de licencias;
- futuros USD-M;
- módulos `audit` y `stats`;
- esquema 1.1.0.

## Flujo de datos

```text
fuente (data.binance.vision)                       [OTC: sin método de acceso verificado]
   │  1. licencia: licenses.check(fuente, uso)      (denegar por defecto)
   │  2. ventanas: holdout.check_range(...)         (holdout/exclusión/prospectiva → autorización)
   │  3. HTTPS + .CHECKSUM SHA-256
   ▼
RawStore  ── bytes originales, solo lectura, manifiesto de procedencia
   │  parse_* (sin reordenar; excepción verificada: bookTicker, DEC-020)
   ▼
validators.assess ── informe de calidad (marca, no corrige; sellado si la ventana es protegida)
   ▼
DatasetStore ── Parquet direccionado por contenido + manifiesto + historial de calidad anexo
   │  load(purpose, use, holdout, allow_windows): licencia + huella + esquema + ventanas
   ▼
labels.contract ── etiquetas con resolución y [label_start, label_end]; outcomes_from_prices
   ▼
decision.expected_value · stats.power ── EV, intervalos, potencia exacta, DEFF
   ▼
audit.integrity ── re-derivación desde RAW, recuentos esperados, controles cruzados
```

## Módulos (`src/oracle/`)

| Módulo | Responsabilidad |
|---|---|
| `domain.py` | Enumeraciones cerradas; nuevas en v1.1: `WindowKind`, `UseCase` |
| `config.py` | Validación estricta: `ProtectedWindow` (UTC, sin solapes, prospectiva registrada antes de su primer dato), registro de licencias obligatorio para fuentes VERIFIED |
| `licensing.py` | `LicenseRegistry.check(fuente, uso)`; ninguna licencia puede permitir `LIVE_EXECUTION` |
| `schemas.py` | Esquemas 1.1.0: `real_bars`, `real_trades`, `real_quotes` (clave `asset, seq`), `real_funding`, `otc_quotes`, `otc_contracts` |
| `quality/validators.py` | Comprobaciones; `outlier_mask` pública (AUD-0004) |
| `storage/raw_store.py` | Capa RAW inmutable |
| `storage/datasets.py` | Datasets versionados; carga con propósito, uso y ventanas; DuckDB por dominio y propósito |
| `storage/holdout.py` | `HoldoutPolicy` v2: ventanas múltiples, autorización nominal, numeración de accesos, `check_range` para la ingesta |
| `ingestion/binance_vision.py` | Spot y USD-M: klines (diarios/mensuales), aggTrades, fundingRate, índice, marca, bookTicker |
| `ingestion/pipeline.py` | `ingest_binance` (spot) e `ingest_binance_um` (perpetuos) con guarda de licencia y ventanas |
| `labels/contract.py` | Etiquetado contractual; `outcomes_from_prices` para análisis de sensibilidad |
| `decision/expected_value.py` | EV, equilibrio, intervalos, tamaño muestral aproximado |
| `stats/power.py` | Prueba binomial exacta, n estable, DEFF por solapamiento y AR(1), empates |
| `audit/integrity.py` | Auditoría de integridad y cruce velas–operaciones |
| `research/hypothesis_registry.py` | Prerregistro con cadena de hashes |
| `features/` (v1.2) | Variables sin anticipación: `candles` (anatomía y 10 patrones parametrizados), `volatility_momentum` (rv, ATR, compresión, ROC, RSI, MACD, aceleración, persistencia), `recovery` (caída y recuperación, §7.E), `engine` (`available_at`, calentamiento, `join_features`). Verificado por invariancia de prefijo |
| `cli.py` | `doctor`, `fetch-binance` (`--allow-window`, `--reason`), `datasets`, `reassess`, `label-summary`, `hypotheses`, `sample-size` |

## Propósitos de acceso
- `research`: todas las ventanas son vinculantes, incluido el sandbox.
- `methodology`: el sandbox no es vinculante; holdout, exclusión y prospectiva sí.

## Directorios fuera del paquete
- `audits/` — informes, scripts y evidencias de auditoría.
- `experiments/` — scripts y resultados de experimentos.
- `docs/history/` — versiones archivadas de documentos.

## Pendiente por fase
`features/` ya existe (v1.2, Fase 2 especificación). Pendiente: régimen y volumen relativo (Fase 2), `models/` (3), `validation/` (4; ahora con la puerta DEC-024), `simulation/`, `risk/` y `dashboard/` (6).

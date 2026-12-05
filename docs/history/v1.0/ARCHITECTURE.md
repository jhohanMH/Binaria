# Arquitectura

Estado: Fase 0 completada; núcleo de la Fase 1 implementado. Principio rector: construir solo lo que tiene uso y pruebas hoy.

## Flujo de datos

```text
fuente (data.binance.vision)          [OTC: sin fuente legítima — bloqueado]
   │  HTTPS + .CHECKSUM (SHA-256)
   ▼
RawStore  ── bytes originales, solo lectura, manifiesto de procedencia
   │  parse_* (sin reordenar ni rellenar)
   ▼
validators.assess ── informe de calidad (marca, no corrige)
   │
   ▼
DatasetStore ── Parquet direccionado por contenido + manifiesto (+ historial de calidad)
   │  load(): verifica huella + esquema + HoldoutPolicy
   ▼
labels.contract ── etiquetas contractuales con resolución declarada y [label_start, label_end]
   │
   ▼
decision.expected_value ── EV con empates/pago/costes, intervalos, tamaño muestral
```

## Módulos (`src/oracle/`)

| Módulo | Responsabilidad |
|---|---|
| `domain.py` | Enumeraciones cerradas: mercado, tipos de precio y volumen, resultados, reglas de empate y selección |
| `config.py` | Carga y validación estricta de `config/*.yaml` (claves desconocidas = error; sin ejecución real) |
| `schemas.py` | Esquemas por tabla y dominio; `validate_frame` |
| `quality/validators.py` | Comprobaciones de integridad e informe serializable |
| `storage/raw_store.py` | Capa RAW inmutable |
| `storage/datasets.py` | Datasets versionados, verificación, historial de calidad, conexión DuckDB por dominio |
| `storage/holdout.py` | Protección y auditoría de la prueba final reservada |
| `ingestion/binance_vision.py` | Cliente HTTP cortés, verificación de sumas, parsers de klines y aggTrades |
| `ingestion/pipeline.py` | Fuente → RAW → normalizado |
| `labels/contract.py` | Contratos de referencia y etiquetado |
| `decision/expected_value.py` | Expectativa, equilibrio, intervalos, potencia |
| `research/hypothesis_registry.py` | Registro de hipótesis con prerregistro y cadena de hashes |
| `workspace.py` | Construcción de componentes desde la configuración |
| `cli.py` | `oracle doctor | fetch-binance | datasets | reassess | label-summary | hypotheses | sample-size` |

## Separación REAL/OTC
Cinco capas independientes (DEC-004): configuración, esquema por fila, árbol de almacenamiento, manifiesto y conexión de consulta por dominio.

## Pendiente por fase (no creado a propósito)
- **Fase 2:** `features/` (anatomía de velas, volatilidad, momentum, caída y recuperación), `knowledge/` (fichas) y definiciones matemáticas de hipótesis.
- **Fase 3:** `models/` (baselines, calibración) y registro de modelos.
- **Fase 4:** `validation/` (walk-forward, purga y embargo con `label_start`/`label_end`, bootstrap por bloques, corrección por pruebas múltiples, PBO, DSR).
- **Fase 6:** `simulation/`, `risk/` (código), `audit/trade_ledger`, `dashboard/`, fuente en tiempo real con licencia compatible.

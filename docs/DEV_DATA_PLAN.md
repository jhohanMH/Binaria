# Ingesta del periodo de desarrollo 2022–2025 — determinación

**Fecha:** 2026-12-05 · **Estado:** determinada como viable con condiciones; **no ejecutada** todavía.

## 1. Licencia — ¿puede hacerse sin vulnerarla?
**Sí, para investigación personal, no productiva y no comercial.**
- Vision Dataset Terms (versión del 26-08-2026, SHA-256 `99c4921d…`):
  - §4.1 permite el backtesting histórico personal no productivo;
  - `config/licenses.yaml` autoriza METHODOLOGY y HISTORICAL_RESEARCH.
- Los datos descargados **no se publican**: `data/` está excluido de git. En el repositorio público solo se publican estadísticos agregados, con atribución y bajo CC BY-NC-SA 4.0 (`DATA_NOTICE.md`, §4.5).
- **Condiciones:**
  - cualquier uso comercial o productivo, o la distribución de modelos o señales, requiere una licencia empresarial de Binance (§3.4) y queda bloqueado por el código;
  - el paper trading en vivo requiere otra fuente.

## 2. Contaminación de conjuntos reservados
**No hay contaminación si el rango termina el 2025-12-31.**
- [2022-01-01, 2025-12-31] no se solapa con `HISTORICAL_BLIND_HOLDOUT` (desde 2026-01-01), con `EXCLUSION` ni con `PROSPECTIVE_TEST`. La guarda de ingesta bloquea automáticamente cualquier día ≥ 2026-01-01 (DEC-015).
- El rango contiene `METHODOLOGY_SANDBOX_2024W01`. La ingesta está permitida, pero toda carga con propósito `research` debe usar `holdout="exclude"`, que retira esa semana. De lo contrario, la guarda bloquea.
- Los archivos mensuales de enero de 2024 incluyen la semana sandbox. Se descargan completos y el filtrado se hace al cargar.

## 3. Disponibilidad comprobada en la fuente (solo nombres y tamaños de 2022–2025)
| Producto | Cobertura | Tamaño comprimido |
|---|---|---|
| Spot `klines/1s` mensual | 2022-01 … 2025-01 | BTC ≈ 3,25 GB · ETH ≈ 2,55 GB |
| Spot `klines/1s` diario | 2025-01-01 … **2025-02-18** (sin días faltantes) | BTC ≈ 130 MB · ETH ≈ 122 MB |
| Spot `klines/1s` posterior al 2025-02-18 | **No publicado** en el archivo | — |
| Spot `aggTrades` diario | Hasta 2025-12-31 (comprobado el último día) | ~11 MB/día BTC (2025-12-31) |

## 4. Condición metodológica
- Las velas de 1 s solo son una base exacta para las referencias **estrictas** de DEC-027 (EXP-0003b: 0/483.456 desacuerdos).
- Con el contrato vigente "última ≤ T" (DEC-007) **no** lo son (EXP-0003).
- Por tanto:
  - **Opción A (recomendada):** adoptar DEC-027 en la Fase 2 (publicada antes de cualquier evaluación) e ingerir velas de 1 s de 2022-01-01 a 2025-02-18. Para 2025-02-19 … 2025-12-31 se usarían aggTrades o ese tramo quedaría fuera del desarrollo.
  - **Opción B:** mantener DEC-007 e ingerir aggTrades de todo el periodo (estimación pendiente de medir: decenas de GB).
- La puerta DEC-024 (latencia de 0,5 s) exige operaciones: se aplicaría sobre muestras de aggTrades.

## 5. Condiciones de ingeniería
- **Memoria:** la ingesta actual concatena todo el rango en un DataFrame. Un año de velas de 1 s son ~31,5 M filas por activo, inviable de una vez con 15 GiB de RAM. Hace falta **ingerir un dataset por mes** y analizar de forma perezosa (DuckDB/Polars lazy). Cambio pendiente en `ingestion/pipeline.py`.
- **Disco:** quedan ~59 GB libres. Unos 6 GB comprimidos de RAW más Parquet: suficiente.
- **Persistencia:** los datos no se versionan; se reproducen desde la fuente con los scripts.

## 6. Decisión
La ingesta 2022-01-01 … 2025-02-18 en velas de 1 s es **viable sin vulnerar la licencia y sin contaminar conjuntos reservados**, siempre que:
1. se implemente la ingesta mensual;
2. se decida y publique DEC-027 (o se opte por aggTrades);
3. las cargas de investigación excluyan el sandbox.

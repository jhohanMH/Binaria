# Registro de decisiones (ADR)

Cada decisión registra: decisión, justificación, alternativas descartadas, evidencia y consecuencias.
Las decisiones no se reescriben: si cambian, se añade una nueva que sustituye a la anterior.

---

## DEC-001 — Entorno de ejecución y versión de Python
- **Fecha:** 2026-12-05
- **Decisión:** Python 3.12 gestionado con `uv` (`.python-version`, `uv.lock`). Código portable entre Linux y Windows.
- **Justificación:** el encargo indica Windows 11, pero la sesión se ejecuta en un contenedor Linux (Ubuntu 24.04, ver `PROJECT_STATUS.md`). Python 3.12 es la versión más reciente con soporte amplio de ruedas binarias en Windows para las librerías de fases posteriores (LightGBM, XGBoost, PyTorch). `uv` existe para Windows y reproduce el mismo `uv.lock`.
- **Alternativas descartadas:** Python 3.13 (también disponible; menor cobertura de ruedas para ML en Windows al momento de decidir — **pendiente de verificación**); conda (no instalado, más pesado).
- **Evidencia:** auditoría de entorno; `uv sync` correcto.
- **Consecuencias:** el código usa `pathlib`, `os.replace` y permisos de solo lectura compatibles con Windows, pero **no se ha ejecutado en Windows**: primera tarea al migrar.

## DEC-002 — Stack mínimo de la Fase 1
- **Decisión:** polars, duckdb, Parquet (zstd), numpy, scipy, pydantic, pyyaml. Pruebas: pytest + hypothesis; calidad: ruff, mypy estricto.
- **Justificación:** suficiente para ingesta, validación, etiquetado y cálculo de expectativa. Sin datos etiquetados no hay nada que modelar.
- **Alternativas descartadas por ahora:** scikit-learn, LightGBM, XGBoost, PyTorch (Fase 3+); MLflow (los manifiestos JSON + git cubren la trazabilidad actual; se reevaluará cuando haya modelos); servidor de base de datos (DuckDB + Parquet bastan).
- **Consecuencias:** cero dependencias sin uso.

## DEC-003 — Estructura del repositorio
- **Decisión:** paquete `src/oracle/` con subpaquetes `storage`, `quality`, `ingestion`, `labels`, `decision`, `research`. Se adapta el árbol propuesto (§18) sin crear módulos vacíos.
- **No creados todavía (sin función real hoy):** `ingestion/otc_feed.py` (no hay fuente OTC legítima), `ingestion/market_feed.py` y `timestamp_sync.py` (no hay feed en tiempo real), `models/`, `validation/`, `simulation/`, `risk/` (código), `dashboard/`.
- **Consecuencias:** cada módulo existente tiene pruebas.

## DEC-004 — Separación estricta REAL/OTC en cinco capas
1. Configuración: un activo pertenece a un único dominio; los activos OTC llevan sufijo `_OTC` y solo admiten `PLATFORM_QUOTE`.
2. Esquema: cada fila lleva `market`; `validate_frame` rechaza cualquier mezcla.
3. Almacenamiento: árboles `raw/real_market` y `raw/otc`, `normalized/real_market` y `normalized/otc`.
4. Manifiestos: dominio explícito por dataset.
5. Consulta: `DatasetStore.domain_connection(market)` expone en DuckDB solo un dominio.
- **Evidencia:** `tests/test_schemas.py`, `tests/test_storage.py::test_domain_connection_isolation`, `tests/test_config.py`.

## DEC-005 — RAW inmutable y datasets direccionados por contenido
- **Decisión:** los bytes originales se guardan sin alterar, en solo lectura, con manifiesto (URL, SHA-256, suma publicada verificada, fecha). Los datasets normalizados se identifican por la huella SHA-256 del Parquet; el manifiesto registra padres RAW, transformación, versión de código, esquema e informe de calidad. Las reevaluaciones de calidad se **anexan** en `*.quality_history.jsonl` sin reescribir el manifiesto.
- **Alternativas descartadas:** DVC/lakeFS (sobreingeniería para el volumen actual).
- **Evidencia:** `tests/test_storage.py`.

## DEC-006 — Prueba final reservada fijada antes de analizar datos
- **Decisión:** holdout REAL = `[2026-01-01T00:00Z, 2026-12-01T00:00Z)`. El desarrollo usa datos hasta 2025-12-31. OTC: sin holdout ⇒ **investigación OTC bloqueada** hasta fijarlo, siempre antes del primer análisis.
- **Justificación:** se fija hoy, sin haber mirado ningún dato. Once meses recientes cubren varios regímenes de volatilidad; los datos posteriores al 2026-12-01 quedan para validación prospectiva.
- **Mecanismo:** `HoldoutPolicy` rechaza por defecto cargas que se solapan; `exclude` recorta; `allow` exige motivo y lo registra en `logs/holdout_access.jsonl`.
- **Limitación:** salvaguarda de proceso, no de seguridad (los Parquet pueden leerse fuera del paquete). Ver `KNOWN_LIMITATIONS.md`.

## DEC-007 — Contrato de referencia del dominio REAL (supuesto inicial)
- **Decisión:** en mercado real no hay contrato; se define un contrato de referencia de investigación: precio = último precio negociado (`LAST_AT_OR_BEFORE`), latencia decisión→entrada 1 s, precisión 2 decimales (BTC/ETH en USDT), antigüedad máxima 5/10/20 s para 60/300/900 s. Sin dato válido ⇒ `NOT_EVALUABLE` (nunca se rellena).
- **Riesgo detectado:** el último precio negociado puede fijarlo una operación de tamaño mínimo (EXP-0001 y análisis de DEF-001: impresiones de ~8 USD a ~7 pb de la mediana local). Alternativas a evaluar en Fase 2 **antes** de registrar hipótesis: mid-price (requiere bid/ask), mediana o VWAP de una ventana corta.
- **Consecuencias:** un resultado en REAL **no dice nada** sobre ninguna plataforma OTC.

## DEC-008 — Las etiquetas construidas con velas no validan horizontes cortos
- **Decisión:** las etiquetas `APPROXIMATE_BAR` no se usarán para aceptar ni rechazar hipótesis de 60 s; para 300/900 s solo como exploración.
- **Evidencia:** EXP-0001 (BTCUSDT, 2024-01-02): discrepancia velas-vs-operaciones de 2,78 % (60 s), 1,46 % (300 s) y 0,98 % (900 s), del mismo orden que la ventaja que se pretende detectar (~2 puntos sobre el equilibrio).

## DEC-009 — Fuente REAL inicial: Binance Public Data, solo investigación
- **Decisión:** `data.binance.vision` (klines y aggTrades spot) es la única fuente REAL verificada. Uso exclusivamente histórico y no comercial.
- **Evidencia:** términos `TERMS_AND_CONDITIONS.md` (Last Updated: August 26, 2026), leídos el 2026-12-05: CC BY-NC-SA 4.0 (§3.1); §4.1 permite "algorithmic historical backtesting for purely personal non-production research"; §4.2 prohíbe "live proprietary trading execution"; §7.2 prohíbe eludir límites de tasa.
- **Consecuencias:** el paper trading prospectivo (Fase 6) necesitará otra fuente con licencia compatible. La API REST de Binance responde HTTP 451 (restricción geográfica) desde este contenedor. Los datos no se versionan en git.

## DEC-010 — Dominio OTC bloqueado; sin vías no autorizadas
- **Decisión:** no se usarán librerías no oficiales que reproducen el protocolo privado de Quotex (p. ej. `pyquotex`, que según su propia documentación se basa en comunicación websocket no documentada), ni scraping, ni automatización del navegador sobre la plataforma.
- **Justificación:** reglas 4 y 16 del encargo; no existe API pública documentada verificable; los términos no pudieron leerse (HTTP 403).
- **Alternativa legítima a evaluar con el usuario:** registro manual o exportación de su propio historial, si los términos lo permiten (pendiente).

## DEC-011 — Sin expectativa con reglas contractuales no verificadas
- **Decisión:** `PayoffSpec` rechaza `TieRule.UNVERIFIED`. El esquema OTC registra la regla aplicada por contrato.

## DEC-012 — Detector de impresiones atípicas para datos tick a tick (corrige DEF-001)
- **Decisión:** en operaciones/cotizaciones se usa la desviación respecto de la mediana local (ventana centrada de 51 observaciones, z = 10, γ = 5 pb). Las velas siguen usando el z robusto de retornos.
- **Evidencia:** reevaluación del dataset `real_trades.BTCUSDT.a3c8b28bad6f70d9`: de 267.927 marcas (15 %) a 47 marcas en 7 minutos; inspección manual: operaciones legítimas de tamaño mínimo.

## DEC-013 — Registro de hipótesis con prerregistro y cadena de hashes
- **Decisión:** `knowledge/hypotheses/registry.jsonl` de solo anexión. Las 15 hipótesis del encargo se proponen sin definición matemática: se definirán y congelarán en la Fase 2 antes de evaluar datos.
- **Evidencia:** `tests/test_hypothesis_registry.py` (alteraciones y borrados detectados).

---

# Decisiones de la auditoría adversarial post-Fase 0 (2026-12-05, AUD-0001…0006)

Las decisiones DEC-001…DEC-013 se conservan sin cambios. Cuando una nueva las corrige o sustituye, lo indica en "Sustituye/corrige".

## DEC-014 — Ventanas protegidas múltiples; el holdout original pasa a ser HISTORICAL_BLIND_HOLDOUT
- **Sustituye/corrige:** DEC-006 (el mecanismo; las fechas del holdout se conservan).
- **Decisión:** `protected_windows` por dominio y tipo:
  - `METHODOLOGY_SANDBOX_2024W01` [2024-01-01, 2024-01-08);
  - `HISTORICAL_BLIND_HOLDOUT` [2026-01-01, 2026-12-01);
  - `EXCLUSION_2026_12_01_TO_06` [2026-12-01, 2026-12-06);
  - `PROSPECTIVE_TEST` [2026-12-06, abierta).
- **Justificación:** AUD-0001 confirma que la reserva original se escribió (13:06:58 UTC) antes de cualquier descarga y que ningún proceso accedió a ella. Pero es histórica, no prospectiva. Los datos entre el 1 y el 6 de diciembre no son ni ciegos verificables ni prospectivos. La semana de 2024 ya se examinó.
- **Regla prospectiva:** para cada hipótesis o modelo solo cuenta como prospectivo el tramo posterior a su propio registro o congelamiento.
- **Alternativas descartadas:** mover el holdout (destruiría el preregistro); llamarlo "prospectivo" (falso).
- **Evidencia:** `audits/AUD-0001_holdout.md`, `audits/evidence/AUD-0001_session_network_access.json`, `tests/test_storage.py`, `tests/test_config.py`.

## DEC-015 — La ingesta también es un acceso a datos protegidos (corrige DEF-002)
- **Decisión:** `ingest_binance*` comprueba licencia y ventanas antes de descargar. Tocar holdout, exclusión o prospectiva exige nombrar cada ventana y un motivo. El acceso queda registrado y el informe de calidad se sella (sin ejemplos de filas).
- **Evidencia:** `tests/test_binance_vision.py::test_ingestion_inside_protected_window_is_blocked_then_sealed`.

## DEC-016 — Registro de licencias y puerta de usos (denegar por defecto)
- **Decisión:** `config/licenses.yaml` registra para cada fuente: versión ("Last Updated: August 26, 2026"), fecha y hora de obtención, SHA-256 del texto (`99c4921d…`), usos permitidos (`METHODOLOGY`, `HISTORICAL_RESEARCH`) y prohibidos. `DatasetStore.load(use=…)` lo comprueba. Ninguna licencia puede permitir `LIVE_EXECUTION`.
- **No autorizados para Binance Vision:**
  - `PAPER_TRADING`: §4.1 cubre backtesting histórico; la predicción en vivo usa otros términos.
  - `MODEL_DISTRIBUTION`: no está claro si un modelo entrenado es obra derivada (§4.5).
  - `SIGNAL_DISTRIBUTION` y `COMMERCIAL_DISTRIBUTION`.
- **Limitación:** no se pudo fijar el commit de git del texto de términos (la API de GitHub no está habilitada en la sesión). Sí quedó fijado el hash del texto obtenido dos veces, idéntico.

## DEC-017 — Sandbox metodológico
- **Decisión:** los datos ya examinados en experimentos de método (2024-01-01..07) solo se usan con `purpose="methodology"`. Para `research` son vinculantes como una ventana protegida.

## DEC-018 — Potencia: prueba binomial exacta, efecto de diseño y segmentación
- **Corrige:** FASE_0 §D (v1.0).
- **Decisión:** el tamaño muestral se calcula con una prueba binomial exacta unilateral y se informa el n estable. Se multiplica por el DEFF (solapamiento de horizontes, autocorrelación) y se divide por (1 − p_empate). Se distingue entre operaciones y observaciones independientes.
- **Evidencia:** EXP-0002.

## DEC-019 — Esquema 1.1.0
- **Decisión:**
  - `real_quotes` añade `seq` y su clave pasa a `(asset, seq)`. La clave anterior `(asset, ts, bid, ask)` habría rechazado como duplicadas actualizaciones legítimas del libro que solo cambian cantidades en el mismo milisegundo.
  - Nueva tabla `real_funding`.
  - No había datasets de cotizaciones previos que migrar.

## DEC-020 — Reordenamiento verificado de bookTicker
- **Decisión:** excepción a la regla de "no reordenar". Un archivo no cronológico se ordena por `(transaction_time, update_id)` solo si, tras ordenar, la secuencia del proveedor es estrictamente creciente. Si no, se rechaza.
- **Evidencia:** `BTCUSDT-bookTicker-2024-01-02` (futuros USD-M): 18.518.655 filas en bloques intercalados (180.806 retrocesos de ~24 h). Tras ordenar, `update_id` queda estrictamente creciente. El primer intento de normalización fue rechazado por el validador (`time_sorted` FAIL), como debía.

## DEC-021 — Futuros perpetuos USD-M como instrumento separado
- **Decisión:** activos `BTCUSDT_PERP`, `ETHUSDT_PERP` y referencias `*_PERP_INDEX` y `*_PERP_MARK` (venue `BINANCE_USDM_FUTURES`). Nunca se mezclan con el spot.
- **Paquete subido:** se verifica contra los originales de Binance (AUD-0006). Solo se usan los datasets normalizados desde los originales, no los CSV del paquete.
- **Uso previsto:** contexto (regímenes, funding) y análisis de sensibilidad. Sus velas de 15 minutos o más son `APPROXIMATE_BAR` y no validan contratos de 60/300/900 s.

## DEC-022 — Las marcas de calidad nunca excluyen datos automáticamente
- **Corrige:** la caracterización de DEC-012 ("operaciones legítimas de tamaño mínimo"), que era una generalización incorrecta.
- **Decisión:** `abnormal_jumps` y `outlier_prints` son informativas. Ningún proceso de investigación puede excluir filas por esas marcas sin una revisión manual documentada y una decisión registrada.
- **Evidencia (AUD-0004):**
  - Sobre errores sintéticos el filtro funciona bien: detecta el 0 % de los errores aislados de 1–2 pb, el 22 % de los de 5 pb, el 99,5 % de los de 10 pb y el 100 % desde 25 pb; ninguna marca nueva fuera de lo inyectado ni ante un cambio de régimen de +1 %.
  - Pero marca el 100 % de las excursiones de ≤ 25 operaciones y ninguna de ≥ 26 (media ventana).
  - En datos reales, la tasa de marcas durante el desplome del 2024-01-03 (0,81 %) es 40× la del resto (0,02 %). El nocional mediano de lo marcado es 293 USDT frente a 55 del total.
  - En Binance cada operación es un cruce real, así que la inmensa mayoría de marcas corresponde probablemente a barridos legítimos y rápidos del libro. Excluirlas sesgaría contra los periodos volátiles.

## DEC-023 — No mezclar resoluciones del proveedor
- **Decisión:** las velas de resoluciones mayores se derivan de una única base (operaciones o la menor resolución verificada). No se combinan archivos de distintas resoluciones del mismo proveedor.
- **Evidencia (AUD-0006b):** las velas de 1h de Binance USD-M no coinciden con la suma de sus velas de 15m en 2023-11-10 15:00–16:00 (BTC: 153.509 frente a 17.319 operaciones) y en 2025-01-29 01:00–02:00 (BTC y ETH).
- **Pendiente:** arbitrar con aggTrades cuál es correcta y marcar esas horas.

## DEC-024 — Puerta de sensibilidad de etiquetas (latencia y referencia)
- **Corrige:** la atribución de DEC-008 (la discrepancia no se debe a la resolución de las velas, sino a la latencia y a la regla de selección). La conclusión práctica de DEC-008 se mantiene: las velas no pueden representar el precio en instantes no alineados a su apertura.
- **Decisión:**
  - Toda hipótesis o modelo de 60/300/900 s debe evaluarse con latencias {0,5; 1; 2; 5} s y con al menos tres referencias de precio (último negociado, mediana de 1 s y VWAP de 5 s).
  - Una ventaja que no sobreviva en todas ellas, con el límite inferior de EV > 0, se rechaza.
  - La latencia real se medirá antes de la Fase 6.
- **Evidencia (EXP-0001-v2):** 1 s de latencia cambia el 4,14 % de los resultados a 60 s (BTC); según la referencia, entre el 1,6 % y el 9,6 %.

---

# Decisiones de la publicación (2026-12-05)

## DEC-025 — Remoto oficial y anclaje externo
- **Decisión:** `origin` = https://github.com/jhohanMH/Binaria (público), rama `main`. Historial publicado sin reescritura ni force push.
- **Anclaje:** hora registrada por GitHub 2026-12-05T19:21:52Z para `main` → `cd17d78`. Hashes de commit y árbol verificados en el servidor para `d63d0c3`, `7695c80`, `6205ca3` y `cd17d78`.
- **Etiquetas:** `prereg/EXP-0001-v2`, `audit/v1.1` y `prereg/holdout-original` creadas en local. Su publicación fue rechazada (HTTP 403, política del proxy); no se rodeó la denegación.
- **Licencia de los resultados publicados:** CC BY-NC-SA 4.0 con atribución a Binance Vision (`DATA_NOTICE.md`).
- **Evidencia:** `docs/PUBLICATION.md`.

## DEC-026 — Inicio de la prueba prospectiva confirmado
- **Decisión:** se mantiene `2026-12-06T00:00:00Z`, la primera medianoche UTC posterior a la publicación externa verificable (19:21:52Z del 2026-12-05).
- **Regla:** cualquier cambio futuro del protocolo de validación vuelve a exigir publicación antes de evaluar con datos posteriores a ese cambio. Para cada hipótesis cuenta como prospectivo solo el tramo posterior a su propia publicación.

## DEC-027 — PROPUESTA (no adoptada): contrato de referencia estricto en segundos enteros
- **Estado:** propuesta para decidir en la Fase 2, antes de registrar hipótesis. DEC-007 sigue vigente.
- **Propuesta:**
  - Entrada y liquidación = última operación con ts < T (LAST_STRICT) o primera con ts ≥ T (FIRST_SECONDS).
  - Evaluable solo si hay alguna operación en [T−s, T) o [T, T+s), con s entero en segundos.
  - Latencias enteras.
- **Justificación independiente de la comodidad:** "≤ T" incluye operaciones con el mismo milisegundo que T, cuyo orden respecto de la decisión es ambiguo. En el sandbox ocurre en ~75 % de los inicios de minuto (EXP-0003).
- **Consecuencia práctica:** las velas de 1 s reproducen exactamente estas etiquetas (EXP-0003b: 0/483.456 desacuerdos). Eso permitiría ingerir 2022–2025 en velas de 1 s, con ~1/15 de las filas de aggTrades.
- **Pendiente para adoptarla:**
  - revisar el efecto sobre la puerta DEC-024 (la latencia de 0,5 s exige operaciones);
  - publicar la decisión antes de cualquier evaluación.

## DEC-028 — Corrección DEF-010 (velas de menos de 1 minuto)
- **Decisión:** para velas con intervalo < 60 s, la marca de calidad de saltos usa la mediana local sobre las velas con operaciones (como `outlier_prints`) en lugar del z robusto de retornos, que degenera con retornos casi siempre nulos.
- **Evidencia:** velas de 1 s del sandbox: marcas de 150.522 → 251 (BTC) y de 60.258 → 114 (ETH), tras reevaluar por anexión.

---

# Decisiones de la misión ORACLE-SR-01 (2026-12-05)

## DEC-027 — RESUELTA: contrato de referencia estricto para nuevos experimentos
- **Estado:** adoptada el 2026-12-05 para EXP-0004 (ORACLE-SR-01) y experimentos posteriores. DEC-007 se mantiene para los experimentos ya ejecutados (no se reescriben).
- **Decisión:**
  - entrada = primera operación con ts ≥ T_e (dentro de 5 s);
  - liquidación = última operación con ts **<** T_x (dentro de s_h = 5/10/20 s);
  - latencias enteras en segundos;
  - igualdad tras redondear a 0,01.
- **Justificación a priori, independiente de los datos:**
  1. Causalidad: la liquidación no puede incluir operaciones fechadas en el mismo instante del vencimiento, cuyo orden es ambiguo.
  2. Ejecución: la entrada no puede ser a un precio anterior a la acción.
- **Base técnica:** con estas definiciones, las velas de 1 s reproducen exactamente las etiquetas de operaciones (EXP-0003b). EXP-0003b fue post hoc, así que solo se usa como verificación de ingeniería, nunca como evidencia de rendimiento.
- **Limitaciones aceptadas:**
  - la latencia de 0,5 s y la mediana de 1 s de DEC-024 no son representables con velas de 1 s; se declaran fuera de la evaluación de SR-01;
  - la evaluación prospectiva reconstruirá las velas de 1 s desde aggTrades.

## DEC-029 — Velas vacías con close_time truncado
- **Decisión:** el parser tolera velas con `close_time` incoherente solo si tienen 0 operaciones. Su `ts_close` se normaliza por convención y quedan registradas en el log. Con operaciones, el archivo se rechaza.
- **Evidencia:** `BTCUSDT-1s-2023-03.zip`:
  - 2023-03-24 12:39:41 UTC, `close_time` = apertura + 646 ms, 0 operaciones;
  - el mes tiene 2.672.309 de 2.678.400 segundos, con 1.274 huecos.
  
  Es coherente con una interrupción del exchange; la causa no está verificada.

## DEC-030 — Protocolo de ORACLE-SR-01
- **Decisión:** prerregistro (`docs/PREREGISTRATION_ORACLE_SR01.md`) publicado en GitHub **antes** de ejecutar EXP-0004.
- **Diseño del contraste:**
  - familia confirmatoria de 6 celdas en VALIDATION 2024 con Holm;
  - p de decisión = máx(binomial exacta, Wald robusto por conglomerados de día). Se añadió por el hallazgo 1 de la auditoría adversarial previa al congelamiento (`docs/strategies/ORACLE-SR-01_AUDIT.md`);
  - 300 s como horizonte primario;
  - reglas SUPPORTED / REFUTED / INCONCLUSIVE fijadas de antemano;
  - parámetros de la regla fijados por el encargo, sin ajuste con datos.
- **Prospectiva:** desde 2026-12-06 (publicación anterior), con puntos de control 2027-03-06 y 2027-06-06.

## DEC-031 — Reserva del tramo 2025-02-19 … 2025-12-31 (PROPUESTA, no adoptada)
- **Contexto:** Binance Vision no publica velas de 1 s después del 2025-02-18, pero sí aggTrades hasta el 2025-12-31. Ningún análisis ha tocado ese tramo.
- **Propuesta:** reservarlo como periodo intacto, sea para la confirmación de EXP-0005 (aprendizaje automático, `docs/strategies/EXP-0005_ML_DESIGN.md`) o para una réplica adicional de SR-01. El uso debe decidirse **antes** de analizarlo: no puede servir a ambos si uno se diseña después de ver el otro.
- **Estado:** pendiente de decisión del usuario. Mientras tanto, ningún experimento lo usa.
- **ADOPTADA (2026-12-06T01:03:30Z)**, a raíz de la directiva del usuario de evitar "reutilizar los mismos datos como confirmación independiente":
  - ventana protegida `CONFIRMATION_RESERVE_2025` [2025-02-19, 2026-01-01) en `config/settings.yaml`, de tipo HISTORICAL_BLIND_HOLDOUT. Solo se accede con autorización nominal registrada;
  - uso: confirmación de las candidatas del programa de descubrimiento (`docs/research/RESEARCH_PROGRAM.md`);
  - `config/settings.yaml` cambia tras el congelamiento de SR-01. La versión congelada de SR-01 es la del commit `31db72d`.

## DEC-032 — H-016 (ORACLE-SR-01) RECHAZADA; hipótesis derivadas solo con nuevo prerregistro
- **Decisión:** aplicar la regla prerregistrada. Las dos celdas primarias (y las 6 de la familia) son REFUTED en EXP-0004, así que H-016 pasa a RECHAZADA.
- **Sin cambios a posteriori:** no se modifican parámetros, umbrales ni reglas de SR-01 v1.0.0.
- **Observaciones que generan hipótesis (no registradas, no confirmatorias):**
  - (a) el acierto de 52–54 % a 300/900 s implica un pago de equilibrio de ≈ 0,86–0,93;
  - (b) mejor acierto en el régimen EXTREME;
  - (c) la fase M15 en ETH a 900 s.
- **Condiciones para estudiarlas:** cualquiera de ellas sería una hipótesis nueva con su propio prerregistro, evaluable solo en datos que no la motivaron (prueba prospectiva o el tramo reservado de DEC-031) y con corrección por multiplicidad.
- **Prohibido:** presentar el escenario de pago 0,90 como rentabilidad.
- **Prueba prospectiva:** SR-01 v1.0.0 sigue congelada y puede evaluarse en los puntos de control previstos como **confirmación de la refutación**. No se ejecuta dinero real ni se distribuyen señales.

## DEC-033 — Contrato primario MA0 y variables de velas de 1 min en el programa de descubrimiento
- **Contexto:** Binance Vision no publica velas de 1 s después del 2025-02-18. La reserva de confirmación y la prospectiva solo tienen, sin reconstrucción desde aggTrades, velas de 1 min.
- **Decisión:**
  - **Contrato primario MA0:** entrada = apertura de la vela siguiente a la decisión; liquidación = cierre de la vela que termina en el vencimiento; redondeo a 0,01; sin solapes.
  - **Robustez obligatoria L1:** DEC-027 con latencia 1 s, donde haya velas de 1 s.
  - **Variables:** solo las calculables con los campos de las velas de 1 min (OHLC, volúmenes, número de operaciones, volumen comprador tomador).
- **Consecuencias:**
  - lo descubierto puede confirmarse y seguirse en prospectiva con datos baratos y publicados a diario;
  - la latencia 0 es optimista, y por eso L1 es un requisito;
  - EXP-0004 midió diferencias de EV ≤ 0,011 entre latencias 0 y 1 s para SR-01.

## DEC-034 — Descubrimiento EXP-0005: correcciones, desviaciones y paso al cribado EXP-0006
- **Auditoría D2 (lectura sola):** no hay fugas de información futura.
- **Correcciones aplicadas antes de congelar:**
  1. valores ausentes como null (en polars `NaN >= x` es verdadero);
  2. umbrales τ de modelos y meta elegidos walk-forward (con los pliegues anteriores), no mirando el OOF;
  3. reselección sin solapes de la unión walk-forward;
  4. deciles por rango medio;
  5. orden garantizado en el cruce de activos.
  Las partes de reglas, descriptiva y meta se reejecutaron; el registro de ensayos conserva todas las ejecuciones.
- **Desviación:** los marcos del cribado se construyeron durante el descubrimiento (preparación de datos, sin análisis). El §2 del programa no lo permitía; queda declarado en el prerregistro de EXP-0006.
- **Presupuesto de cómputo:** la parte de modelos se interrumpió antes de registrar ningún ensayo, por su duración en 4 CPU. Se relanzó con horizontes de 300/900 s, submuestras y LightGBM con 600 iteraciones y tasa 0,05.
- **Decisión:** congelar las 27 candidatas que cumplen la regla mecánica y cribarlas una sola vez en 2024 + ADDITIONAL, según `docs/PREREGISTRATION_EXP-0006.md`. H-017 queda REGISTRADA.
- **Licencia:** los modelos entrenados con datos de Binance Vision se guardan en local y no se publican (MODEL_DISTRIBUTION prohibida por prudencia). Se publican sus huellas.

## DEC-035 — Primera ventaja confirmada en datos independientes; siguiente fase
- **Hecho:** EXP-0007 confirma 3 candidatas (C13, C20, C25) con reglas fijadas antes de ver la reserva 2025. Es el primer resultado positivo de ORACLE.
- **Alcance del resultado:** ventaja estadística sobre precios de referencia de Binance spot (MA0).
  - **No** es rentabilidad demostrada en Quotex ni en otra plataforma.
  - La significación es justa: Holm 0,0496.
  - C20 tiene un posible componente de tendencia.
- **Decisiones:**
  1. **Congelar** C13, C20 y C25 tal como están. Cualquier mejora (combinarlas, filtrar por régimen, nuevas variables) es una candidata NUEVA y solo puede validarse con datos posteriores a su congelamiento (prospectiva).
  2. **Prospectiva** de las 27 candidatas congeladas desde 2026-12-06T02:07Z, con puntos de control 2027-03-07 y 2027-06-07 y α = 0,025 por mirada. C13, C20 y C25 son las primarias.
  3. **Prioridad de investigación:** medir el acuerdo de signo entre la referencia de la plataforma y Binance, y su pago real, sin acceso no autorizado.
  4. **Continuidad del programa:** nuevas familias (variables de 1 s en tiempo real, microestructura, modelos secuenciales si se justifican) solo con descubrimiento en DEV y confirmación en datos nuevos.
- **Prohibido:** dinero real, distribución de señales, martingala.


## DEC-036 — Futuros perpetuos: EXP-0008 y selección de estrategia
- **Contexto:** misión final de despliegue con 50 USDT en Binance USDⓈ-M (ETHUSDT principal, BTCUSDT secundario). Un futuro paga por magnitud, no por dirección, y tiene comisiones, funding y deslizamiento.
- **Hechos (EXP-0008, `docs/research/EXP-0008_FUTURES.md`):**
  1. Las señales binarias confirmadas (C13, C20, C25 y C12 de referencia), operadas como futuros, tienen una ventaja bruta de 0,6–6 pb frente a un coste de 7–11 pb: netas negativas en DEV, 2024 y la reserva 2025. La entrada maker sufre selección adversa.
  2. Las familias nativas (TSMOM, DONCHIAN y RANGE_REV; 20 configuraciones fijadas antes) son negativas en el walk-forward trimestral de DEV en ETH y BTC. Ninguna cumple la regla de candidata (Sharpe OOF ≥ 0,5, total > 0, ≥ 4/6 trimestres).
  3. La mejor configuración a posteriori (ETH TSMOM[72, 24, 0]): +0,21 en 2024 con un IC que incluye 0, y −0,31 en ene–feb 2025.
  4. Capital: ETHUSDT es compatible con 50 USDT a 1× (riesgo real del 1,0–1,5 % por el mínimo de 20 USDT); BTCUSDT es incompatible.
- **Decisión:**
  - **principal:** `FUT-TSMOM-ETH-1H`, definida por completo (`docs/strategies/FUT-TSMOM-ETH-1H.md`), **solo para paper, testnet o Demo**;
  - **alternativa:** ninguna habilitada;
  - **no se ajusta nada más:** la reserva 2025 posterior al 18-02 no se usó para futuros (el control de acceso del entorno denegó una lectura combinada con la semana sandbox y no se buscó otra vía) y el holdout 2026 no se tocó. Una mejora sería una candidata NUEVA (DEV → congelar → datos posteriores).
- **Reproducibilidad:** los scripts que usan artefactos congelados se reejecutaron y producen JSON idénticos byte a byte.

## DEC-037 — Motor de ejecución y decisión de lanzamiento: NOT READY
- **Motor** (`src/oracle/live/`, CLI `oracle-live`):
  - **Conector:** el oficial `binance-sdk-derivatives-trading-usds-futures` 19.0.0, fijado, con `retries=0` (reintentar una orden a mercado a ciegas la duplicaría).
  - **Órdenes:** `clientOrderId` determinista; ante un error transitorio, se consulta antes de reintentar.
  - **Stops:** orden algorítmica `CONDITIONAL` STOP_MARKET closePosition por precio de marca.
  - **Al arrancar:** 1×, margen aislado y modo único.
  - **Datos de mercado:** WebSocket con reconexión, más respaldo REST.
  - **Conciliación y PnL:** el exchange es la fuente de verdad; el PnL sale del historial de ingresos.
  - **Interruptores:** pérdida diaria, pérdidas seguidas, errores de API, reloj y retraso de datos.
  - **Panel** local de solo lectura y **autoprueba** de extremo a extremo.
- **Defecto encontrado y corregido durante el desarrollo:** el simulador exigía el nocional mínimo también a las órdenes reduce-only. Una posición abierta al mínimo no podía cerrarse si el precio bajaba, y el motor se detenía. Binance exime a reduce-only (mensaje de -4164). Hay prueba de regresión.
- **Verificado:**
  - todas las pruebas (incluida la reproducción exacta del backtest), con ruff y mypy sin incidencias;
  - conectividad pública REST y WebSocket con el testnet mediante el SDK oficial;
  - autoprueba superada en el simulador.
- **No verificado:** ejecución en **Binance Demo Trading**. La API respondió 451 («restricted location») desde el entorno de desarrollo, y las claves de Demo deben crearse en el equipo del usuario. No se presenta la simulación como ejecución en Demo.
- **Decisión: NOT READY.** No hay una estrategia con expectativa neta positiva demostrada; la ruta de binarias tampoco está habilitada (no hay plataforma legítima verificada). `live` queda bloqueado por código hasta que exista un certificado `READY_FOR_LIVE_PILOT` con la evidencia de `docs/LAUNCH_DECISION.md` §5, más la confirmación explícita del usuario.
- **Prohibido:** dinero real, martingala, apalancamiento > 1× y credenciales en archivos versionados.

## DEC-038 — Misión 006: programa de descubrimiento de futuros y gobernanza de ventanas
- **Contexto:** la Misión 006 pide una estrategia propia de futuros (no traducir señales binarias), con validación sobre precios del perpetuo y el holdout 2026 protegido hasta congelar.
- **Ventanas:**
  - DEV 2022–2023: descubrimiento;
  - 2024-01-08 … 2025-12-31: selección; la reserva 2025 ya no es confirmación, porque se abrió en EXP-0007/0008;
  - holdout 2026: una sola confirmación de la estrategia congelada y publicada, informada por semestres (2026-H2 es posterior al corte de conocimiento del modelo).
  Protocolo en `docs/research/PREREGISTRATION_EXP-0009.md`, publicado antes de ejecutar (`8b0e44e`, adenda `60ef600`).
- **Mínimo privilegio en el acceso:** nuevo modo de carga `allow_only`. Abre solo la ventana nombrada, con motivo y auditoría, y recorta las demás. Así la selección lee la reserva 2025 sin tocar la semana sandbox 2024-W01, y la confirmación lee el holdout sin abrir nada más. Tiene pruebas.
- **Datos nuevos** (Binance Vision, gobernados): posicionamiento (`metrics`: OI y ratios largo/corto cada 5 min, con ratios ausentes en tramos de 2022 guardadas como nulos) y prima perpetuo/índice de 1 h.
- **Datos descartados:** profundidad del libro (solo desde 2023), mejores precios (solo 2023-05…2024-03) y liquidaciones (no publicadas para UM). No se simulan flujos de órdenes a partir de velas OHLC; el desequilibrio tomador sale del volumen tomador real de las velas.
- **H-018** registrada (PROPOSE + REGISTER) antes del cribado.

## DEC-039 — Derechos de datos: re-derivar con la API oficial antes de operar
- **Hechos** (`docs/research/M006_DATA_RIGHTS.md`):
  - los términos de Binance Vision (§2.4) extienden su régimen a modelos e indicadores derivados;
  - §4.2 prohíbe usar los datos para operar en vivo;
  - los términos de Binance contemplan sistemas de trading automatizados mediante la API (sujetos a sus términos).
- **Decisión:**
  - la investigación se hace con Vision (§4.1);
  - una estrategia que vaya a operarse se re-deriva y comprueba con datos de la API oficial (conector Binance del usuario en solo lectura, o su clave);
  - se prefieren insumos con historia completa en la API (velas, funding y prima);
  - una estrategia que dependa de OI o ratios históricos necesitaría un proveedor con licencia antes de operarse;
  - el panel móvil usa solo datos de la API oficial.
- No es asesoramiento jurídico: el usuario debe confirmar su caso.

## DEC-040 — Orden de las filas del posicionamiento (metrics) de Binance Vision
- **Hecho:** desde el 2024-03-04, 650 archivos diarios de `metrics` de ETHUSDT traen sus filas sin orden cronológico, sin marcas duplicadas ni solapes entre días. El validador rechazó el conjunto (`time_sorted`), como debía.
- **Decisión:** como en DEC-020, se ordena por marca de tiempo dentro de cada archivo SOLO si las marcas son únicas. Con duplicados no se toca y el validador rechaza. Queda en la transformación del manifiesto (`parse_metrics v2`) y tiene prueba.

## DEC-041 — Misión 006: ninguna estrategia confirmada; la mejor candidata falla en el holdout 2026
- **Selección (EXP-0010):** ninguna de las 4 familias que pasaron el cribado de DEV superó la
  selección 2024-2025 con Holm. No hay estrategia principal ni alternativa.
- **Mejor candidata (prerregistro EXP-0012, criterio declarado antes de abrir 2026):**
  - H-023 EFFICIENT_TREND en ETHUSDT [L = 24, er = 0,4, h = 48], stop de 15 × ATR24;
  - congelada y publicada en `3dc326b`.
- **Confirmación única en el holdout 2026:** −42,8 pb por operación (98 operaciones, p = 0,77) →
  **NO CONFIRMADA** (`0c94b33`).
- **Diagnóstico post hoc** (no cambia el veredicto):
  - pérdida en bruto, sobre todo en los largos;
  - la variante era un pico aislado;
  - el ranking de variantes de 2024-2025 no predijo el de 2026 (correlación de rangos −0,40).
- **Consecuencias:**
  - El holdout 2026 queda **usado**: no confirma ninguna otra estrategia de ETHUSDT/BTCUSDT. Los
    datos limpios que quedan son prospectivos.
  - La candidata pasa a observación prospectiva simulada (EXP-0013, evaluación final 2027-12-08).
  - **Sin dinero real.** Con 50 USDT, la regla de riesgo (máximo 1,5 % hasta el stop) impide
    además operarla: harían falta ≈ 200 USDT.

## DEC-042 — Panel móvil: la señal se calcula en el teléfono con el conector del usuario
- **Panel:** artifact privado (`dashboard/m006/index.html`) que declara solo
  `futures_usds_klineCandlestickData` del conector «Binance MCP», en solo lectura y sin
  herramientas de órdenes. Calcula la regla H-023 en el propio teléfono.
  - Ya no depende de una sesión de Claude ni de tareas programadas que consuman el plan del usuario.
  - Usa la API oficial (DEC-039).
- **Fidelidad:**
  - `tests/test_dashboard_core.py` ejecuta el núcleo JS en Node y lo compara con
    `simulate`/`open_position`/`size_position` de Python, en escenarios sintéticos con huecos y
    stops: operaciones, posiciones, stops y tamaños idénticos;
  - el PnL del panel omite el funding (≈ 0-2 pb por operación en el backtest).
- `oracle.futures.live_state` y `experiments/m006_update_state.py` quedan como implementación de
  referencia en Python.

## DEC-043 — Misión 007: sin ventaja demostrada; el carry de funding queda en observación
- **Protocolo:** prerregistro, adenda y ronda 2 publicados antes de cada paso
  (`docs/research/PREREGISTRATION_M007*.md`).
- **Resultado por etapa:**
  - universo de 30 perpetuos sin sesgo de supervivencia, 14 familias y 126 variantes;
  - DEV: pasa XS_PREMIUM; en selección falla (PBO 0,60);
  - ronda 2: ninguna pasa Holm; mejor candidata XS_CARRY;
  - confirmación única con 26 activos nunca abiertos: +3,45 pb/día, p 0,162 → **NO CONFIRMADA**.
- **Decisión:** resultado C. Sin dinero real y sin depósito. M7_XS_CARRY [H=72, q=1/3, R=72] pasa
  a observación prospectiva simulada.
- **Capital** si algún día se validara: mínimo técnico ≈ 281 USDT y recomendado ≈ 500 USDT. Con 50
  USDT no es operable.
- **Ventanas usadas:** la confirmación 2025-02-19 … 2026-12-01 de los activos distintos de BTC y
  ETH queda usada. Lo limpio que queda es prospectivo.

## DEC-044 — Misión 008: carry cubierto spot–perpetuo sin ventaja demostrada
- **Protocolo:** `docs/research/PREREGISTRATION_M008.md`, publicado antes de calcular (942039e).
  Universo de confirmación definido por regla, con 20 activos nunca abiertos.
- **Resultado:**
  - en desarrollo solo pasa la cobertura pasiva (+0,81 pb/día, t 7,0, Holm);
  - las variantes que eligen pares pierden por rotación;
  - confirmación única: −0,065 pb/día, p 0,768 → **NO CONFIRMADA**.
- **Decisión:** resultado C. Sin dinero real y sin recomendar depósito. La cobertura pasiva queda en
  observación prospectiva SIMULADA (`M008_paper_ledger.jsonl`). H-020 pasa a EN_INVESTIGACION.
- **Ventanas usadas:** la confirmación 2025-02-19…2026-12-01 de los 20 activos de
  `M008_universe.json`. Queda sin usar el resto de perpetuos elegibles (~170) y todo lo prospectivo.
- **Panel:** el mismo artifact pasa a «ORACLE · panel M008». Su declaración añade solo
  `spot_tickerPrice` (lectura) a `futures_usds_symbolPriceTicker`.

## DEC-045 — Misión 009: recuperación binaria, auditoría ETH TREND y motor forense
- **Binarias:**
  - C13, C25 y C20 quedan en prospectiva con el protocolo de EXP-0006 §6 sin cambios, más el addendum
    `PREREGISTRATION_M009_BINARY.md` (monitor siempre válido y libro con cadena de hashes);
  - ninguna plataforma está autorizada por la CMF: solo DEMO o sombra de datos públicos.
- **ETH TREND:**
  - reproducción independiente: los números de v8 y v8.1 cuadran;
  - estado **PROMETEDORA_NO_CONFIRMADA**: todo dentro de muestra, concentración en ~10 tendencias y
    riesgo por operación ~5 % (más que el techo del 1,5 %);
  - v8, v8.1 y v8.3 quedan congeladas;
  - `eth81.py` NO se ejecuta: escribe en Binance sin modo de solo lectura.
- **Descubrimiento:**
  - base forense v1 y H1-H5 propuestas (H-021…H-025);
  - nada de M009 es confirmatorio.

## DEC-046 — M010.1: C25 se evalúa con su meta-modelo congelado solo en local (T+1)
- **Evaluador:** `experiments/m010_c25.py` reproduce exactamente el canal congelado: decisiones
  idénticas y EXP-0006 reproducido (2.415/1.400/1.012/3). Usa solo información ≤ t.
- **Requisito:** ≥ 31 días de velas de 1 min por la variable de régimen a 30 días.
- **Ejecución en vivo dentro del Artifact: bloqueada.** El modelo se entrenó con Binance Vision, y
  la licencia no permite alojarlo, distribuirlo ni usarlo en vivo (`config/licenses.yaml`, DEC-039).
- **Alternativa:** el evento base se registra en el panel antes del vencimiento y la decisión del
  modelo se calcula T+1 en local.
- **Sin cambios:** C13, C20 y los protocolos prospectivos.

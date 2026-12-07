# Limitaciones conocidas

**Versión:** 1.1 (2026-12-05, post-auditoría) · v1.0 en `docs/history/v1.0/KNOWN_LIMITATIONS.md`.
Marcas: **[nueva]** detectada en la auditoría · **[resuelta]** · **[vigente]**.

## Entorno
- [vigente] No es Windows 11: contenedor Linux; código portable, no probado en Windows.
- [resuelta parcialmente] **Contenedor efímero:** el código y la documentación están publicados en GitHub (DEC-025). Los datos descargados (`data/`, varios GB) no se versionan y se perderían con el contenedor; son reproducibles desde la fuente con los scripts.
- [nueva] **Etiquetas de anclaje no publicadas:** el proxy de la sesión rechaza el push de etiquetas (HTTP 403); la rama `main` no tiene protección contra force push.
- [vigente] Red desde este entorno: Binance REST (451), Dukascopy (429), Quotex (desafío de Cloudflare, 403). API de GitHub habilitada solo para `jhohanMH/Binaria` (no para `binance/binance-public-data`); push de etiquetas denegado por el proxy (403).

## Gobernanza de datos protegidos
- [resuelta] Preregistro sin anclaje externo: anclado en GitHub el 2026-12-05T19:21:52Z (hora del servidor). Sigue siendo reescribible por el titular mientras `main` no esté protegida.
- [nueva] **Conocimiento previo del investigador:** el modelo tiene datos de entrenamiento hasta ~junio de 2026; el holdout no es ciego respecto de su conocimiento general de enero–junio de 2026.
- [resuelta] Ingesta sin guarda del holdout (DEF-002).
- [resuelta] Autorización genérica sin nombrar ventana (DEF-003).
- [resuelta] Sin protección prospectiva (DEF-004).
- [resuelta] Semana ya examinada reutilizable (DEF-005).
- [vigente] La guarda protege la ruta del paquete, no los archivos.
- [nueva] `code_version()` marca `+dirty` también por archivos no versionados (resultados aún no confirmados). Es conservador, pero exige leer la nota del registro de experimentos.

## Datos
- [vigente] Forex sin fuente verificada; OTC sin datos.
- [vigente] Spot de Binance sin bid/ask. El bid/ask disponible es del perpetuo (otro instrumento) y solo de un día.
- [nueva] **Inconsistencia entre resoluciones de Binance** (1h frente a 15m) en cuatro horas identificadas; no arbitrada.
- [nueva] **bookTicker USD-M no cronológico** en origen (reordenado con verificación, DEC-020).
- [actualizada] Velas spot de 1 s de BTCUSDT y ETHUSDT 2022-01-01 … 2025-02-18 ya ingeridas (EXP-0004; 38 meses por activo, SHA-256 verificados). Binance Vision no publica velas de 1 s después del 2025-02-18: después hay que reconstruirlas desde aggTrades.
- [nueva] **Huecos de origen** en las velas de 1 s: 12.993 segundos (BTC) y 12.992 (ETH) en 8 meses, con un máximo de 4.818 s el 2023-03-24. Además, velas vacías con cierre truncado (DEC-029). No se rellenan.
- [nueva] Solo dos activos muy correlacionados y una sola fuente (Binance spot) para SR-01.

## Metodología
- [nueva] **Sensibilidad extrema a la latencia:** 1 s cambia el 4,1 % de los resultados a 60 s. La latencia de 1 s es un supuesto no medido.
- [nueva] **Sensibilidad a la referencia de precio:** entre el 1,6 % y el 9,6 % de resultados distintos a 60 s.
- [nueva] **Filtro de atípicos:** no distingue errores de barridos reales cortos; sus marcas no deben usarse para excluir datos (DEC-022).
- [vigente] Intervalos t-iid en `mean_return_interval` (el bootstrap por bloques ya se usa en los experimentos; falta integrarlo en la librería de validación, Fase 4).
- [resuelta] Tamaño muestral por aproximación normal: sustituido por la prueba exacta, el DEFF y los empates (EXP-0002).
- [nueva] **SR-01:** la latencia de 0,5 s y la mediana de 1 s (DEC-024) no son representables con velas de 1 s y quedan fuera de EXP-0004. Los precios son referencias de Binance spot, no precios ejecutables ni contractuales. La definición de shock (mínimo intrabarra frente a σ de cierre a cierre) duplica la frecuencia nominal de |z| ≥ 2.
- [nueva] **Régimen prospectivo distinto:** desde 2026-02-12 hay indicios de ráfagas de flujo alineadas con marcas de 5 min en Binance (`docs/strategies/ORACLE-SR-01_LITERATURE.md` §3).
- [vigente] Las diferencias de acierto de EXP-0001-v2 se midieron con estrategias **no informativas**. El efecto sobre estrategias informativas no se ha medido para no examinar señales predictivas fuera del protocolo.

## Licencias
- [nueva] Commit exacto del texto de términos de Binance no fijado (solo hash del texto y fecha "Last Updated").
- [vigente] PAPER_TRADING y MODEL_DISTRIBUTION no autorizados con datos de Binance Vision.

## Regulatorio
- [vigente] No verificado en el buscador de la CMF; conclusiones jurídicas no establecibles (`FASE_0_VIABILIDAD.md` §A.3).

## Ejecución (motor `oracle-live`, DEC-037)
- [nueva] **Ejecución en Binance Demo Trading no verificada** desde el entorno de desarrollo (la API responde 451 «restricted location»). La autoprueba `selftest --mode demo` debe ejecutarla el usuario en su equipo, con sus claves de Demo.
- [nueva] Filtros y comisiones de **producción** no leídos desde el entorno de desarrollo. Los análisis usan los del testnet; el motor lee los reales al arrancar.
- [nueva] La URL del WebSocket de Demo (`wss://demo-fstream.binance.com`) viene de la documentación de Binance, no de las constantes del SDK. Si fallara, el respaldo REST entrega las velas con unos 15 s de retraso.
- [nueva] PnL por operación: se toma del historial de ingresos en la ventana [ejecución de entrada − 250 ms, ejecución de salida + 250 ms]. Si las horas de Binance difirieran más que eso, cambiaría la atribución entre operaciones contiguas, no el total. La autoprueba concilia contra las ejecuciones.
- [nueva] Un hueco de precio puede superar la pérdida prevista por el stop (disparo por precio de marca). El margen aislado a 1× limita la pérdida a la posición.
- [nueva] El modo paper no conserva la posición simulada entre reinicios. Usa datos de la API pública de Binance, nunca de Binance Vision (la licencia de Vision no permite PAPER_TRADING ni LIVE_EXECUTION).
- [nueva] Un símbolo y una estrategia por proceso; solo modo de posición único (One-way).

## Misión 006 (futuros propios, DEC-041/042)
- [nueva] **Holdout 2026 usado** por la confirmación única de H-023 (NO CONFIRMADA). Ya no confirma
  ninguna otra estrategia de ETHUSDT/BTCUSDT; lo que queda limpio es prospectivo (desde 2026-12-08).
- [nueva] **Potencia baja de la prueba prospectiva:** con ≈ 100 operaciones al año, solo detecta
  ventajas de ≳ 120 pb por operación en un año (EXP-0013 §3).
- [nueva] **Sin liquidaciones históricas** en Binance Vision. Libro de órdenes solo desde 2023.
  Mejores precios solo de 2023-05 a 2024-03.
- [nueva] **H-032** (Donchian diario) no generó operaciones con sus umbrales: queda sin evaluar.
- [nueva] **Panel móvil:**
  - el PnL simulado omite el funding (≈ 0-2 pb por operación);
  - su historial empieza con la ventana de 500 velas, así que la primera operación puede diferir
    del backtest completo por la regla de no solapamiento;
  - el permiso del conector lo concede el usuario en la app.
- [nueva] **Filtros de producción** leídos con el conector el 2026-12-06. El `exchangeInfo` llegó
  con un `serverTime` ≈ 27 h anterior (posible caché del conector). El motor los vuelve a leer al
  arrancar.

## Misión 007 (multiactivo, DEC-043)
- [nueva] **Ventana de confirmación usada:** la de 2025-02-19…2026-12-01 de los activos distintos de
  BTC y ETH ya se usó en la confirmación del carry. Lo limpio que queda es prospectivo.
- [nueva] **Datos históricos:** sin OI multiactivo; sin libro de órdenes después de 2024-03; las
  velas de 1 h, el funding y la prima vienen de Binance Vision (solo investigación).
- [nueva] **Desempate del funding:** el backtest desempata el funding exacto por redondeo de coma
  flotante y la cartera simulada suma de forma exacta. Pueden diferir solo con empates exactos.
- [nueva] **Cartera simulada (paper):** no aplica el filtro de antigüedad ni la banda del 25 %; la
  banda la aplica quien ejecuta (guía de Android).
- [nueva] **Especialistas interrumpidos:** funding/posicionamiento y ML no terminaron por el límite
  de uso. Las redes secuenciales no se probaron (decisión de coste/beneficio).

## Misión 008 (carry cubierto, DEC-044)
- [nueva] **Ventana usada:** la de 2025-02-19…2026-12-01 de los 20 activos de
  `M008_universe.json`, además de las de M007.
- [nueva] **Fuera de activo, no fuera de tiempo:** la confirmación compartió periodo con la de M007.
  Lo realmente independiente es lo prospectivo.
- [nueva] **Margen entre carteras:** el backtest reequilibra spot y perpetuo como si fueran un solo
  saldo. En Binance son carteras separadas: reponer el margen del corto exige transferencias
  internas (mediana de 7,4 por par y año en desarrollo) que el sistema no hace.
- [nueva] **Ticks actuales:** se usan los de hoy, no los históricos; si se desconocen, 1 pb.
- [nueva] **Spot de 2026-11:** viene de archivos diarios, porque el mensual aún no estaba publicado.
- [nueva] **Libro SIMULADO:** el funding es el último liquidado y lo actualiza quien ejecuta
  `m008_paper.py`. El panel solo actualiza precios.

## Misión 009 (DEC-045)
- [nueva] **Binarias:**
  - el libro prospectivo usa la referencia de Binance (contrato MA0), no el precio de una
    plataforma;
  - ninguna plataforma está autorizada por la CMF;
  - el panel solo registra señales mientras está abierto.
- [nueva] **ETH TREND:**
  - reproducción dentro de muestra, con datos 2025-2026 ya usados;
  - sin la semana sandbox 2024-W01;
  - spot sin 5 meses de 2020-2021, excluidos por integridad;
  - el selector anual no se puede reproducir (falta código del autor).
- [nueva] **Forense:** la evaluación de filtros por operación ignora la dependencia de trayectoria.
  La evaluación válida es la reejecución completa.

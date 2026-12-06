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

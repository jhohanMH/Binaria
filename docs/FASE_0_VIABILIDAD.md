# FASE 0 — Informe de viabilidad

**Versión:** 1.1 (2026-12-05, tras la auditoría adversarial AUD-0001…0006) · **Versión anterior:** 1.0, conservada literal en `docs/history/v1.0/FASE_0_VIABILIDAD.md`.
No constituye asesoramiento legal ni financiero.

## Historial de correcciones (v1.0 → v1.1)

| # | Afirmación en v1.0 | Corrección en v1.1 | Evidencia |
|---|---|---|---|
| C1 | "Holdout REAL fijado" como prueba final | Es un **holdout histórico ciego** (no prospectivo); se crea una prueba prospectiva separada desde 2026-12-06 | AUD-0001, DEC-014 |
| C2 | Las etiquetas con velas discrepan de las exactas un 2,78 % por su **resolución** | **Atribución errónea.** Con decisiones alineadas al minuto y sin latencia, la apertura de la vela reproduce exactamente "primera operación ≥ t" (0 discrepancias en 60.432 decisiones). La discrepancia procede de la **latencia** (1 s) y de la **regla** de selección de precio. Además, la cifra de un día no era representativa de la semana (4,06 % en BTC a 60 s) | EXP-0001-v2 |
| C3 | Las 47 marcas eran "operaciones legítimas de tamaño mínimo" | Generalización incorrecta a partir de 8 ejemplos de un día tranquilo. En la semana, las marcas se concentran 40× en el desplome del 3-ene y su nocional mediano (293 USDT) **supera** al del conjunto (55 USDT) | AUD-0004 |
| C4 | ~3.800 / ~10.500 operaciones (aprox. normal) | Prueba exacta: n estable **3.883 / 10.593**. Además: operaciones ≠ observaciones independientes (DEFF hasta 11) | EXP-0002 |
| C5 | Quotex "no viable por vías legítimas" y "términos inaccesibles (HTTP 403)" | Un 403 de un desafío anti-bots **en este entorno** no prueba imposibilidad universal. Se distinguen tres ausencias (§A.5) | AUD-0005 (este informe) |
| C6 | "Licencia no comercial" sin versión fijada | Versión, fecha y SHA-256 del texto registrados; usos permitidos y prohibidos con puerta en el código | DEC-016, `config/licenses.yaml` |
| C7 | La ingesta podía tocar el holdout (defecto latente) | Corregido: autorización explícita y registrada, informes sellados | DEF-002, DEC-015 |

---

## Resumen ejecutivo (v1.1)

| Área | Veredicto | Motivo principal |
|---|---|---|
| REAL cripto spot (BTC/USDT, ETH/USDT) | **Viable para investigación histórica**, no para operativa | Datos íntegros y verificados (AUD-0003). Licencia CC BY-NC-SA + términos de Binance Vision: solo investigación personal no productiva. |
| REAL perpetuos USD-M (contexto) | **Viable como contexto** (regímenes, funding) | 2022–2025 verificado; velas de 15 min o más no validan horizontes de 60–900 s. |
| REAL Forex | **Pendiente** | Sin fuente bid/ask verificada. |
| OTC (Quotex) | **Bloqueado** | Sin método de acceso verificado a datos contractuales; reglas de liquidación no verificadas. No se ha demostrado imposibilidad universal. |
| Reconstrucción de vencimientos | **Posible en cripto con operaciones, pero muy sensible** | 1 s de latencia cambia el 4,1 % de los resultados a 60 s (BTC); otras referencias de precio, entre el 1,6 % y el 9,6 %. |
| Aritmética y potencia | **Muy exigente** | Equilibrio 55,56 % (pago 0,80); 10.593 observaciones *independientes* por segmento con 100 pruebas; DEFF 3,8–11 con decisiones solapadas. |

---

## A. Plataforma Quotex y marco regulatorio

### A.1 Advertencias de reguladores extranjeros

| Regulador | Contenido | Estado |
|---|---|---|
| CNMV (España), 28-06-2021 | `quotex.io/es`, QUOTEX LTD y AWESOMO LTD "is not authorised to provide the investment services detailed in Article 140" de la Ley del Mercado de Valores | **Verificado** (PDF y buscador de la CNMV) |
| CMVM (Portugal, 2023), CONSOB (Italia), CVM (Brasil, 2025), FCA (Reino Unido) | Advertencias sobre entidades vinculadas a Quotex | **No verificado** (solo fuentes secundarias) |
| ESMA (UE) | Prohibición temporal de binarias a minoristas, expirada el 01-07-2019 porque la mayoría de autoridades nacionales adoptó medidas permanentes al menos igual de estrictas | **Verificado** (contexto, no menciona a Quotex) |
| ASIC (Australia), REP 626 | 80 % de clientes de binarias perdió dinero (revisión de 2017); "negative expected returns" | **Verificado** (contexto) |

Una advertencia extranjera indica falta de autorización en esa jurisdicción. No es una calificación jurídica en Chile.

### A.2 Registros y alertas chilenos (CMF)

| Comprobación | Resultado |
|---|---|
| Página "Alertas ciudadanas" (lectura literal parcial) y comunicado "plataformas de inversión no reguladas" (05-08-2025) | **No mencionan Quotex** |
| "Buscador de entidades supervisadas" de la CMF | **No consultado** por ORACLE (formulario interactivo) → pendiente para el usuario |
| Otras alertas o listados de la CMF | No revisados |

La ausencia de mención en las páginas leídas **no** prueba que no existan alertas ni registros.

### A.3 Conclusiones jurídicas que NO pueden establecerse con la información disponible
- Si Quotex o su entidad operadora están autorizadas, registradas o prohibidas en Chile.
- Si ofrecer o contratar opciones binarias con una plataforma extranjera es lícito para un residente en Chile, y con qué obligaciones fiscales.
- Qué entidad es contraparte de los contratos (las fuentes secundarias citan entidades distintas e inconsistentes).
- Si las reglas contractuales permiten automatización o extracción de datos.
Para cualquiera de estas cuestiones se necesita asesoramiento legal profesional.

### A.4 Riesgo estructural del dominio OTC
Fuentes secundarias no verificadas afirman que la serie OTC la genera la propia plataforma contraparte. De confirmarse, cualquier regularidad sería propiedad de un generador que la contraparte controla y puede cambiar, y la liquidación no sería verificable frente a un precio independiente.

### A.5 Acceso a datos: tres ausencias distintas

| Ausencia | Estado | Qué la resolvería |
|---|---|---|
| **API pública documentada** | No encontrada (búsquedas; sitio oficial inaccesible desde el entorno) | Documentación oficial de la plataforma o respuesta escrita de soporte |
| **Históricos contractuales** (apertura, liquidación, pago y resultado acreditados) | No se conoce mecanismo de acceso | Exportación del propio historial del usuario, si los términos lo permiten |
| **Método de acceso verificado** desde ORACLE | Ninguno. Los dominios responden con un desafío de Cloudflare (HTTP 403) **a este entorno** | Un método legítimo comprobado (no la evasión del desafío) |

El 403 no demuestra imposibilidad universal: solo que no hay acceso automatizado desde este contenedor. No se usará ninguna librería no oficial que reproduzca el protocolo privado (p. ej. `pyquotex`), ni scraping, ni evasión de protecciones (DEC-010). **OTC permanece bloqueado.**

---

## B. Fuentes de mercado real

### B.1 Binance Public Data (verificada)
- **Términos aplicables:** `TERMS_AND_CONDITIONS.md`, "Last Updated: August 26, 2026", obtenido el 2026-12-05 a las 13:04:23 UTC y de nuevo a las ~14:05 UTC, idéntico. SHA-256 `99c4921dbe023cd68c1a447775707d621453cc78aec6ac0bfe2e6c06a5114ee0`. Copia local de evidencia en `data/licenses/` (no versionada). El commit de git exacto no pudo fijarse (la API de GitHub no está habilitada en la sesión).
- **Alcance:** todos los archivos descargados el 2026-12-05 (spot klines/aggTrades; futuros USD-M klines, fundingRate, indexPriceKlines, markPriceKlines y bookTicker).
- **Usos permitidos en ORACLE:** METHODOLOGY, HISTORICAL_RESEARCH.
- **Usos no autorizados:** LIVE_EXECUTION, SIGNAL_DISTRIBUTION, COMMERCIAL_DISTRIBUTION y MODEL_DISTRIBUTION (prudencia, §4.5). PAPER_TRADING queda pendiente de una fuente en vivo con términos compatibles.
- **Condición:** §4.1 limita el backtesting a investigación "purely personal non-production". Cualquier uso profesional o comercial requiere una licencia empresarial de Binance (§3.4).

### B.2 Datos integrados y verificados (AUD-0003)

| Serie | Esperadas | Reales | Huecos | Duplicados | Sumas re-verificadas hoy |
|---|---|---|---|---|---|
| Velas 1m BTCUSDT spot, 2024-01-01..07 | 10.080 | 10.080 | 0 | 0 | 7/7 |
| Velas 1m ETHUSDT spot, 2024-01-01..07 | 10.080 | 10.080 | 0 | 0 | 7/7 |
| aggTrades BTCUSDT, 2024-01-01..07 | 9.412.349 (rango de ids) | 9.412.349 | 0 | 0 | 7/7 |
| aggTrades ETHUSDT, 2024-01-01..07 | 4.066.543 | 4.066.543 | 0 | 0 | 7/7 |
| aggTrades BTCUSDT, 2024-01-02 (dataset v1.0) | 1.735.137 | 1.735.137 | 0 | 0 | 1/1 |
| Velas 15m perpetuo BTC / ETH, 2022–2025 | 140.256 c/u | 140.256 c/u | 0 | 0 | 48/48 c/u |
| Funding BTC / ETH, 2022–2025 | 4.383 c/u | 4.383 c/u | — | 0 | 48/48 c/u |
| Índice y marca 1m BTC / ETH, 2024-01-01..07 | 10.080 c/u | 10.080 c/u | 0 | 0 | 7/7 c/u |
| bookTicker perpetuo BTC, 2024-01-02 | — | 18.518.655 | — | 0 | 1/1 |

**Aclaración de las "10.080 velas":** son **por activo** (7 días × 1.440 minutos). Hay dos series de 10.080 (BTC y ETH): 20.160 velas spot en total.

Controles cruzados:
- velas de 1 minuto frente a velas reconstruidas desde aggTrades: 0 discrepancias de OHLC o número de operaciones en 20.160 minutos (volúmenes con diferencias ≤ 2·10⁻¹²);
- todos los datasets se re-derivan idénticos desde RAW;
- las velas reconstruidas con el código nuevo reproducen los mismos identificadores de dataset de la v1.0.

### B.3 Paquete subido por el usuario (perpetuos 2022–2025) — AUD-0006
- Declara proceder de Binance Vision USD-M y haber verificado 576/576 checksums. ORACLE no puede verificar esa afirmación directamente: los CSV ya están procesados.
- **Verificación independiente:**
  - velas de 15 min y funding: **idénticos** a los originales de Binance (0 discrepancias);
  - huellas de los CSV: coinciden con las del `LEEME.txt`;
  - velas de 1h: idénticas a los originales horarios de Binance en los meses comprobados.
- **Inconsistencia propia de Binance:** en 2023-11-10 15:00–16:00 (BTC) y 2025-01-29 01:00–02:00 (BTC y ETH), las velas horarias de Binance no coinciden con la suma de sus velas de 15 min (p. ej. 153.509 frente a 17.319 operaciones). Qué serie es correcta está **pendiente** de arbitrar con aggTrades.
- **Decisión:** ORACLE usa los datasets normalizados desde los originales y nunca mezcla resoluciones del proveedor (DEC-023).

### B.4 No verificadas
- **API REST de Binance:** HTTP 451 desde este entorno.
- **Dukascopy:** HTTP 429.
- **TrueFX, HistData, OANDA, Kraken, Coinbase, Bitstamp:** términos y formatos no evaluados.
- **Forex:** sin fuente.

---

## C. Viabilidad de los vencimientos (EXP-0001-v2)

**Referencia base:** último precio negociado de Binance spot con las reglas de ORACLE (latencia 1 s). **No demuestra** cómo liquidaría Quotex ni ninguna plataforma. Las demás referencias son análisis de sensibilidad, no equivalencias contractuales.

Discrepancia de resultados frente a la base (semana 2024-01-01..07, 10.064–10.078 decisiones por celda; intervalo del 95 % por bootstrap de bloques):

| Comparación | BTC 60 s | BTC 300 s | BTC 900 s | ETH 60 s | ETH 900 s |
|---|---|---|---|---|---|
| Latencia 0 s frente a 1 s | **4,14 %** [3,70–4,61] | 1,22 % | 0,61 % | 3,66 % | 0,73 % |
| Regla: primera ≥ t frente a última ≤ t (0 s) | 1,36 % | 0,14 % | 0,07 % | 1,13 % | 0,14 % |
| Representación: apertura de vela frente a primera ≥ t | **0,00 %** | 0,00 % | 0,00 % | 0,00 % | 0,00 % |
| Apertura de vela (método v1) | 4,06 % | 1,19 % | 0,63 % | 3,60 % | 0,71 % |
| Mediana de operaciones, 1 s | 3,33 % | 0,97 % | 0,47 % | 3,14 % | 0,63 % |
| VWAP 5 s | 6,33 % | 2,28 % | 1,18 % | 5,92 % | 1,47 % |
| VWAP 10 s | 9,63 % | 3,71 % | 2,02 % | 9,22 % | 2,33 % |
| Índice de Binance (1m) | 7,44 % | 2,92 % | 1,60 % | 6,67 % | 2,01 % |
| Precio de marca (1m) | 8,04 % | 2,99 % | 1,83 % | 7,38 % | 2,08 % |
| Mid bid/ask del perpetuo (1 día) | 4,73 % | 2,65 % | 1,33 % | — | — |

Interpretación:
1. **Discrepancia ≠ sesgo de acierto.** Para estrategias no informativas:
   - "siempre CALL" con velas: Δacierto +0,09 pp (IC [−0,21; +0,42]);
   - 1.000 direcciones aleatorias: |Δ| ≤ 0,56 pp;
   - la cota |Δacierto| ≤ tasa de discrepancia se cumple en todos los casos;
   - excepción: el índice a 60 s sesga el acierto de "siempre CALL" en +0,59 pp (IC [+0,09; +1,10]).
2. **Riesgo para estrategias informativas.** Las discrepancias se concentran en movimientos pequeños: el 26 % de las decisiones con movimiento < 0,5 pb cambia de resultado, frente al 0 % con ≥ 10 pb. Una estrategia cuyas señales se correlacionen con esas situaciones, o con el primer segundo tras la decisión, puede ver ese error amplificado. Un supuesto de latencia erróneo puede **crear o destruir** una ventaja aparente de 2 pp a 60 s.
3. **Variación temporal:** entre 34 y 85 discrepancias por día (más en fin de semana y Año Nuevo) y entre 2,1 % y 5,7 % por hora UTC. Autocorrelación de orden 1 pequeña (0,03–0,10).
4. **Empates:** en la semana, 1,39 % (BTC) y 1,24 % (ETH) a 60 s; ≤ 0,3 % a 300–900 s.

---

## D. Potencia estadística (EXP-0002)

**Planteamiento:**
- H0: p ≤ p0 = 1/(1+r) sobre operaciones no empatadas (empate reembolsado; EV ≤ 0).
- H1: p = p0 + δ.
- Prueba binomial exacta unilateral; α familiar 0,05 con Bonferroni (α/m); potencia 0,80; operaciones **independientes**.

| Pago neto | δ | m | n aprox. normal | n exacto (primero) | **n exacto estable** |
|---|---|---|---|---|---|
| 0,80 | 0,02 | 1 | 3.803 | 3.816 | **3.883** |
| 0,80 | 0,02 | 100 | 10.518 | 10.512 | **10.593** |
| 0,80 | 0,01 | 100 | 42.118 | 42.088 | 42.266 |
| 0,80 | 0,05 | 100 | 1.676 | 1.677 | 1.706 |
| 0,70 | 0,02 | 100 | 10.306 | 10.294 | 10.356 |
| 0,90 | 0,02 | 100 | 10.630 | 10.627 | 10.718 |

Sensibilidad (pago 0,80; δ = 0,02):
- **Solapamiento** (decisiones cada 60 s): DEFF = 1,00 (60 s), 3,78 (300 s) y 10,99 (900 s); en el sandbox, empíricamente 3,69 y 9,84 (BTC). Una semana de decisiones por minuto a 900 s (10.064) equivale a ~916 observaciones independientes.
- **Correlación serial AR(1):** DEFF 1,11 (ρ = 0,05), 1,22 (0,1), 1,50 (0,2), 1,86 (0,3).
- **Empates:** n total = n/(1 − p_empate). Con 20 % de empates, 13.242 en lugar de 10.593 (m = 100).
- **Frecuencia** (m = 100, independencia): 1 operación/día → 29 años; 5/día → 5,8 años; 20/día → 1,5 años; 100/día → 106 días.
- **Segmentación:** 2 activos × 3 horizontes × 15 hipótesis = 90 pruebas → 10.436 por segmento (939.240 en total); con 5 activos, 225 pruebas → 11.740 por segmento.

Los retardos no solapados (autocorrelación predictiva) no se estimaron a propósito: se estimarán dentro de los pliegues de entrenamiento de la Fase 4.

---

## E. Conjuntos protegidos (AUD-0001)

| Ventana | Tipo | Rango | Accesos |
|---|---|---|---|
| METHODOLOGY_SANDBOX_2024W01 | Sandbox (examinado) | [2024-01-01, 2024-01-08) | Solo metodología |
| HISTORICAL_BLIND_HOLDOUT | Histórico ciego | [2026-01-01, 2026-12-01) | 0 |
| EXCLUSION_2026_12_01_TO_06 | Cuarentena | [2026-12-01, 2026-12-06) | 0 |
| PROSPECTIVE_TEST | Prospectiva | [2026-12-06, abierta) | 0 |

**Limitación:** el conocimiento general del investigador (modelo con datos de entrenamiento hasta ~junio de 2026) impide considerar el tramo enero–junio de 2026 ciego en sentido estricto. Se informará por separado del tramo julio–noviembre.

## F. Riesgos

| Riesgo | Severidad | Estado |
|---|---|---|
| No existe ventaja tras el pago | Alta | Hipótesis nula |
| Sensibilidad de etiquetas a latencia y referencia | **Alta** | Nueva puerta de validación (DEC-024) |
| Potencia insuficiente por solapamiento y pruebas múltiples | Alta | Cuantificada (EXP-0002) |
| OTC no auditable | Alta | Bloqueado |
| Regulatorio (Chile no verificado) | Alta | Pendiente para el usuario |
| Licencia de datos | Media | Puerta de usos en el código |
| Marcas de calidad usadas para excluir datos legítimos | Media | Prohibido (DEC-022) |
| Inconsistencias entre resoluciones del proveedor | Media | DEC-023; arbitraje pendiente |
| Pérdida del trabajo (sin remoto git) | Alta | Pendiente de decisión del usuario |

## G. Entregables autorizados para la siguiente fase
Ver la matriz de autorización en `PROJECT_STATUS.md`.

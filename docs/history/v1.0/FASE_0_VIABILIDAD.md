# FASE 0 — Informe de viabilidad

**Fecha:** 2026-12-05 · **Estado:** completada con bloqueos documentados · **Autor:** ORACLE (sesión de investigación)

Este informe distingue en todo momento entre lo **verificado en fuente primaria**, lo **reportado por fuentes secundarias (no verificado)** y lo **pendiente**. No constituye asesoramiento legal.

---

## Resumen ejecutivo

| Área | Veredicto | Motivo principal |
|---|---|---|
| Dominio REAL — criptomonedas (BTC/USDT, ETH/USDT) | **Viable para investigación histórica** | Archivo público de Binance verificado, con SHA-256 publicado y resolución de operación individual. Licencia no comercial; prohíbe uso en ejecución en vivo. |
| Dominio REAL — Forex (EUR/USD, GBP/USD, USD/JPY) | **Pendiente** | Ninguna fuente de bid/ask tick a tick verificada desde este entorno. |
| Dominio OTC — Quotex | **No viable hoy por vías legítimas** | Sin API pública documentada; términos inaccesibles (HTTP 403); precio de liquidación y reglas de empate no verificables; advertencia regulatoria verificada (CNMV, 2021). |
| Reconstrucción de vencimientos | **Viable en cripto con operaciones; no con velas a 60 s** | EXP-0001: las etiquetas con velas discrepan un 2,78 % a 60 s. |
| Aritmética del producto | **Exigente** | Con pago neto de 80 % el acierto de equilibrio es 55,56 %; detectar +2 puntos exige ~3.800 operaciones independientes (~10.500 si se prueban 100 hipótesis). |

Conclusión operativa: la Fase 1 continúa **solo** en el dominio REAL de criptomonedas. Forex queda a la espera de una fuente. OTC queda bloqueado hasta que exista una vía legítima de obtener precios de liquidación acreditados.

---

## A. Plataforma Quotex

### A.1 Verificado en fuente primaria
- **CNMV (España), 28 de junio de 2021.** Advertencia pública sobre `https://quotex.io/es/`, **QUOTEX LTD** y **AWESOMO LTD**: "is not authorised to provide the investment services detailed in Article 140 of the Spanish Securities Markets Act". El buscador de entidades advertidas de la CNMV devuelve esa única entrada para "quotex". Documento PDF leído íntegramente.
- **Acceso técnico desde este entorno:** `qxbroker.com`, `quotex.io` y `market-qx.pro` devuelven un desafío de Cloudflare (HTTP 403); las páginas de términos candidatas (`/en/terms`, `/en/policy`, `/en/regulations`) también devuelven 403. **No se intentó eludir** el bloqueo.

### A.2 Reportado por fuentes secundarias (NO verificado)
- Entidades operadoras citadas de forma inconsistente entre sitios de reseñas: Awesomo Ltd, Maxbit LLC, ON SPOT GROUP LLC.
- Advertencias de otros reguladores: CMVM (Portugal, 2023), CONSOB (Italia), CVM (Brasil, 2025), FCA (Reino Unido). El listado de la CNMV de alertas de reguladores extranjeros parece incluir la de la CMVM de 11/01/2023; **no se ha leído en fuente primaria**.
- Según reseñas de terceros, las reglas de Quotex usarían cotizaciones del servidor de la compañía, tratarían el gráfico como orientativo y se reservarían cancelar operaciones por "cotizaciones no de mercado". También se afirma que los activos OTC usan precios generados por la propia plataforma. **Nada de esto ha podido contrastarse con el contrato.**
- No se encontró API pública oficial. Existen librerías no oficiales (p. ej. `pyquotex`) que, según su propia documentación, reproducen comunicaciones websocket y HTTP no documentadas. **Su uso queda descartado** (DEC-010).

### A.3 Chile (CMF)
- Se leyeron la página "Alertas ciudadanas" de la CMF (parcialmente de forma literal) y el comunicado "CMF informa sobre plataformas de inversión no reguladas" (05/08/2025, que nombra 12 entidades distintas). **Ninguna menciona Quotex.** Esto **no** demuestra la ausencia de alertas en otros listados de la CMF.
- La CMF indica que puede verificarse si una entidad está registrada o fiscalizada mediante su "Buscador de entidades supervisadas". **Acción pendiente para el usuario:** consultar ese buscador por "Quotex" y por la razón social que figure en su contrato.
- Las fuentes secundarias coinciden en que Quotex no está autorizada ni fiscalizada por la CMF. No se ha encontrado una norma chilena que lo confirme o lo desmienta: **no se emite conclusión jurídica**.

### A.4 Contexto regulatorio (verificado)
- **ESMA (UE):** su prohibición temporal de comercializar opciones binarias a clientes minoristas (Decisiones (UE) 2018/795, 2018/1466, 2018/2064 y 2019/509) expiró el 1 de julio de 2019 porque "most national competent authorities (NCAs) have taken permanent national product intervention measures relating to binary options that are at least as stringent as ESMA's measure".
- **ASIC (Australia), REP 626, agosto de 2019:** "80% of clients who trade binary options lose money" (revisión de 2017); identifica "negative expected returns" y propone prohibir las opciones binarias OTC para minoristas. Su ejemplo 1 (150 apuestas, pago de 180 USD, probabilidad 0,5 ⇒ 92 % de probabilidad de perder y pérdida más probable de 1.500 USD) **se reproduce exactamente** con el motor de expectativa de ORACLE (`tests/test_expected_value.py::test_asic_rep626_example_is_reproduced`: 0,9175 y −1.500).

### A.5 Capacidades necesarias para OTC frente a lo comprobado

| Capacidad requerida | Estado |
|---|---|
| Historial de cotizaciones OTC | **No disponible** por vía legítima conocida |
| Precio de apertura contractual | **No verificable** |
| Precio de liquidación contractual | **No verificable** |
| Pago ofrecido en cada momento | **No verificable** |
| Regla de empate | **No verificable** → `TieRule.UNVERIFIED` bloquea el cálculo de expectativa |
| Diferencia entre gráfico y precio contractual | **No verificable** |
| API / exportación | **No encontrada** |

### A.6 Riesgo estructural del dominio OTC
Si, como sostienen fuentes secundarias, la serie OTC la genera la propia plataforma que actúa como contraparte, cualquier regularidad que se encontrara sería una propiedad de un generador que la contraparte controla y puede cambiar sin aviso, y la liquidación no podría verificarse frente a un precio independiente. Esto debe confirmarse o refutarse con documentación contractual antes de dedicar recursos a H-015.

---

## B. Fuentes de mercado real

### B.1 Verificadas

| Fuente | Datos | Resolución | Integridad | Licencia / términos | Observaciones |
|---|---|---|---|---|---|
| **Binance Public Data** (`data.binance.vision`) | Spot: `klines`, `aggTrades`, `trades`. Futuros USD-M: además `bookTicker`, `bookDepth`, `markPriceKlines`... | Operación individual; timestamps en ms hasta 2024 y en µs desde 2025-01-01 | ZIP + `.CHECKSUM` SHA-256 por archivo (verificado en cada descarga) | CC BY-NC-SA 4.0; §4.1 permite backtesting personal no productivo; §4.2 prohíbe "live proprietary trading execution"; §7.2 prohíbe eludir límites de tasa | Spot **sin bid/ask**. El `bookTicker` existe solo para perpetuos USD-M, que son otro instrumento. Volumen = volumen de Binance, no global. |

Datos realmente descargados e integrados (todos de enero de 2024, fuera del holdout):

| Dataset | Filas | Calidad | Observaciones |
|---|---|---|---|
| `real_bars.BTCUSDT.a8b84e2188a27755` | 10.080 (7 días × 1.440) | WARN | 0 huecos; 13 movimientos extremos, todos genuinos (desplome del 3-ene-2024 ~12:00 UTC) |
| `real_bars.ETHUSDT.68b1e788548817c8` | 10.080 | WARN | 0 huecos; 11 movimientos extremos |
| `real_trades.BTCUSDT.a3c8b28bad6f70d9` | 1.735.137 | WARN | 0 duplicados, ids consecutivos; 47 impresiones atípicas legítimas (tras corregir DEF-001) |

### B.2 No verificadas / bloqueadas desde este entorno
- **API REST de Binance:** HTTP 451, restricción geográfica ("restricted location"). Necesaria para cualquier flujo en tiempo real; además los términos del archivo prohíben su uso en ejecución.
- **Dukascopy** (tick bid/ask Forex): HTTP 429 a una petición automatizada. Un reintento con identificación de navegador fue rechazado por la política del entorno y no se insistió. Términos de uso **pendientes**.
- **TrueFX, HistData:** sitios accesibles (HTTP 200); formato, cobertura y términos de descarga **no verificados**.
- **OANDA:** requiere cuenta; no evaluado.
- **Proveedores comerciales** (p. ej. Tick Data LLC): de pago; no evaluados.
- **Kraken, Coinbase, Bitstamp:** API pública accesible (HTTP 200); historial, límites y términos **no evaluados**.

---

## C. Viabilidad de los vencimientos

1. **Criptomonedas con operaciones individuales:** es posible reconstruir el **último precio negociado** en cualquier instante con precisión de milisegundo (2024) o microsegundo (2025+). Implementado en `oracle.labels.contract` con reglas explícitas de selección, redondeo y antigüedad máxima; sin dato válido, la etiqueta es `NOT_EVALUABLE`.
2. **Velas de 1 minuto:** solo aproximación. **EXP-0001** (BTCUSDT, 2024-01-02) mide discrepancias frente a las etiquetas exactas de **2,78 % (60 s)**, 1,46 % (300 s) y 0,98 % (900 s).
3. **Último precio negociado como referencia:** puede fijarlo una operación de tamaño mínimo. En el día analizado hubo 47 impresiones legítimas a ~7 pb de la mediana local, algunas de ~8 USD. Debe decidirse en la Fase 2 una referencia más robusta (DEC-007).
4. **Forex:** requiere ticks bid/ask; sin fuente verificada no puede evaluarse.
5. **OTC:** imposible sin el precio de liquidación acreditado por la plataforma.
6. **Sincronización de relojes:** las marcas de tiempo de Binance son del exchange; la latencia del sistema (1 s) es un supuesto no medido.

---

## D. Aritmética del producto y tamaño muestral

Con importe 1 y pago neto `r`: `EV = p_win·r + p_tie·t − p_loss − c`. Acierto de equilibrio sin empates: `1/(1+r)`.

| Pago neto | Acierto de equilibrio |
|---|---|
| 0,70 | 58,82 % |
| 0,80 | 55,56 % |
| 0,90 | 52,63 % |

Operaciones **independientes** necesarias para detectar `p = equilibrio + ventaja` con pago 0,80 (prueba binomial unilateral, α = 0,05 con corrección de Bonferroni, potencia 80 %). Calculado con `oracle sample-size` y verificado con la potencia de la prueba binomial **exacta** (0,78–0,80):

| Hipótesis evaluadas | Ventaja +1 pt | Ventaja +2 pt | Ventaja +5 pt |
|---|---|---|---|
| 1 | 15.241 | 3.803 | 604 |
| 10 | 28.803 | 7.191 | 1.145 |
| 100 | 42.118 | 10.518 | 1.676 |
| 1.000 | 55.246 | 13.798 | 2.199 |

Implicaciones:
- Son **mínimos optimistas**: las operaciones solapadas y las señales agrupadas reducen el tamaño muestral efectivo.
- Una estrategia selectiva de 5 señales al día necesitaría ~5,8 años de paper trading para acumular 10.518 operaciones. La validación prospectiva de estrategias que se abstienen mucho será **lenta** y debe planificarse con ese horizonte.
- Cada configuración explorada consume potencia estadística: el motor de descubrimiento (§12) debe registrar el número total de pruebas.

---

## E. Capacidades disponibles hoy (implementadas y probadas)

- Configuración validada (activos por dominio, horizontes, riesgo sin ejecución real, holdout).
- Capa RAW inmutable con SHA-256 y verificación contra la suma publicada.
- Datasets Parquet versionados por contenido, con manifiesto, procedencia e historial de calidad.
- Separación REAL/OTC en configuración, esquema, almacenamiento, manifiestos y consultas.
- Guarda del holdout con registro de accesos.
- Validadores de integridad (orden, duplicados, huecos, OHLC, alineación, saltos, impresiones atípicas, cruces bid/ask, obsolescencia, procedencia única, coherencia de contratos OTC).
- Etiquetado contractual con empates, redondeo, antigüedad, resolución declarada e intervalos `label_start`/`label_end` para la purga.
- Motor de expectativa (empates, reembolso, costes, pago variable, intervalos, tamaño muestral, probabilidad de pérdida).
- Registro de hipótesis con prerregistro y cadena de hashes (15 hipótesis en PROPUESTA).
- Importador Binance Public Data y CLI.
- 93 pruebas automatizadas sin red + 1 con red; ruff y mypy estricto sin errores.

---

## F. Riesgos

| Riesgo | Severidad | Mitigación |
|---|---|---|
| No existe ventaja explotable después del pago | Alta (es la hipótesis nula) | Protocolo de validación; aceptar conclusiones negativas |
| Dominio OTC no auditable (contraparte = fuente de precios) | Alta | Bloqueado hasta disponer de datos contractuales verificables |
| Regulatorio / contractual (Quotex sin autorización en la UE según CNMV; estado en Chile sin confirmar) | Alta | Sin ejecución real; el usuario debe verificar en la CMF; no es asesoramiento legal |
| Licencia de datos (Binance: no comercial y sin ejecución en vivo) | Media | Uso solo histórico; buscar fuente con licencia para la Fase 6 |
| Sobreajuste / pruebas múltiples | Alta | Holdout fijado; prerregistro; contar todas las pruebas; Fase 4 |
| Etiquetas aproximadas tomadas como exactas | Media | `LabelResolution` obligatorio; DEC-008 |
| Pérdida del trabajo (contenedor efímero, sin remoto git) | **Alta e inmediata** | Publicar el repositorio en un remoto (ver pregunta al usuario) |
| Entorno Linux frente a Windows | Baja | Código portable; probar en Windows |

---

## G. Decisiones técnicas
Ver `DECISIONS.md` (DEC-001 a DEC-013).

## H. Alternativas

- **OTC:** (1) que el usuario registre o exporte **su propio** historial de contratos (apertura, liquidación, pago y resultado acreditados), si los términos lo permiten; el esquema `otc_contracts` y su validador de coherencia ya existen; (2) solicitar por escrito a la plataforma documentación de liquidación y de acceso a datos; (3) abandonar el dominio OTC si nada de lo anterior es posible.
- **Forex:** evaluar los términos de Dukascopy, TrueFX y HistData; alternativa de pago si ninguna lo permite.
- **Tiempo real (Fase 6):** fuente con licencia que permita uso prospectivo; WebSocket público de un exchange accesible desde la ubicación del usuario (pendiente de verificar términos).

## I. Entregables autorizados para la siguiente fase

1. **Fase 1 (continuación), dominio REAL cripto:** ingesta del periodo de desarrollo (2022-01-01 → 2025-12-31) de `aggTrades` y `klines` de 1 minuto para BTCUSDT y ETHUSDT, con informes de calidad.
2. **Fase 2:** decidir la referencia de precio robusta (DEC-007), definir matemáticamente H-001…H-014 y **registrarlas antes** de evaluar datos; fichas de la biblioteca de conocimiento.
3. **No autorizados:** cualquier trabajo con datos OTC; cualquier uso del holdout REAL; cualquier componente de ejecución real.

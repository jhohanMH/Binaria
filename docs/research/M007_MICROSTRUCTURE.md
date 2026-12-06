# M007 — Microestructura: ¿predice el flujo de órdenes más que el coste? (agente 2)

**Fecha:** 2026-12-06 · **Estado:** cerrado (exploración en DEV) · **Veredicto:** **NO**. Hay
señal estadística real a muy corto plazo, pero ningún horizonte ofrece un movimiento condicionado
que supere el coste de ida y vuelta, ni con ejecución tomadora (taker) ni con ejecución pasiva
(maker). **Recomendación:** no añadir una familia de flujo de alta frecuencia al cribado M007.

Código: `research/m007_microstructure/`. Cifras: `experiments/results/M007_microstructure.json`.
Datos brutos sin modificar, con SHA-256: `data/raw/m007_microstructure/manifest.json`.

## 1. Resumen
- **Datos reales, nunca velas OHLC:**
  - libro L1 (bookTicker: cada cambio del mejor bid/ask);
  - operaciones agregadas (aggTrades, con el lado agresor);
  - profundidad a ±1–5 % (bookDepth);
  - volumen comprador tomador publicado en las velas de 1 min.
- **Señal real a 10 s:** el desequilibrio de la cola L1 (QI) y el microprecio tienen un IC de
  Spearman fuera de muestra de **0,22 en ETH** y 0,07 en SOL. El OFI de Cont-Kukanov-Stoikov explica
  el **45 %** de la varianza del movimiento simultáneo de 10 s en ETH (validación de la
  implementación).
- **Pero vale muy poco:** el decil extremo de la mejor combinación (MCO o LightGBM) anticipa
  0,6 pb a 10 s y a 1 min, y ≤ 2,5 pb a 1 h. El umbral taker es de **10,1–12,4 pb**.
  - Para cubrirlo con un decil haría falta un IC de 2,3 a 10 s (imposible), de 0,44 a 5 min y de
    0,14 a 1 h. Los IC observados son 0,21, 0,045 y 0,04.
- **Colas extremas (0,1–1 %):** 9 de 60 celdas superan 5 pb, sobre todo SOL a 1 h durante un
  rally del +37 %. Son frágiles: dependen de un día, el signo es incoherente entre modelos y
  activos, y no hay corrección por multiplicidad (§4.4).
- **Maker:** la selección adversa domina.
  - Tras una ejecución pasiva, el bruto desde el precio límite es ≈ −1 pb.
  - Con señal, las órdenes que se ejecutan pierden (−0,6 a −1,3 pb). Las que no se ejecutan habrían
    ganado de +5,5 a +23 pb.
  - Neto maker+taker ≈ −8 pb. Neto maker+maker, en el caso optimista, de −1,4 a −5 pb.
- **Flujo tomador de velas de 1 min, 1–24 h (2022 → 2023):**
  - ETH: nada (decil ≤ 1,1 pb a 1 h; negativo a 24 h).
  - SOL a 24 h: brutos grandes (+77 a +137 pb equilibrados), pero el signo se invierte a 4 h y en
    ETH.
- **bookDepth (2023):** IC estable de 0,04–0,07, pero el decil vale ≤ 1 pb en ETH y ≤ 5,3 pb en
  SOL a 15 min–4 h.
- **Cobertura posterior:**
  - **bookTicker termina el 2024-03-30.** Sin datos L1 no se puede seleccionar ni confirmar una
    familia de OFI en 2024-2026.
  - aggTrades, trades, velas de 1 min y bookDepth sí cubren hasta el 2026-11-30.

## 2. Datos

### 2.1 Inventario en Binance Vision (USDⓈ-M)
**Método:**
- **Listados S3** de `data/futures/um/{daily,monthly}/…` para ETHUSDT, SOLUSDT y BTCUSDT
  (`s1_inventory.py`).
- **Hallazgo:** el listado S3 (`s3-ap-northeast-1…/data.binance.vision`) está **truncado hacia el
  2025-02-18**. Data.binance.vision sí sirve archivos posteriores.
  - Por eso la cobertura de 2025-2026 se comprobó con peticiones HEAD a fechas de muestra
    (`s1b_coverage_probe.py`).
  - Solo se registró el código HTTP: ni tamaños ni contenido de ventanas reservadas.

| Dataset | Primer día | Último día (listado) | DEV 2022-2023 | 2024 | 2025-2026 (HEAD) | Tamaño DEV (ETH) |
|---|---|---|---|---|---|---|
| bookTicker diario (L1) | 2023-05-16 | 2024-03-30 | 2023-05-16 … 12-31, sin huecos | hasta 03-30 | **0/13 fechas** (2024-03-31 … 2026-11-15) | 93 MB/día (BTC 131, SOL 42) |
| bookTicker mensual | 2023-05 | 2024-04 | 8 meses | 4 meses | **0/6** | 2,9 GB/mes |
| bookDepth (±1–5 %, ~30 s) | 2023-01-01 | 2025-02-18 (listado truncado) | 2023 completo salvo 02-08/09 (y 11-13 en SOL) | sí (faltan 04-18 y 06-12) | **22/22** hasta 2026-11-30 | 0,5 MB/día |
| aggTrades diario | 2019-12-31 (SOL 2020-09-14) | 2025-02-18 (truncado) | faltan 2022-09-13 y **2023-05-01 … 06-19** (49 días; SOL 52) | completo | **9/9** hasta 2026-11-30 | 12,7 MB/día |
| trades diario | 2019-11-27 | 2025-02-18 (truncado) | completo | completo | **4/4** | 24,6 MB/día |
| velas 1m (volumen tomador) | 2019-12-31 | 2025-02 (truncado) | completo; en los mensuales de SOL faltan 2022-02-26…28 y 04-01…02 | completo | **10/10** hasta 2026-11 | 1,9 MB/mes |

- **Símbolos con datos diarios:** 315 con bookTicker diario y 1.035 con bookDepth.
- **Nota para el proyecto:** las velas spot de 1 s también existen después del 2025-02-18 (HEAD 200
  el 2025-06-15 y el 2026-11-15). Esto contradice `docs/DEV_DATA_PLAN.md` §3, que probablemente se
  basó en el listado truncado.

### 2.2 Descargas (solo DEV)
**Selección fijada con el inventario, antes de ver datos (`s2_download.py`):**
- bookTicker y aggTrades de ETHUSDT y SOLUSDT, 4 semanas completas: **2023-10-02 … 2023-10-29**;
- velas 1m mensuales de 2022-2023;
- bookDepth de 2023.

**Control:**
- **Volumen:** 965 archivos, **4,80 GB** (tope de 6 GB), incluidas 80 páginas de listado.
- **Integridad:** los 885 archivos de datos verifican su SHA-256 contra el `.CHECKSUM` de Binance.
- **Guarda DEV en el código:** rechaza cualquier archivo fuera de 2022-01-01 … 2023-12-31.
- **Cortesía:** ≥ 1 s entre peticiones y User-Agent `ORACLE-research/0.1`.

**Calidad (s3):**

| | ETH | SOL |
|---|---|---|
| Actualizaciones L1 | 197,8 M | 115,5 M |
| aggTrades | 19,5 M | 12,9 M |
| Mayor hueco L1 | 4,8 s | 8,1 s |
| Segundos inválidos (hueco > 30 s o libro cruzado) | 0 | 0 |

- Sin filas desordenadas ni duplicadas: el orden por `update_id` deja el tiempo no decreciente
  (DEC-020).
- Sin saltos de `agg_trade_id`.
- Latencia `event_time − transaction_time`: mediana 5 ms, p99 10 ms.
- **Diferencial medio:**
  - ETH 0,062 pb (tick de 0,01; un solo tick el 99,7 % de los segundos);
  - SOL 0,41 pb (tick de 0,001; un tick el 98,5 %).
- **Periodo:** ETH pasó de 1.733 a 1.795; SOL de 23,9 a 32,8 (+37 %, casi todo en la mitad de
  evaluación).

## 3. Método

### 3.1 Libro L1 y operaciones (`s3_hf_build.py`, `s4_hf_eval.py`)
**Rejilla de 1 s.** La variable del segundo s solo usa eventos con t < s+1 (causal).

**Variables:**
- **OFI_w** (w = 1, 10, 60, 300 s): OFI L1 de CKS-2014 evento a evento, dividido entre la
  profundidad L1 media de los 30 min previos.
- **QI** = (qb − qa)/(qb + qa).
- **MPD:** microprecio − mid, en pb.
- **TI_w:** desequilibrio del volumen agresor (w = 10, 60, 300, 900 s).
- **SVN_w:** volumen firmado / volumen medio de 1 h.
- **Persistencia** PERS_OFI y PERS_TI: media del signo de los últimos 10 minutos.
- **Control:** rendimiento pasado RET_w.

**Objetivo:** R_h = 1e4·ln(mid_{s+h}/mid_s), con h = 10 s, 1, 5 y 15 min y 1 h.
- Latencia 0: es la cota superior de lo explotable.
- Variante con 1 s de latencia a 10 s.

**División cronológica:**
- AJUSTE: 10-02 … 10-15;
- EVALUACIÓN: 10-16 … 10-29;
- se purgan del ajuste las filas cuyo objetivo entra en la evaluación.

**Métricas en EVALUACIÓN, con coeficientes y umbrales del AJUSTE:**
- R² fuera de muestra (referencia 0);
- IC de Spearman;
- **movimiento bruto medio por operación** en el decil superior (compra) e inferior (venta), y
  en las colas del 1 % y del 0,1 %;
- IC 95 % por bootstrap de días.

**Combinaciones:** MCO con las 22 variables y LightGBM (parada temprana con los 3 últimos días del
ajuste).

### 3.2 Maker (`s5_maker.py`)
- Cada 10 s de la evaluación se coloca una orden pasiva de tamaño despreciable: al mejor bid (compra)
  o al mejor ask (venta).
- **Ejecución en ≤ 10 o ≤ 60 s**, con operaciones reales y tres modelos:
  - **touch** (optimista): primera operación agresora contraria a nuestro precio;
  - **queue** (central): el volumen agresor contrario a nuestro precio o mejor agota la cola que
    había delante. Ignora las cancelaciones delante, que solo adelantarían la ejecución;
  - **through** (conservador): una operación atraviesa nuestro precio.
- **Medidas:** deriva del mid tras la ejecución y bruto desde el precio límite a 10 s, 1 min y
  5 min.
- **Netos:**
  - maker+taker = bruto − 2 − 5 − medio diferencial;
  - maker+maker optimista = bruto + medio diferencial − 4.
- **Escenarios:**
  - sin señal, en ambos lados;
  - con la predicción MCO de 1 y 5 min, en el decil y en el 1 % extremos.

### 3.3 Flujo tomador de velas de 1 min (`s6_klines_taker.py`)
- **Decisión:** cada hora, en 2022-2023.
- **Variables (ventanas de 1, 4 y 24 h):**
  - TI_L = (2·Σtaker_buy − Σvol)/Σvol;
  - TIz_L: z frente a los 30 días previos;
  - SVN_L;
  - PERS_24;
  - FLOWRES_L: TI sin la parte explicada por el rendimiento simultáneo;
  - RET_L, como referencia de precio.
- **Objetivo:** a 1, 4 y 24 h.
- **División:** AJUSTE 2022 / EVALUACIÓN 2023.
- **Bootstrap:** por semanas.
- **Coste:** 12 pb, el estándar ORACLE (5 + 1 pb por lado).
- **Bruto «equilibrado»:** (media de compras − media de ventas)/2, neutral a la tendencia del año.

### 3.4 Profundidad (`s4b_depth.py`)
- **Variables:** DI_k = (bid − ask)/(bid + ask) del nocional acumulado a ±k %, con k = 1, 2, 5, y
  su cambio en 1 h.
- **Decisión:** cada 15 min, con la última instantánea anterior (≤ 120 s).
- **Objetivo:** a 15 min, 1 h y 4 h.
- **División:** AJUSTE 2023-S1 / EVALUACIÓN 2023-S2.

## 4. Resultados

### 4.1 Dispersión y umbral
IC necesario para que el decil extremo cubra el coste: umbral / (1,755·σ_h), en aproximación
normal.

| Horizonte | ETH σ (pb) | ETH IC necesario taker | ETH IC necesario maker (solo comisión 4 pb) | SOL σ (pb) | SOL IC taker | SOL IC maker |
|---|---|---|---|---|---|---|
| 10 s | 2,5 | 2,31 | 0,92 | 5,1 | 1,16 | 0,45 |
| 1 min | 5,9 | 0,97 | 0,39 | 12,5 | 0,48 | 0,18 |
| 5 min | 13,0 | 0,44 | 0,18 | 27,2 | 0,22 | 0,08 |
| 15 min | 21,9 | 0,26 | 0,10 | 45,4 | 0,13 | 0,05 |
| 1 h | 41,8 | 0,14 | 0,055 | 86,8 | 0,068 | 0,026 |

**Umbral taker:**
- **Mínimo:** comisión 2 × 5 pb + diferencial medio = 10,06 pb (ETH) y 10,41 pb (SOL).
- **Estándar ORACLE:** con 1 pb de deslizamiento por lado, 12,06 y 12,41 pb.

### 4.2 Poder predictivo fuera de muestra (modelos combinados)
Bruto medio por operación en pb. Entre corchetes, el IC 95 % por días.

| Activo · h | IC MCO | IC LGBM | R² oos MCO | Decil MCO | 1 % MCO | 0,1 % MCO | Decil LGBM | 0,1 % LGBM |
|---|---|---|---|---|---|---|---|---|
| ETH · 10 s | **0,212** | 0,215 | +0,020 | 0,58 [0,53; 0,64] | 0,63 | 0,74 | 0,61 | 0,92 |
| ETH · 1 min | 0,100 | 0,091 | +0,004 | 0,62 [0,46; 0,81] | 0,72 | 0,83 | 0,52 | 1,81 |
| ETH · 5 min | 0,045 | 0,008 | −0,003 | 0,54 [−0,19; 1,16] | 0,44 | 1,66 | 0,14 | 0,06 |
| ETH · 15 min | 0,027 | −0,035 | −0,004 | 1,21 [0,19; 2,39] | 0,71 | 0,99 | −1,25 | 10,56 |
| ETH · 1 h | 0,038 | −0,003 | −0,015 | 2,02 [−2,74; 6,84] | 1,14 | 7,35 | −0,17 | 9,15 |
| SOL · 10 s | 0,067 | 0,073 | −0,001 | 0,39 [0,31; 0,49] | 0,32 | 0,12 | 0,55 | 0,89 |
| SOL · 1 min | 0,028 | 0,028 | −0,005 | 0,30 [0,04; 0,58] | 0,18 | −0,27 | 0,26 | 1,63 |
| SOL · 5 min | 0,017 | 0,016 | −0,002 | 0,46 [−0,78; 1,50] | 3,15 | 10,34 | 1,06 | 3,35 |
| SOL · 15 min | 0,023 | 0,013 | −0,004 | −0,14 [−3,43; 3,30] | 1,42 | 9,31 | 0,38 | −4,34 |
| SOL · 1 h | 0,032 | 0,036 | −0,008 | 2,48 [−6,49; 12,11] | 10,25 | 39,89 | 1,34 | 30,11 |

**Lectura:**
- La predictibilidad decae con rapidez: el IC de ETH pasa de 0,21 a 10 s a 0,04 a 1 h.
- El R² fuera de muestra es negativo desde 5 min.
- Ningún decil se acerca al umbral: el máximo es 2,5 pb.

### 4.3 Variables individuales
- **QI y microprecio, las mejores a 10 s y 1 min:**
  - ETH: IC 0,218 (decil 0,64 pb) a 10 s y 0,097 (0,73 pb) a 1 min;
  - SOL: IC 0,073 (0,58 pb) a 10 s.
  - El microprecio solo puede apartarse del mid medio diferencial, 0,03 pb en ETH: su información
    se refiere a los próximos ticks.
- **Con 1 s de latencia** el valor se desploma a 10 s: QI de ETH 0,135 (0,32 pb); SOL 0,018
  (0,12 pb).
- **OFI_1:** ETH IC 0,125 (0,39 pb) a 10 s.
- **Agresión TI_10:** 0,043 (0,14 pb).
- **Persistencia** (PERS_OFI, PERS_TI): IC ≈ 0 a todos los horizontes.
  - A ≥ 5 min, el flujo y el rendimiento pasados muestran en el ajuste una leve reversión (IC
    −0,04 a −0,08), que en la evaluación queda en ≈ 0.
- **Autocorrelación por minuto:**
  - la agresión es persistente en ETH (TI: 0,107 a 1 min, 0,068 a 2 min, 0,006 a 10 min);
  - el OFI no lo es (≈ 0).

  El signo de la agresión persiste, pero eso no se traduce en precio por encima del coste.
- **Validación CKS (R² simultáneo del OFI):**
  - ETH: 0,45 a 10 s, 0,42 a 1 min y 0,30 a 5 min;
  - SOL: 0,38, 0,27 y 0,11.

  El TI simultáneo explica de 0,17 a 0,29. El flujo explica el precio **simultáneo**, no el
  futuro.

### 4.4 Colas extremas: 9 de 60 celdas con ≥ 5 pb (`s4c_tail_check.py`)

| Celda | Bruto | Equilibrado | Bloques h distintos | Sin el mejor día | Nota |
|---|---|---|---|---|---|
| ETH MCO 1 h, 0,1 % | 7,4 | 8,9 | 71 | **−1,0** | depende de un día |
| ETH LGBM 15 min, 0,1 % | 10,6 | 9,8 | 105 | 8,1 | su decil es −1,25 y el IC −0,035 |
| ETH LGBM 1 h, 0,1 % | 9,2 | 5,4 | 89 | 4,6 | |
| SOL MCO 5 min, 0,1 % | 10,3 | 10,3 | 383 | 9,7 | el 1,5 % de los segundos cae en la cola del 0,1 % |
| SOL MCO 15 min, 0,1 % | 9,3 | 11,8 | 237 | 1,4 | depende de un día |
| SOL MCO 1 h, 1 % | 10,3 | 10,2 | 263 | 2,1 | depende de un día |
| SOL MCO 1 h, 0,1 % | 39,9 | 37,2 | 114 | 27,7 | 7× más señales de lo previsto: el régimen cambió |
| SOL LGBM 1 h, 1 % | 22,1 | 21,9 | 250 | 12,3 | |
| SOL LGBM 1 h, 0,1 % | 30,1 | 29,9 | 68 | 9,0 | |

**No es evidencia de ventaja:**
- **Selección a posteriori:** son 9 de 60 celdas (2 modelos × 5 horizontes × 3 colas × 2
  activos), elegidas por superar 5 pb.
- **Una sola quincena:** SOL hizo un rally del +37 % con volatilidad extrema, y la proporción de
  señales en cola fue de 4 a 15 veces la prevista.
- **Incoherencia entre modelos:** en ETH, LGBM a 15 min tiene IC y decil negativos.
- **Dependencia de pocos días:** varias celdas caen a ≤ 2 pb sin su mejor día.
- **Ni aun así cubre el umbral estándar:** solo 3 celdas superan 12,4 pb, todas de SOL a 1 h.

### 4.5 Maker: probabilidad de ejecución y selección adversa
Medidas a 1 min tras la ejecución.

| | ETH | SOL |
|---|---|---|
| Ejecución en ≤ 60 s, queue / touch / through | 80 % / 96 % / 79 % | 90 % / 96 % / 90 % |
| Deriva del mid tras la ejecución (queue) | −0,36 pb | −0,12 pb |
| Bruto desde el precio límite (queue / touch) | −1,05 / −0,19 pb | −1,08 / −0,43 pb |
| Neto maker+taker (queue) | −8,1 pb | −8,3 pb |
| Neto maker+maker optimista (queue) | −5,0 pb | −4,9 pb |

**Con señal (MCO, 1 min, decil):**
- **ETH:**
  - el movimiento previsto desde t es de +0,67 pb en todas las decisiones;
  - en las órdenes **ejecutadas, −0,79 pb**; en las **no ejecutadas, +5,53 pb**;
  - bruto tras la ejecución −0,74 pb; neto maker+taker −7,8 pb.
- **SOL:** +0,22, −1,25 y +13,97 pb.
- **Mejor celda** (SOL, MCO de 5 min, 1 %): bruto +2,34 pb tras 5 min; neto maker+maker optimista
  −1,4 pb y maker+taker −4,9 pb.

La orden pasiva se ejecuta precisamente cuando la señal falla. Es la misma selección adversa que
EXP-0008 vio a 15 min, ahora medida con el libro y las operaciones reales.

### 4.6 Flujo tomador de velas de 1 min (AJUSTE 2022 → EVALUACIÓN 2023)
σ: ETH 74 / 147 / 365 pb y SOL 122 / 242 / 613 pb a 1, 4 y 24 h. IC necesario para 12 pb: ETH
0,093 / 0,047 / 0,019 y SOL 0,056 / 0,028 / 0,011.

| Variable · h | ETH IC (ajuste → eval.) | ETH decil bruto (equilibrado) [IC 95 %] | SOL IC (ajuste → eval.) | SOL decil bruto (equilibrado) [IC 95 %] |
|---|---|---|---|---|
| TI_60 · 1 h | −0,047 → −0,074 | +1,1 (+0,8) [−0,6; 2,7] | −0,005 → −0,046 | −1,3 (−1,0) [−6,6; 3,6] |
| TI_240 · 4 h | −0,016 → −0,048 | +0,3 (−0,8) [−4,8; 5,2] | −0,020 → −0,018 | −14,8 (−12,2) [−32,0; 0,6] |
| TI_1440 · 24 h | +0,014 → −0,047 | −17,7 (−10,9) [−48; 15] | +0,030 → +0,064 | +128,5 (+77,4) [20; 229] |
| SVN_1440 · 4 h | +0,013 → −0,070 | −3,4 (−0,1) [−11; 5] | −0,005 → −0,011 | −38,8 (−28,7) [−59; −20] |
| SVN_1440 · 24 h | +0,002 → −0,050 | −21,1 (−12,8) [−56; 18] | +0,039 → +0,059 | +184,0 (+136,6) [77; 287] |
| FLOWRES_1440 · 24 h | +0,053 → −0,011 | −12,0 (−7,3) [−38; 15] | +0,047 → +0,092 | +134,1 (+91,9) [1; 276] |
| MCO solo flujo · 1 h / 4 h / 24 h | +0,04/+0,06/+0,09 → −0,02/−0,05/−0,01 | +0,1 / −4,3 / −10,0 | +0,02/+0,02/+0,03 → 0,00/+0,04/+0,05 | −2,8 / +2,6 / +35,8 [−49; 125] |
| Referencia de precio RET_60 · 1 h | −0,043 → −0,084 | +9,7 (+10,0) [3,9; 15,8] | −0,025 → −0,056 | −0,3 (+1,0) [−7,0; 6,5] |

**Lectura:**
- **A 1 h**, el flujo agregado no aporta nada; la leve reversión de 1 h es de precio (RET_60 en
  ETH), y aun así queda por debajo de 12 pb.
- **A 24 h**, el coste deja de ser la restricción (IC necesario ≈ 0,01–0,02) y manda el ruido:
  - en SOL, la compra tomadora sostenida precede a subidas en el rally de 2023;
  - pero en ETH el signo es el contrario, y en SOL la misma variable a 4 h tiene signo opuesto.
  - Es el perfil de una coincidencia de régimen, no de un mecanismo estable.
- Esto coincide con M006: H-022 (flujo tomador a 8/24 h en ETH/BTC) no pasó el cribado DEV
  (p = 0,24 y 0,29).

### 4.7 Profundidad (bookDepth, AJUSTE 2023-S1 → EVALUACIÓN 2023-S2)
- **IC estable y positivo:** más profundidad de compra que de venta precede a subidas.
  - ETH: DI_2 0,074 → 0,066 a 15 min y 0,074 → 0,058 a 1 h;
  - SOL: DI_5 0,056 → 0,042 a 15 min y 0,058 → 0,043 a 1 h.
- **Movimientos pequeños:** el decil vale como mucho 1,0 pb (ETH, 15 min) y 1,25 pb (ETH dDI,
  1 h).
  - SOL DI_5: 2,0 pb a 15 min, **5,3 pb [0,3; 10,6]** a 1 h y 7,4 pb [−8,8; 26,3] a 4 h.
  - Todo por debajo de 12 pb.

## 5. Tamaño del tick y umbral de coste
- **Taker:** quien cruza el libro paga el diferencial completo en ida y vuelta, además de 2 × 5 pb
  de comisión.
  - ETH y SOL tienen un diferencial de 1 tick muy fino: 0,06 y 0,41 pb.
  - En el universo M007, el agente de ejecución mide en vivo una mediana de 2,9 pb, y en símbolos
    de **tick grueso** (ALICE, SUSHI, GALA, EGLD, XTZ) de 5 a 12 pb.
  - Ahí el umbral taker sube a **≈ 15–22 pb**, o 17–24 pb con 1 pb de deslizamiento por lado.
  - Las señales L1 de este estudio predicen movimientos de una fracción de pb a un pb: en tick
    grueso, el movimiento previsible de 10 s–1 min es de pocos ticks, menor que el propio
    diferencial.
- **Maker:** en tick grueso, el medio diferencial capturado (2,5–6 pb por lado) supera la comisión
  maker (2 pb). Es la base del creador de mercado.
  - Pero la cola del mejor precio es larga, solo se ejecuta pronto quien está delante, y el
    agotamiento de la cola suele preceder a un movimiento de 1 tick en contra (5–12 pb).
  - En ETH y SOL la selección adversa ya se come más que todo el medio diferencial. Competir por
    prioridad de cola exige latencia de colocación que ORACLE no tiene (API REST/WebSocket de una
    cuenta minorista).
  - Además no hay bookTicker después del 2024-03-30 para validarlo.
- **Consecuencia para el motor M007 (decisión del director):** el deslizamiento fijo de 1 pb por
  lado infravalora el coste en símbolos de tick grueso.
  - Propuesta: deslizamiento por símbolo = max(1 pb, medio diferencial típico).
  - El diferencial típico puede estimarse en DEV con bookTicker 2023-05 … 12 (disponible para 315
    símbolos) o con tick/precio.

## 6. Conclusión y recomendación
1. **Taker:** ningún horizonte entre 10 s y 24 h ofrece, con datos reales de flujo y libro, un
   movimiento condicionado fuera de muestra que cubra 10–12 pb.
   - Por debajo de 15 min, la señal es estadísticamente sólida pero económicamente diminuta
     (≤ 0,7 pb).
   - A 1–4 h, el IC cae a ≤ 0,04 y el decil ≤ 2,5 pb.
   - A 24 h, el resultado depende del activo y del régimen.
2. **Maker:** no rescata ninguna señal.
   - Probabilidad de ejecución del 80–96 % en 60 s.
   - La deriva posterior a la ejecución es negativa, y las órdenes con señal que se ejecutan son
     las equivocadas.
   - Neto maker+maker optimista de −1,4 a −5 pb; maker+taker ≈ −8 pb.
3. **Familia de flujo en el cribado multiactivo:** **NO** se recomienda añadir una familia de
   microestructura de alta frecuencia (OFI, QI, microprecio o agresión a ≤ 1 h). Además de no
   cubrir costes en DEV:
   - L1 (bookTicker) no existe después del 2024-03-30: imposible seleccionar en 2024-01-08 …
     2025-01-31 y confirmar en 2025-02-19 … 2026-12-01;
   - aggTrades cubre todo, pero su descarga para 30 símbolos y 5 años (cientos de GB) no se
     justifica con estos resultados.
4. **Lo que sí queda en el cribado:** la familia ya prerregistrada **M7_XS_TAKER**.
   - Presión tomadora transversal; H ∈ {24, 168} h; dirección ±1; reequilibrio cada 24 o 168 h.
   - Usa el volumen tomador real de las velas (no OHLC), con cobertura 2022-2026.
   - Este estudio respalda su diseño: solo a ≥ 24 h el coste deja de dominar.
   - Advierte, sin embargo, que el signo del flujo tomador no es estable entre activos ni
     horizontes.
   - **Recomendación:** no añadirle variantes, para no inflar la multiplicidad, y esperar un
     resultado débil.
5. **bookDepth** (cobertura 2023-2026): IC estable pero ≤ 5 pb. No justifica una familia nueva.

## 7. Limitaciones
- **Muestra L1 corta:** 4 semanas de octubre de 2023 y 2 activos líquidos de tick fino.
  - La evaluación es una quincena con un rally fuerte de SOL.
  - Los símbolos de tick grueso no se probaron con L1.
- **Latencia 0** en el escenario principal: es optimista. Con 1 s de latencia, la señal de 10 s
  pierde de la mitad a casi toda su capacidad.
- **Modelo de cola maker:**
  - ignora las cancelaciones delante (conservador) y el impacto de una orden propia (optimista con
    tamaños reales pequeños);
  - la salida maker+maker supone una ejecución segura al toque, lo que es optimista.
- **Inferencia:** el bootstrap por días con 14 días da intervalos aproximados.
  - Las 60 celdas de colas por activo no se corrigen por multiplicidad: se informan como
    descriptivas.
- **Precio objetivo:** las velas de 1 min y bookDepth usan el cierre negociado, no el mid. A
  ≥ 15 min, la diferencia es menor que el diferencial (≤ 0,4 pb).
- **Sin funding** en el análisis de 24 h: es pequeño, del orden de 1–3 pb por día.
- **Licencia:** los datos de Binance Vision son solo para investigación (§4.1). Ninguna señal de
  este estudio puede operarse con ellos (§4.2).

## 8. Reproducción

```bash
cd /home/user/ORACLE
uv run --no-sync python research/m007_microstructure/s1_inventory.py        # listados (solo nombres)
uv run --no-sync python research/m007_microstructure/s1b_coverage_probe.py  # HEAD 2024-2026
uv run --no-sync python research/m007_microstructure/s2_download.py         # DEV, 4,8 GB, reanudable
uv run --no-sync python research/m007_microstructure/s3_hf_build.py         # rejilla de 1 s
uv run --no-sync python research/m007_microstructure/s4_hf_eval.py          # IC, R², colas
uv run --no-sync python research/m007_microstructure/s4b_depth.py           # bookDepth
uv run --no-sync python research/m007_microstructure/s4c_tail_check.py      # fragilidad de colas
uv run --no-sync python research/m007_microstructure/s5_maker.py            # maker
uv run --no-sync python research/m007_microstructure/s6_klines_taker.py     # velas 1m, 1-24 h
uv run --no-sync python research/m007_microstructure/s7_report.py           # JSON de resultados
```

Atribución: datos fuente © Binance, distribuidos por Binance Vision. Estadísticos derivados bajo CC
BY-NC-SA 4.0 (`DATA_NOTICE.md`).

# Misión 007 — Investigación multiactivo y capital (informe final)

**Fecha:** 2026-12-07 · **Conclusión (encargo §14): C — SIN VENTAJA DEMOSTRADA.**

- **Estrategias:** ninguna justifica dinero real.
- **Candidata en observación:** la de mayor potencial, **M7_XS_CARRY** (carry de funding
  transversal), sin presentarla como ganadora.
- **Capital:** 50 USDT no bastan ni siquiera para operarla en simulación con la regla de riesgo.

## 1. Qué se ejecutó realmente, qué se simuló y qué queda pendiente

| | Estado |
|---|---|
| Universo, ingesta (DEV, selección y confirmación), cribado DEV, selección, ronda 2, congelamiento y confirmación única | **EJECUTADO** con datos reales de Binance Vision, solo investigación. Cada paso, publicado antes de ejecutar el siguiente |
| PnL de todas las estrategias | **SIMULADO**: backtest con costes y funding reales, sin órdenes |
| Filtros, comisiones, diferenciales y profundidad de producción | **LEÍDOS** en vivo con el conector Binance, solo lectura |
| Operaciones en Demo o en real | **NINGUNA**. No se envió ni una orden |
| Prueba prospectiva de la candidata | **PENDIENTE**: observación simulada desde 2026-12-07 |
| Especialistas de funding/posicionamiento y ML | **INTERRUMPIDOS** por el límite de uso; el director integró la línea ML como familia (M7_ML_RANK) |

## 2. Equipo y flujo
- **Flujo** (`docs/research/M007_WORKFLOW.md`): especialistas en paralelo; la integración, las
  decisiones y los commits son del director.
- **Capacidades verificadas** en `M007_CAPABILITIES.md`:
  - Opus 5.5 con esfuerzo máximo;
  - indicador ultracode activo;
  - conector Binance de solo lectura.
- **Especialistas** (`.claude/agents/`, reutilizables), con sus entregas:
  - **literatura y derechos:** `M007_LITERATURE.md`, `M007_DATA_RIGHTS_UPDATE.md`;
  - **microestructura:** `M007_MICROSTRUCTURE.md`;
  - **ejecución y capital:** `src/oracle/futures/capital.py`, filtros de producción;
  - **auditoría adversarial:** `M007_AUDIT_PRESCREEN.md`. Encontró 8 MAYOR, todos corregidos
    antes del cribado: placebo sesgado, p = 0 tratado como 1, funding ausente como 0, empates,
    huecos, cachés, familias en la confirmación y huellas.
- **Configuración reutilizable:**
  - `CLAUDE.md`, `.claude/rules/governance.md`;
  - skills `oracle-preregister`, `oracle-run-research` y `oracle-update-dashboard`;
  - hook `guard.py`: bloquea órdenes, cuenta, modo real, secretos y la edición de registros
    inmutables.
- **Límite de uso:** se agotó dos veces con 3-4 especialistas en paralelo. Desde entonces, como
  mucho 1-2 a la vez.

## 3. Universo y datos
- **Universo, por regla fijada antes de ver rendimientos:** los 30 perpetuos USDT de mayor volumen
  en 2021-12 en Binance Vision, incluidos los retirados.
  - BTC, ETH, LUNA, SAND, MATIC, SOL, GALA, 1000SHIB, AVAX, MANA, NEAR, XRP, BNB, ADA, DOGE;
  - DOT, FTM, SUSHI, ATOM, LINK, EOS, LTC, CRV, LRC, ALICE, XTZ, DYDX, FIL, AXS, EGLD.
  - Hoy cotizan 25; LUNA, MATIC y EOS ya no existen; FTM y LRC están en liquidación.
- **Datos:** velas de 1 h (con volumen tomador), funding liquidado y prima horaria.
  - 245 conjuntos, todos con SHA-256 y manifiesto.
  - Calidad en DEV: ≥ 98 % de velas (LUNA 17 % por su retirada); funding y prima ≥ 97 %.
- **Derechos de uso:** Binance Vision es solo para investigación; para operar habría que re-derivar
  con la API oficial (DEC-039).
  - Tardis.dev permite operar y entrenar modelos, pero es de pago y no se contrató.
  - La API oficial da historia completa de velas y funding, y solo 30 días de OI.
- **Ventanas:**
  - DEV 2022-2023;
  - SELECCIÓN 2024-01-08 … 2025-01-31;
  - CONFIRMACIÓN 2025-02-19 … 2026-12-01, solo con activos que ORACLE nunca había abierto
    (verificado en el registro de accesos: solo BTC y ETH).

## 4. Motor y costes
- **Motor:** `src/oracle/futures/multi.py`, carteras USDT-M.
  - PnL lineal con cantidades constantes entre reequilibrios.
  - Ejecución a mercado en la apertura siguiente a la decisión.
  - Exposición bruta ≤ 1×; banda de no negociación del 25 %.
  - Retiradas y huecos se cierran al último cierre.
- **Costes:**
  - comisión taker 0,05 % por lado;
  - deslizamiento ≥ max(1 pb, ½ tick/precio), con los ticks de producción;
  - funding real liquidado;
  - una rotación completa en cada cambio de variante entre pliegues.
- **Estadística:**
  - walk-forward por familia con embargo;
  - bootstrap de bloques de 7 días;
  - Holm, PBO (CSCV) y Deflated Sharpe (126 ensayos);
  - placebo con la misma rotación.
- **Pruebas:** 307 en total, entre ellas causalidad de todas las familias, PnL y funding exactos,
  huecos, ticks, empates y equivalencia de rutas.

## 5. Resultados

### 5.1 Cribado DEV 2022-2023 (14 familias, 126 variantes; OOF neto, pb/día)
| Familia | OOF | p | Pliegues + | PBO | ¿Pasa? |
|---|---|---|---|---|---|
| **XS_PREMIUM** (prima frente al índice) | **+6,69** | **0,037** | 5/6 | 0,15 | **Sí** |
| FUND_TS (H-018 generalizada) | +7,20 | 0,33 | 2/5 | 0,43 | No |
| TS_BREAKOUT_ENS | +2,54 | 0,33 | 2/6 | 0,76 | No |
| XS_REV | +1,88 | 0,30 | 3/6 | 0,09 | No |
| XS_CARRY | +1,26 | 0,33 | 4/6 | 0,44 | No |
| XS_VOLSHOCK / XS_RESREV | +1,24 / +0,82 | 0,35 / 0,40 | 2/6 / 4/6 | 0,04 / 0,20 | No |
| XS_MOM / MOM_VOLMAN / MKT_CARRY_GATE / LOWVOL | −0,8 / −1,1 / −2,0 / −1,9 | ≥ 0,57 | — | — | No |
| ML_RANK (logística / LightGBM) | −5,92 | 0,86 | 2/4 | 0,94 | No |
| XS_TAKER / TS_TREND | −7,86 / −13,01 | ≥ 0,97 | — | — | No |

Referencia «mercado largo»: −2,2 pb/día.

### 5.2 Selección 2024-01-08 … 2025-01-31 (solo XS_PREMIUM)
- **Resultado:** −1,81 pb/día, p 0,70, 2/5 pliegues positivos, **PBO 0,60**.
- **Placebo:** percentil 0,66.
- **Mercado largo:** +3,95.
- **Conclusión:** no pasa; por regla no se congeló nada.

### 5.3 Ronda 2: desarrollo completo 2022-07 … 2025-01 (11 pliegues; prerregistro R2)
- **Elegibles:** XS_CARRY (+3,18, p 0,113, 7/11, PBO 0,29), XS_RESREV (+2,03) y XS_REV (+1,85).
  Ninguna con Holm < 0,05.
- **No elegibles:** BREAKOUT_ENS (+7,63, pero PBO 0,65) y PREMIUM (+3,14, PBO 0,60).
- **Mejor candidata por regla:** M7_XS_CARRY [H=72 h, q=1/3, R=72 h].
  - Placebo: percentil 1,0 (mediana −1,9 pb/día).
  - Beta ≈ 0; DSR 0,05.

### 5.4 Confirmación única 2025-02-19 … 2026-12-01 (26 activos sin BTC ni ETH; nunca abiertos)
| Tramo | pb/día | p | Sharpe |
|---|---|---|---|
| **Completo (650 días)** | **+3,45** | **0,162** | 0,79 |
| 2025-02-19 … 2025-12-31 | +11,28 | 0,007 | 2,66 |
| 2026 enero-junio | +1,77 | 0,40 | 0,44 |
| 2026 julio-noviembre (tras el corte de conocimiento) | **−10,72** | 0,94 | −2,21 |
| Referencia «mercado largo» | −10,69 | 0,82 | −0,59 |

- **Veredicto: NO CONFIRMADA** (p 0,162 ≥ 0,05).
- **Componentes:** comisiones −11,3 %, funding cobrado +16,5 %.
- **Lectura honesta** (corregida tras la auditoría final):
  - la media fue parecida en desarrollo (+3,2) y en confirmación (+3,45), pero ninguna es
    significativa (p 0,113 y 0,162);
  - los sub-tramos caen de +11,3 a −10,7 pb/día;
  - con un Sharpe de ≈ 0,8, harían falta ≈ 4 años para p < 0,05.
  - No se puede afirmar que «se replicó».

## 6. La candidata en observación (NO es una recomendación)
- **Instrumento:** perpetuos USDⓈ-M de Binance, contrato lineal USDT. Universo: los 23 que
  cotizan hoy de la lista de §3.
- **Señal:** cada 72 h, a las 00:00 UTC (rejilla de 72 h desde el epoch), se calcula para cada
  activo el funding liquidado acumulado de las últimas 72 h.
  - Si la última liquidación conocida tiene más de 9 h, el dato es ausente y el activo se
    abstiene. Una liquidación aislada ausente dentro de las 72 h da una suma parcial (auditoría
    final, MENOR 2).
  - Hace falta ≥ 30 días cotizando.
- **Cartera:**
  - **LARGO** en el tercio con el funding más bajo (cobran funding o pagan poco);
  - **CORTO** en el tercio con el funding más alto;
  - **ABSTENERSE** en el tercio central y en los activos sin datos.
  - Pesos iguales: 0,5 del capital por lado; los empates comparten cupo.
- **Ejecución:**
  - entrada a mercado en la apertura de la vela siguiente;
  - mantener 72 h;
  - reequilibrar con una banda del 25 %.
- **Salidas:**
  - no hay objetivo de precio;
  - salida por reequilibrio;
  - en la simulación sin stop, la pérdida máxima por posición es su nocional (1×, margen
    aislado);
  - ningún stop de la rejilla {4…15} × ATR24 cumple la regla de ≤ 5 % de stops (k = 15 da
    7,1 %). Con ese stop, el más amplio, el riesgo cabe en el 1-1,5 %, pero la media de
    confirmación cae a +0,35 pb/día.
- **Economía:**
  - coste de ida y vuelta ≈ 12 pb del nocional negociado; rotación ≈ 0,3 del capital al día;
  - funding cobrado neto positivo;
  - expectativa neta histórica: +3,2 pb/día en desarrollo y +3,45 en confirmación, sin
    significación.

## 7. Capital (`experiments/results/M007_capital.json`)
| Capital (USDT) | Posiciones abiertas (de 14) | Cartera completa | Riesgo máximo por posición |
|---|---|---|---|
| 50 | 0 | 0 % | — |
| 100 | 11,7 | 5 % | 1,48 % |
| 150 | 12,9 | 10 % | 1,40 % |
| 200 / 250 | 13,2 | 25 % | 1,26 % / 1,01 % |
| **300** | 13,9 | 85 % | 1,37 % |
| **500 o más** | 14 | 100 % | 1,01 % |

- **Mínimo técnico:** ≈ 281 USDT (LINK exige 20 USDT con un peso de 1/14).
- **Mínimo por riesgo:** 283 USDT con el 1 % (p90 475); 189 con el 1,5 % (p90 317).
- **Capital recomendado SI algún día se validara:** ≈ 500 USDT (cartera completa siempre y riesgo
  ≈ 1 %).
- **Hoy:** **no depositar**. Sin ventaja demostrada no hay capital «correcto»; el apalancamiento no
  reduce el riesgo y no se usa.

## 8. Por qué no hay estrategia validada (resumen)
1. **Ninguna familia superó el protocolo completo.** Las que brillaron en DEV (PREMIUM) no se
   sostuvieron en 2024.
2. **El carry replicó el signo,** pero no alcanzó significación, y empeoró en 2026-H2.
3. **Costes:** comisiones y deslizamiento consumen una parte grande del bruto (rotación alta). La
   alta frecuencia no cubre costes (microestructura: ≤ 2,5 pb frente a 10-12 pb).
4. **Riesgo:** con el stop más amplio probado (15 × ATR, que no cumple la regla de ≤ 5 % de
   stops), la media del carry en confirmación cae de +3,45 a +0,35 pb/día.
5. **Aprendizaje automático:** no aportó valor fuera de muestra (M7_ML_RANK negativo; PBO 0,94 en
   DEV).

## 9. Limitaciones
- **Datos:** solo velas, funding y prima. No hay OI multiactivo histórico ni libro posterior a
  2024-03.
- **Especialistas interrumpidos:** funding/posicionamiento y ML no terminaron por el límite de uso.
- **Modelos secuenciales:** LSTM, GRU, TCN y Transformer no se probaron, porque los modelos simples
  no mostraron valor (decisión de coste/beneficio).
- **Conocimiento del investigador:** conoce el régimen de 2025-2026 hasta mediados de 2026; el
  tramo 2026-H2 es el más limpio.
- **Ventanas usadas:** la confirmación 2025-2026 de los activos distintos de BTC y ETH queda usada
  por esta prueba. Lo que queda limpio es la prueba prospectiva.
- **Auditoría final** (`M007_AUDIT_FINAL.md`): ningún hallazgo crítico ni mayor. Menores
  documentados:
  - el backtest desempata el funding exacto por redondeo de coma flotante y la cartera simulada
    suma de forma exacta;
  - la cartera simulada no aplica el filtro de antigüedad ni la banda (la banda la aplica quien
    ejecuta, según la guía);
  - pequeñas erratas en el prerregistro de la ronda 2, que no se reescribe.

## 10. Siguiente paso
- **Observación prospectiva simulada del carry** (prerregistro R2 §4), en el panel móvil, sin
  dinero.
- **Re-evaluación** con datos posteriores a 2026-12-07, a 12 meses.
- **Antes de cualquier capital:**
  - re-derivar con datos con permiso de trading;
  - probar en Demo;
  - capital ≥ 300-500 USDT.

# Misión 006 — Descubrimiento y desarrollo de una estrategia de futuros (informe)

**Fecha:** 2026-12-06 · **Estado:** SIN ESTRATEGIA CONFIRMADA. La mejor candidata, H-023 «tendencia
eficiente» en ETHUSDT, es **NO CONFIRMADA** en el holdout 2026. Queda en observación prospectiva
simulada. No se habilita dinero real.

## 1. Resumen
- **Qué se probó:** 14 familias de reglas nativas de futuros (318 variantes) y un modelo LightGBM, en
  ETHUSDT y BTCUSDT perpetuos (Binance USDⓈ-M), con costes reales (comisión, deslizamiento y funding)
  y un protocolo de tres tramos prerregistrado y publicado antes de cada ejecución:
  - descubrimiento en 2022-2023;
  - selección en 2024-2025;
  - una única confirmación en 2026.
- **Cribado (DEV 2022-2023, walk-forward):** pasaron 4 de las 30 combinaciones activo-familia (14
  familias de reglas y el modelo, en 2 activos): H-018 en ETH y en BTC, H-023 en BTC y H-031 en BTC.
- **Selección (2024-2025, Holm):** **ninguna pasó**. Las cuatro cayeron o quedaron en ruido (de
  −71 a +12 pb por operación). Por tanto no hay estrategia principal ni alternativa.
- **Mejor candidata (criterio prerregistrado en EXP-0012):** H-023 EFFICIENT_TREND en ETHUSDT. Era la
  única familia de ETH positiva en DEV y en selección, ambas fuera de muestra: +41,7 y +57,9 pb.
  - Se congeló y publicó (commit 3dc326b) antes de abrir 2026.
  - **Holdout 2026:** −42,8 pb por operación (98 operaciones; acierto 43,9 %; p = 0,77).
    **NO CONFIRMADA.**
- **Por qué falla** (§6.3, diagnóstico post hoc):
  - pierde en bruto, no por costes;
  - la variante elegida era un pico aislado (en selección, la mediana de sus 18 vecinas es −6,8 pb);
  - el ranking de variantes de 2024-2025 no predijo el de 2026 (correlación de rangos −0,40).
- **50 USDT:** incompatibles con esta regla. La orden mínima de ETH (≈ 21 USDT) arriesga ≈ 6 % del
  capital hasta el stop, frente a un máximo del 1,5 %. Harían falta ≈ 200 USDT (1,5 %) o ≈ 300 USDT
  (1 %). BTC: orden mínima ≈ 88 USDT.
- **Entregado:**
  - código, pruebas y resultados reproducibles;
  - panel móvil que calcula la señal en el teléfono con el conector Binance del usuario (solo
    lectura);
  - este informe;
  - prerregistro de la observación prospectiva (EXP-0013).

## 2. Capacidades usadas (inspección real)
- **Conector Binance (MCP) del usuario:**
  - Uso solo de lectura: filtros y comisiones de producción, velas y funding en vivo.
  - No se envió ninguna orden, transferencia ni cambio de cuenta.
  - Desde el contenedor de desarrollo, la API de producción responde 451. El conector funciona
    porque corre en su propia infraestructura.
- **Agentes especializados:**
  - **A, investigación y derechos de datos:** literatura y términos de los datos.
  - **C, futuros y microestructura:** especificaciones de producción.
  - **D, auditor adversarial:** revisó el código ANTES del cribado y halló 2 sesgos críticos y otros
    menores (§4).

  El investigador principal integró, decidió y ejecutó.
- **Cómputo:** Python (polars, numpy, LightGBM, scikit-learn), walk-forward, bootstrap por bloques y
  Holm. Node.js y Chromium para probar el panel.
- **Interfaz móvil:** artifact de claude.ai con el conector Binance del usuario, limitado a la
  herramienta de velas.

## 3. Datos y derechos
- **Fuente de investigación:** Binance Vision, con licencia de investigación
  (`docs/research/M006_DATA_RIGHTS.md`).
  - Perpetuos ETHUSDT y BTCUSDT: velas de 1 h con volumen tomador real y funding liquidado.
  - Prima perpetuo/índice de 1 h.
  - Posicionamiento cada 5 min: OI y ratios largo/corto.
- **No disponible en histórico:**
  - liquidaciones;
  - libro de órdenes, solo desde 2023;
  - mejores precios, solo de 2023-05 a 2024-03.

  No se simuló flujo de órdenes a partir de OHLC.
- **Defectos del origen tratados:**
  - filas de metrics desordenadas desde 2024-03-04 (DEC-040);
  - tramos con OI = 0, tratados como ausentes (adenda §8 del prerregistro EXP-0009).
- **Uso en vivo:** la señal se calcula con velas de la API oficial (conector del usuario), nunca con
  Vision (DEC-039). Para operar con dinero habría que re-derivar la estrategia con datos de la API
  oficial o de un proveedor que permita el trading.

## 4. Método (prerregistrado: `docs/research/PREREGISTRATION_EXP-0009.md` y `PREREGISTRATION_EXP-0012.md`)
- **Ventanas:**
  - DEV 2022-2023: descubrir.
  - 2024-01-08 … 2025-12-31: seleccionar. La reserva 2025 ya no era limpia para las binarias y se
    trató como selección, no como confirmación.
  - Holdout 2026: UNA confirmación de la estrategia congelada y publicada.
- **Familias:** 14 familias de reglas (318 variantes) y un LightGBM (H-029).
  - Mecanismos: funding y prima, OI y liquidaciones, flujo tomador, tendencia condicionada a
    eficiencia, compresión de volatilidad, estacionalidad horaria y de liquidación, guía BTC→ETH,
    ratio de varianzas, tendencia diaria y funding negativo extremo.
- **Costes:**
  - comisión taker 0,05 % por lado (la tarifa real de la cuenta);
  - deslizamiento 0,01 % por lado, 0,03 % en stops;
  - funding real liquidado.

  El spread medido de ETH es 0,07 pb: despreciable.
- **PnL:** lineal del contrato USDT-M.
- **Walk-forward por familia:** la variante se elige solo con operaciones que terminan antes del
  pliegue, con 2 días de embargo. El resultado es el de la familia, no el del mejor parámetro.
- **Multiplicidad:**
  - cribado permisivo (p < 0,10);
  - selección con Holm y α = 0,05;
  - confirmación única con α = 0,05.
  - p unilateral por bootstrap de bloques de 7 días del PnL diario.
- **Auditoría adversarial previa:** el agente D halló dos sesgos críticos: el PnL logarítmico y el
  funding en la salida. Se corrigieron y publicaron antes del cribado (adenda §7). La fila de OI = 0
  se corrigió y se re-ejecutó, conservando la primera ejecución (adenda §8).

## 5. Resultados

### 5.1 Cribado en DEV 2022-2023 (EXP-0009; OOF del walk-forward, neto por operación)

| Activo · familia | Operaciones | Neto medio | p | Estado |
|---|---|---|---|---|
| ETH · H-018 funding extremo (contraria) | 72 | +70,8 pb | 0,059 | PASA |
| ETH · H-023 tendencia eficiente | 142 | +41,7 pb | 0,122 | no pasa |
| BTC · H-018 | 73 | +44,0 pb | 0,070 | PASA |
| BTC · H-023 | 147 | +51,7 pb | 0,065 | PASA |
| BTC · H-031 funding negativo extremo | 107 | +49,8 pb | 0,045 | PASA |
| Referencia «siempre largo» (ETH / BTC) | 548 | +5,5 / +2,9 pb | 0,33 / 0,39 | — |
| LightGBM H-029 (ETH, h = 8 / 24) | 477 / 328 | −15,7 / −21,6 pb | 0,98 / 0,92 | no pasa |

- Las demás familias fueron negativas o no significativas en ambos activos.
- H-032 (Donchian diario) no generó ninguna operación con sus umbrales: queda sin evaluar.

### 5.2 Selección 2024-2025 (EXP-0010; walk-forward, Holm sobre las 4 elegibles)

| Activo · familia | Operaciones | Neto medio | p | p Holm | Resultado |
|---|---|---|---|---|---|
| ETH · H-018 | 128 | −36,3 pb | 0,856 | 1,0 | no pasa |
| BTC · H-018 | 55 | −43,1 pb | 0,796 | 1,0 | no pasa |
| BTC · H-023 | 64 | −71,0 pb | 0,944 | 1,0 | no pasa |
| BTC · H-031 | 132 | +12,0 pb | 0,325 | 1,0 | no pasa |
| ETH · H-023 (no elegible, descriptiva) | 185 | +57,9 pb | 0,051 | — | — |
| ETH · H-031 (no elegible, descriptiva) | 79 | +68,7 pb | 0,116 | — | — |

### 5.3 Confirmación única en el holdout 2026 (EXP-0012)
- **Estrategia:** H-023 ETHUSDT [L = 24, er = 0,4, h = 48], stop de 15 × ATR24, congelada en
  3dc326b.

| Tramo | Operaciones | Neto medio | Mediana | Acierto | p | Máx. caída (suma) |
|---|---|---|---|---|---|---|
| 2026-01-01 … 2026-12-01 | 98 | **−42,8 pb** | −65,8 pb | 43,9 % | 0,775 | 72 % del nocional |
| 2026 enero-junio | 55 | −29,4 pb | −35,4 pb | 49,1 % | 0,653 | — |
| 2026 julio-noviembre | 43 | −59,9 pb | −101,9 pb | 37,2 % | 0,786 | — |
| Referencia «siempre largo» 48 h | 166 | −40,3 pb | −48,7 pb | 41,0 % | 0,876 | — |

**Veredicto prerregistrado: NO CONFIRMADA.** El criterio era media > 0 y p < 0,05.

### 5.4 Robustez de la variante congelada (EXP-0010b; DEV y selección, dentro de muestra para la elección)
- **Placebo** (entradas aleatorias con la misma frecuencia, lado y horizonte): percentil 96 % en DEV
  y 98 % en selección.
- **Costes:** con comisión × 2 y 5 pb de deslizamiento sigue positiva: +35,6 pb en DEV y +47,8 pb en
  selección.
- **Vecindad:** la variante es un **pico aislado**.
  - En DEV solo 7 de 18 variantes son positivas (mediana −15,2 pb).
  - En selección, 8 de 18 (mediana −6,8 pb).
  - La elegida da +53,5 y +65,7 pb.

### 5.5 Diagnóstico post hoc del holdout (EXP-0012d; no cambia el veredicto ni elige nada)
- **Descomposición por operación:** bruto −30,7 pb, costes 12,0 pb y funding ≈ 0. La pérdida está
  en la señal.
- **Por lado:**
  - LARGO: 43 operaciones, −82,0 pb, acierto 34,9 %;
  - CORTO: 55 operaciones, −12,0 pb, acierto 50,9 %.

  ETH cayó un 44 % en el periodo.
- **Frecuencia:** la señal se dio con la misma frecuencia que antes (≈ 105 operaciones por año).
  Fue el resultado lo que cambió.
- **Familia:** en 2026, 12 de 18 variantes son positivas (mediana +21,6 pb). Las de 72-168 h
  funcionaron mejor en un año de caída sostenida.
  - La correlación de rangos selección → 2026 es **−0,40** (12 variantes con ≥ 20 operaciones).
  - Elegir la variante con datos pasados no aportó información.

## 6. Estrategia (mejor candidata implementada; NO CONFIRMADA)

### 6.1 Regla exacta (H-023 ETHUSDT, `config/strategies/m006_frozen.json`)

**Señal**
- **Temporalidad:** velas de 1 h del perpetuo ETHUSDT. Se decide al cierre de cada hora UTC.
- **Variables:**
  - R₂₄ = ln(C_t / C_{t−24});
  - eficiencia ER₂₄ = |R₂₄| / Σ_{i=t−23..t} |ln(C_i / C_{i−1})|. Exige ≥ 80 % de velas válidas en la
    ventana y no rellena huecos.
- **LARGO** si ER₂₄ ≥ 0,40 y R₂₄ > 0.
- **CORTO** si ER₂₄ ≥ 0,40 y R₂₄ < 0.
- **ABSTENERSE** en otro caso. También mientras haya una posición abierta: sin solapes, la siguiente
  decisión es al cierre de la vela de salida.

**Ejecución**
- **Entrada:** a mercado (taker) en la apertura de la vela siguiente. Precio de referencia: la
  apertura. Deslizamiento supuesto: 1 pb.
- **Salida:** por tiempo, a mercado al cierre de la vela t + 48. Duración máxima: 48 h.
- **Objetivo de precio:** ninguno.
- **Stop de protección:** STOP_MARKET con closePosition, disparado por precio de marca, a
  15 × ATR₂₄ desde la entrada. ATR₂₄ es la media de (H − L)/C de 24 velas, medida en la vela de
  decisión.
  - Distancia mediana: 14 % del precio.
  - Salta en ≈ 0,5-1,5 % de las operaciones.
  - Deslizamiento supuesto: 3 pb.
- **Invalidaciones:**
  - si falta una vela dentro de la tenencia, no se abre la operación;
  - el motor se detiene ante desfase de reloj, modo hedge o apalancamiento ≠ 1×.
- **Implementación:**
  - `src/oracle/futures/hypotheses.py::efficient_trend`, `lab.simulate`;
  - motor por eventos en `src/oracle/live/event_engine.py`;
  - réplica en el panel (`dashboard/m006/index.html`), probada contra Python.

### 6.2 Costes, expectativa y riesgo

| Concepto | Valor |
|---|---|
| Comisión | 0,05 % por lado: 10 pb ida y vuelta |
| Deslizamiento | 1 pb por lado; 3 pb en stop |
| Spread | ≈ 0,07 pb |
| Funding | real; ≈ −2 a 0 pb por operación de media |
| Coste total medio | ≈ 12 pb por operación |
| EV neto, DEV y selección | +41,7 y +57,9 pb (fuera de muestra) |
| EV neto, holdout 2026 | **−42,8 pb** (fuera de muestra) |
| Máxima caída, orden mínima | ≈ 6,4 USDT (DEV), 7,2 (selección), 15,1 (2026) |
| Peor operación, orden mínima | ≈ −3,5 USDT |
| Racha perdedora más larga | 5-7 operaciones |

**Reglas de control del motor:**
- tamaño por riesgo: objetivo 1 %, máximo 1,5 % hasta el stop;
- a 1×, margen aislado y modo one-way;
- nocional ≤ 50 % del capital;
- se abstiene si el mínimo del exchange obliga a superar el riesgo máximo;
- parada ante errores estructurales y desfase de reloj (DEC-037).

### 6.3 Por qué no alcanza los criterios
1. **No superó el cribado en DEV** (p = 0,12 > 0,10). Fue candidata solo por el criterio de «mejor
   candidata» del prerregistro EXP-0012, que es post hoc.
2. **No fue elegible en la selección:** positiva pero no significativa (p = 0,051), y no corregible
   por multiplicidad.
3. **Falló en el holdout 2026:** −42,8 pb, p = 0,77. Pierde en bruto, no por costes.
4. **Era un pico aislado:** sus vecinas de parámetros eran negativas en DEV y en selección, y el
   ranking de variantes no se conserva entre periodos.
5. **Es incompatible con 50 USDT** por la distancia del stop y la orden mínima (§7).

## 7. Capital de 50 USDT (`experiments/results/M006_capital.json`, filtros de producción)

| Medida (mediana; p95) | DEV | Selección | 2026 |
|---|---|---|---|
| Orden mínima | 20,8 USDT | 21,3 USDT | 20,8 USDT |
| Distancia del stop | 13,5 %; 27,8 % | 14,2 %; 25,5 % | 11,2 %; 22,1 % |
| Riesgo hasta el stop / 50 USDT | 5,8 %; 11,7 % | 6,1 %; 11,3 % | 4,8 %; 9,2 % |
| Capital para un riesgo del 1,5 % | 194; 390 USDT | 203; 377 USDT | 161; 306 USDT |
| Capital para un riesgo del 1 % | 291; 585 USDT | 304; 565 USDT | 241; 460 USDT |
| Señales operables con 50 USDT | 0,5 % | 0 % | 0 % |

- **Orden mínima:** ETHUSDT exige nocional ≥ 20 USDT y paso de 0,001 ETH. La orden mínima es
  ≈ 0,015 ETH, el 42 % del capital a 1×.
- **BTCUSDT:** incompatible (orden mínima ≈ 88 USDT).
- **Conclusión:** con 50 USDT la regla de riesgo impide operar esta estrategia. Subir el riesgo, el
  apalancamiento o usar todo el capital en una posición está fuera de las reglas del proyecto. Y sin
  ventaja demostrada no tendría sentido.
- **Objetivo aspiracional (500 USDT):** ninguna evidencia de esta investigación lo respalda.

## 8. Interfaz móvil
- **Panel:** https://claude.ai/artifact/2HGvoMi6VqqHtGu8XNndVq. Artifact privado del usuario; fuente
  en `dashboard/m006/index.html`.
- **Qué muestra:**
  - estado (NO CONFIRMADA), activo, estrategia y señal LARGO/CORTO/FUERA en la última vela cerrada;
  - entrada, stop, salida programada (no hay objetivo de precio) y tamaño para 50 USDT, que indica
    «no compatible» y el capital necesario;
  - riesgo en USDT y PnL estimado neto de comisiones;
  - confianza calibrada: acierto y pb netos del holdout 2026 por lado;
  - estado de la conexión y antigüedad de los datos;
  - historial de operaciones simuladas (≈ 20 días) y la tabla de validación histórica.
- **Etiquetas:** HISTÓRICO, SIMULADO y REAL. REAL: ninguna operación, la página no puede operar.
- **Cómo funciona:**
  - Lee cada minuto las 500 últimas velas de 1 h con el conector Binance del usuario.
  - Declara solo la herramienta `futures_usds_klineCandlestickData`, de solo lectura y sin
    herramientas de órdenes.
  - Calcula la regla en el teléfono. `tests/test_dashboard_core.py` comprueba con Node que el
    núcleo JS reproduce las operaciones, stops, posiciones y tamaños de Python.
  - Errores tratados por código, con botón de permiso cuando hace falta.
- **Uso desde Android:** guía en `docs/M006_ANDROID_GUIDE.md`.

## 9. Limitaciones
- **Holdout 2026 usado:** ya no sirve para confirmar ninguna otra estrategia de ETH/BTC (DEC-041).
  Los datos limpios que quedan son prospectivos, desde 2026-12-08.
- **Poca potencia:** con ≈ 100 operaciones al año y una desviación de ≈ 5 % por operación, el error
  típico de la media anual es ≈ 50 pb. Un año de observación solo detectaría ventajas de más de
  ≈ 120 pb con potencia del 80 %. Una ventaja de +50 pb necesitaría varios años para confirmarse.
- **Sin liquidaciones ni libro histórico completo:** las hipótesis de microestructura (H-021, flujo
  tomador real) se probaron con lo disponible y no se simuló flujo desde OHLC.
- **H-032** no generó operaciones (umbrales demasiado estrictos): sin evaluar.
- **El panel no incluye el funding** en el PnL simulado. Su historial empieza con la ventana de
  velas (≈ 20 días), así que la primera operación puede diferir del backtest completo por la regla
  de no solapamiento.
- **Licencias:** modelos y señales derivados de Vision quedan bajo su licencia de investigación;
  para operar hay que re-derivar con datos con permiso de trading (DEC-039).
- **Corte de conocimiento:** posible conocimiento previo del investigador de 2026-H1, informado
  aparte, sin efecto en el veredicto.

## 10. Investigación que sigue (sin empezar de cero)
1. **EXP-0013, observación prospectiva** (prerregistro `docs/research/PREREGISTRATION_EXP-0013.md`):
   - la variante congelada, sin cambios, desde 2026-12-08;
   - el panel la muestra en vivo;
   - evaluación final el 2027-12-08 con el mismo código y criterio que EXP-0012.
2. **EXP-0014 propuesto, generalización entre activos de la familia H-023** (requiere prerregistro
   antes de ejecutar):
   - versión SIN elección de parámetros: media de las 18 variantes, motivada por la correlación de
     rangos −0,40;
   - probada en perpetuos líquidos no examinados por ORACLE en 2022-2025;
   - además daría activos con nocional mínimo de 5 USDT, compatibles con 50 USDT, si los filtros de
     producción lo confirman.
3. **Datos con permiso de trading** (API oficial o Tardis.dev) para re-derivar cualquier candidata
   antes de dinero real.

## 11. Binarias (aplazado): variables registradas para estudiar la conversión
- **Señal:** hora de la decisión, dirección y horizonte. Hoy son 48 h, muy largas para vencimientos
  binarios típicos.
- **Acierto direccional a vencimientos fijos:** 1, 4 y 24 h tras la señal, a partir de las mismas
  velas.
- **Pago mínimo para equilibrio:** 1/acierto − 1, comparado con el pago real del bróker.
- **Dependencia del horario de vencimiento:** desfase entre la vela de decisión y la hora de
  liquidación.

Con el acierto del holdout (43,9 %), ninguna conversión a binaria sería rentable.

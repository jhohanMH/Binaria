# M007 — Auditoría final (Agente 7, etapa G)

**Fecha:** 2026-12-07.

**Alcance:**
- legitimidad de la ronda 2;
- corrección de la confirmación única;
- guiones de capital y de paper;
- concordancia de `docs/research/M007_REPORT.md` con los JSON.

**Método:** git log y reflog de `origin/main`, `logs/holdout_access.jsonl`, fechas de la caché de
variantes, lectura del código y dos comprobaciones nuevas en `research/m007_audit/`:
- `f1_ties_cumsum.py`;
- `f2_missing_settlement.py`.

No se modificó ningún archivo del proyecto ni se abrió ninguna ventana protegida.

## Veredicto
**Sin hallazgos CRÍTICOS ni MAYORES.**
- **Ronda 2:** legítima.
- **Confirmación:** se hizo una sola vez, después del congelamiento publicado, con el código
  verificado.
- **Informe:** sus cifras coinciden con los JSON.
- **Conclusión C (SIN VENTAJA DEMOSTRADA):** se sostiene.

Hay **7 MENORES**, la mayoría de documentación o de coherencia entre el backtest y el paper.

## 1. Ronda 2 y orden de los pasos — correcto

| Paso | Commit (UTC) | Push (UTC) | Evidencia |
|---|---|---|---|
| Prerregistro R2 | 4e580ac 23:43:48 | 23:43:50 | Incluye el código de `--phase r2` |
| Resultados R2 | 610f64b 23:50:08 | 23:50:10 | `M007_r2.json`: `code_version` = 4e580ac (árbol limpio), escrito a las 23:49:43 |
| Congelamiento | 18e225d 23:50:16 | 23:50:18 | `frozen_at` 23:50:10, `freeze_code_version` 610f64b |
| 1.er acceso de activos ≠ BTC/ETH a CONFIRMATION_RESERVE_2025 / HISTORICAL_BLIND_HOLDOUT | — | — | **23:50:43** (ingesta de SANDUSDT), 25 s después del push del congelamiento. **0 accesos antes** |
| Carga de investigación para la confirmación | — | — | 00:13:43–45, 155 filas, todas distintas: **una sola carga** |
| Confirmación publicada | 4032176 00:14:36 | 00:14:38 | `M007_confirmation.json` escrito a las 00:13:45 |

**Sin cálculos de SELECCIÓN antes del prerregistro R2** (caché `data/derived/m007/variants/`):
- antes del prerregistro solo había **613** series que cubrían SELECCIÓN:
  - 12 variantes de PREMIUM;
  - la referencia;
  - 600 del placebo de PREMIUM (12 × 50).
- después aparecen 1014:
  - las 114 variantes restantes;
  - 900 del placebo de CARRY (18 × 50).
- Así, el PnL de SELECCIÓN de las otras 13 familias no se calculó antes de publicar la regla R2.

**Mismas familias, mismos costes:**
- `n_trials` = 126 (14 familias, como la adenda 7b7fec8).
- El único cambio en `multi.py` entre la adenda y R2 es da12bb1, la corrección del tick en cierres
  forzados. Se hizo tras un fallo previo a cualquier resultado y antes del cribado DEV.
- Costes: comisión 5 pb y deslizamiento de max(1 pb, ½ tick), banda 0,25 y coste por cambio de
  variante. Son los mismos en R2 y en la confirmación.

**Regla aplicada:**
- elegibles: CARRY (PBO 0,29; 7/11), RESREV y REV;
- Holm: 0,339 / 0,514 / 0,514, así que ninguna pasa;
- la mejor candidata es la elegible de mayor t: **M7_XS_CARRY**.
- `freeze_pick`: H = 72, q = 1/3, R = 72 (t 1,18), idéntico a `m007_frozen.json`.

## 2. Confirmación — correcta
- **Huellas:** los SHA-256 de los 8 archivos congelados coinciden con el árbol en b95aa4a, donde se
  ejecutó. No hubo cambios de código entre 18e225d y 4032176.
- **Universo:** 28 activos (los 30 sin BTC ni ETH), con datos en 26: LUNA y MATIC no cotizan en la
  ventana. Ni BTC ni ETH aparecen en el panel.
- **Decisiones:** `decision_grid(start = 2025-02-19)`. En la rejilla de 72 h, la primera decisión
  cierra el 2025-02-20 a las 00:00.
- **Días:** la serie diaria va del 2025-02-19 al 2026-11-30, 650 días = 316 + 181 + 153 de los
  sub-tramos.
- **Calentamiento:** desde 2024-11-01, como dice el prerregistro R2.
- **Costes:** `PortfolioCosts()`, banda 0,25 y ticks, como en el desarrollo.
- **p y Holm:**
  - un p ausente o no finito pasa a 1,0 (la corrección H2 está aplicada);
  - con una sola estrategia, Holm = p = 0,162, y el veredicto es **NO_CONFIRMADA**;
  - la referencia «mercado largo» se calcula sobre los mismos activos.

## 3. Capital y paper
**`m007_paper.py` reproduce la regla del backtest:**
- ventana de liquidaciones [T − 72 h, T − 1 h] (= aperturas d−71 … d), con las horas redondeadas
  hacia abajo como en `build_panel`;
- antigüedad ≤ 9 h y la misma función `xs_weights`;
- los activos con funding cada 4 h (ALICE, AXS, XTZ) suman 18 liquidaciones, igual que
  `funding_sum`.

**Instantánea del 2026-12-06 a las 00:00:**
- 23 activos, sin grupos empatados;
- 7 largos con el funding más bajo y 7 cortos con el más alto, a 0,0714 cada uno: correcto.

**Dimensionado:**
- riesgo máximo por posición del 1,01 % (300 y 500 USDT);
- bruto conseguido 0,93 y neto ≈ 0;
- no se encontraron errores.

## 4. Informe frente a los JSON — coinciden
Comprobado cifra a cifra:
- tabla DEV (14 familias, referencia −2,2);
- selección: −1,81, p 0,70, 2/5, PBO 0,60, placebo 0,66 y mercado +3,95;
- R2: +3,18, p 0,113, PBO 0,29, placebo 1,0 con mediana −1,9, DSR 0,05 y beta ≈ 0;
- confirmación y sub-tramos: +3,45 / 0,162 / 0,79; +11,28 / 0,007; +1,77 / 0,40; −10,72 / 0,94;
  referencia −10,69;
- comisiones −11,3 % y funding +16,5 %;
- tabla de capital y mínimos: 281, 283 (p90 475) y 189 (p90 317);
- cobertura (velas ≥ 99,3 %, LUNA 17 %; funding 100 %; prima ≥ 99,7 %);
- 245 conjuntos y 307 pruebas.

## Hallazgos MENORES
1. **Empates: el backtest no los detecta siempre**
   (`lab.roll_sum`, usado por `multi_families.funding_sum`).
   - **Causa:** la suma móvil es una diferencia de sumas acumuladas, y su redondeo depende de la
     binada del funding acumulado de cada activo.
   - **Evidencia (F1):** la misma ventana de 9 × 0,0100 % da distintos valores según el acumulado
     previo:
     - con un acumulado de 0,03: 0,0008999999999999946;
     - con 0,10: 0,0009000000000000258;
     - con ≥ 0,3: 0,0008999999999999009.
   - **Consecuencia:**
     - `_slots` (`v == b`) solo reparte cupo entre empatados de la misma binada;
     - el resto se desempata por residuo de redondeo, en función del funding acumulado;
     - esto ocurrió en DEV, R2 y la confirmación;
     - el paper suma de forma exacta y sí reparte;
     - en la instantánea actual no hay empates, así que no hay diferencia.
   - **Corrección:** suma exacta por ventana (`sliding_window_view(...).sum(1)`) o redondear a 1e-12
     antes de ordenar, igual en el backtest y en el paper. Documentarlo antes de comparar el paper
     con el backtest.
2. **«Si falta una liquidación, el activo se abstiene» es inexacto** (informe §6).
   - **Evidencia (F2):** con una liquidación ausente en la ventana de 72 h, el backtest da
     `funding_sum` = 0,0008 en lugar de NaN. Solo 7-8 horas pasan a ser desconocidas y la regla del
     80 % lo tolera. El paper da también 0,0008.
   - El activo parece de funding más bajo. Es el residuo del hallazgo H3 previo.
   - **Corrección:** exigir el recuento completo de liquidaciones esperadas en la ventana, o
     corregir el texto.
3. **«La media se replicó» está sobrevendido** (informe §5.4).
   - Ninguna de las dos medias es significativa (p 0,113 y 0,162).
   - El IC95 de la confirmación es [−3,4, +10,1] pb/día.
   - El signo se deteriora por tramos: +11,3, +1,8 y −10,7.
   - Los «≈ 4 años para p < 0,05» suponen un Sharpe verdadero de 0,8, que 2026-H2 contradice.
   - **Corrección:** decir «estimaciones puntuales parecidas, ninguna significativa y con un
     deterioro reciente».
4. **El texto del stop no coincide con el JSON** (informe §6). Dice que «un stop de 15 × ATR24
   respeta el riesgo», pero `M007_capital.json` tiene `chosen_k: null`: ningún k cumplió la regla
   de ≤ 5 % de stops (k = 15 da un 7,1 %). Además, el paper usa un stop indicativo del 15 % y el
   análisis de capital usa ATR (mediana ≈ 20-26 %). Unificar y decirlo.
5. **Reproducibilidad del capital:** `M007_capital.json` tiene `code_version` «4032176…+dirty». Se
   ejecutó antes de hacer commit del guion (9925737). Conviene repetirlo desde el commit.
6. **Diferencias del paper con el backtest** (sin efecto hoy):
   - no aplica la antigüedad ≥ 30 días ni exige precio en T;
   - el registro guarda pesos objetivo, no cantidades con la banda del 25 %.
   - Para seguir el PnL prospectivo de forma comparable, aplicar la banda y cantidades constantes.
7. **Detalles del prerregistro R2:**
   - **Fecha:** dice «publicado el 2026-12-07», pero el commit es del 2026-12-06 a las 23:43 UTC.
   - **Corte de la `freeze_pick`:** el texto dice «anterior a 2025-01-29», pero el código incluye
     el 2025-01-29.
   - **Pliegues:** «≥ 6 de 11» se aplicó también a familias con 9 o 10 pliegues.
   - **Huellas:** no cubren `oracle/storage` ni `oracle/ingestion`, que se usan en la carga.

   Ninguno cambia el resultado.

## Verificado sin objeciones
- **Prerregistro y orden:** publicado antes de calcular; cada paso hizo push antes del siguiente.
- **Ventanas protegidas:** solo se abrieron tras el congelamiento.
- **Una sola confirmación** y huellas verificadas.
- **El análisis de capital posterior** abrió las ventanas con un motivo explícito y es descriptivo.
  El stop no se adoptó: no hubo ajuste tras la confirmación.
- **Placebo de R2:** conserva la rotación (permutación fija y repetición del walk-forward).
- **Conclusión C** y la decisión de no habilitar capital: coherentes con el prerregistro R2 §4.

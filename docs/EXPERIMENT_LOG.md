# Registro de experimentos

Se registran **todos** los experimentos, incluidos los fallidos. Ningún experimento se borra.
Cada entrada indica: tipo, pregunta, diseño fijado antes de ejecutar, datos, versión de código, resultado y uso del holdout.

---

## EXP-0001 — Fidelidad de etiquetas con velas frente a operaciones
- **Tipo:** calidad de datos / metodología. **No** evalúa ninguna hipótesis predictiva.
- **Script:** `experiments/exp_0001_label_resolution.py` · **Resultado:** `experiments/results/EXP-0001.json`
- **Pregunta:** ¿con qué frecuencia una etiqueta reconstruida con velas de 1 minuto difiere de la reconstruida con operaciones individuales?
- **Diseño:** BTCUSDT (Binance spot), 2024-01-02; decisiones cada 60 s; latencia 1 s; horizontes 60/300/900 s; 2 decimales; regla `LAST_AT_OR_BEFORE`.
- **Datos:** `real_trades.BTCUSDT.a3c8b28bad6f70d9` (exacto), `real_bars.BTCUSDT.a8b84e2188a27755` (aproximado).
- **Holdout:** no se accede (datos de 2024).

| Horizonte | Decisiones | Discrepancias | Tasa | Empates exactos |
|---|---|---|---|---|
| 60 s | 1.438 | 40 | 2,78 % | 4 |
| 300 s | 1.434 | 21 | 1,46 % | 3 |
| 900 s | 1.424 | 14 | 0,98 % | 0 |

- **Conclusión:** las etiquetas con velas no son aptas para validar contratos de 60 s (DEC-008).
- **Limitaciones:** un día, un activo, una fuente. Magnitud orientativa, no estimación general.
- **Versión de código:** la indicada en el JSON de resultados.

---

## EXP-0001-v2 — Descomposición y sensibilidad a referencias de precio (amplía EXP-0001)
- **Estado:** DISEÑO REGISTRADO (2026-12-05, antes de ejecutar). EXP-0001 (v1) y su resultado no se modifican.
- **Script:** `experiments/exp_0001_v2_label_reference_sensitivity.py` (el diseño completo está en su docstring) · **Resultado previsto:** `experiments/results/EXP-0001-v2.json`
- **Datos:** semana 2024-01-01..07 (`METHODOLOGY_SANDBOX_2024W01`), BTCUSDT/ETHUSDT spot, índice, precio de marca y bid/ask del perpetuo (1 día, BTC).
- **Control:** debe reproducir la cifra de v1 (BTCUSDT 2024-01-02, 60 s: 40/1.438).

## EXP-0002 — Potencia estadística formal
- **Estado:** DISEÑO REGISTRADO (2026-12-05, antes de ejecutar).
- **Script:** `experiments/exp_0002_power_analysis.py` · **Resultado previsto:** `experiments/results/EXP-0002.json`
- **Nota de diseño:** la verificación empírica calcula solo retardos SOLAPADOS; los no solapados (información predictiva) se omiten a propósito.

---

## Resultados y correcciones (2026-12-05, tras la ejecución)

### Nota de corrección sobre EXP-0001 (v1)
El resultado numérico de EXP-0001 es correcto y reproducible: EXP-0001-v2 obtiene de nuevo 40 discrepancias el 2024-01-02 a 60 s. Su n difiere en 1 (1.439 frente a 1.438) por incluir el extremo final de la rejilla. **Su conclusión, en cambio, se corrige**: la discrepancia no se debe a la resolución de las velas, sino a la latencia de 1 s y a la regla de selección del precio. Además, un único día subestimaba la magnitud semanal. La entrada original se mantiene sin cambios.

### EXP-0001-v2 — RESULTADO
- **Estado:** EJECUTADO.
- **Versión de código:** `32b1942` (limpio). Una primera ejecución con cambios solo de documentación sin confirmar dio resultados idénticos bit a bit (`logs/EXP-0001-v2_run1_dirty.json`, no versionado).
- **Resultado:** `experiments/results/EXP-0001-v2.json`. Resumen en `FASE_0_VIABILIDAD.md` §C (v1.1).
- **Hallazgos:**
  1. Componente de representación (apertura de vela frente a primera operación ≥ t, 0 s): 0 discrepancias en 60.432 decisiones.
  2. Efecto de la latencia (0 frente a 1 s) a 60 s: 4,14 % (BTC) y 3,66 % (ETH).
  3. Efecto de la regla de selección: 1,36 % y 1,13 %.
  4. Sensibilidad a otras referencias a 60 s: 1,6–9,6 %.
  5. Efecto sobre estrategias no informativas: ≤ 0,6 pp (significativo solo con el índice a 60 s).
  6. Discrepancias concentradas en movimientos < 1 pb.
- **Holdout:** no accedido (solo sandbox).

### EXP-0002 — RESULTADO
- **Estado:** EJECUTADO sobre `32b1942`. El marcador `+dirty` del JSON se debe únicamente a un archivo de resultados aún no confirmado; el código coincide con `32b1942`.
- **Resultado:** `experiments/results/EXP-0002.json`; resumen en `FASE_0_VIABILIDAD.md` §D.
- **Hallazgos:**
  - n estable exacto: 3.883 (m = 1) y 10.593 (m = 100), con pago 0,80 y δ = 0,02;
  - DEFF por solapamiento: 3,78 (300 s) y 10,99 (900 s); empírico (BTC): 3,69 y 9,84.

---

## EXP-0003 — Velas spot de 1 s frente a operaciones exactas
- **Estado:** DISEÑO REGISTRADO y publicado en GitHub antes de descargar las velas de 1 s y de ejecutar (2026-12-05).
- **Script:** `experiments/exp_0003_one_second_klines.py` (diseño completo y criterio de adopción en el docstring) · **Resultado previsto:** `experiments/results/EXP-0003.json`.
- **Datos:** solo `METHODOLOGY_SANDBOX_2024W01` (velas de 1 s diarias de BTCUSDT y ETHUSDT + aggTrades ya auditados).
- **Criterio de adopción fijado de antemano:** 0 discrepancias de OHLC y número de operaciones por segundo, y acuerdo de resultados ≥ 99,9 % en todas las celdas activo × horizonte × latencia, por referencia (FIRST / LAST).

### EXP-0003 — RESULTADO
- **Estado:** EJECUTADO sobre `80d6acc` (el marcador `+dirty` se debe solo a `experiments/results/EXP-0003_inputs.json`, aún no confirmado; el código coincide).
- **Insumos:** `real_bars.BTCUSDT.02f1fadbd402b456` y `real_bars.ETHUSDT.118ce8ba02ae2104` (velas de 1 s, 604.800 filas cada una = 7 × 86.400: Binance publica también los segundos sin operaciones, con 0 operaciones: 21.516 en BTC y 101.079 en ETH).
- **Cruce por segundo:** 0 discrepancias de OHLC, número de operaciones y volúmenes en 583.284 (BTC) + 503.721 (ETH) segundos con operaciones; 0 segundos con operaciones sin vela.
- **Veredicto según el criterio prerregistrado: NO SE ADOPTAN** las velas de 1 s, ni para FIRST ni para LAST.
  - LAST falla con latencia 0 (acuerdo 98,66 % a 60 s en BTC y ETH). Causa: en ~75 % de los inicios de minuto hay operaciones exactamente en el milisegundo de la frontera, que "última ≤ T" incluye y la vela del segundo anterior no. Con latencias de 1, 2 y 5 s, todas las celdas LAST ≥ 99,98 %.
  - FIRST: acuerdo de resultados del 100 % en todas las celdas, pero el estado evaluable de ETH a 60 s con latencias de 1, 2 y 5 s es del 99,77–99,80 %. Causa: **error de diseño**. El docstring afirma que usar el inicio de la vela como instante de observación es conservador, y para FIRST no lo es: la vela parece fresca cuando la operación real llegó más tarde del umbral de antigüedad.
- **Hallazgo de microestructura (sandbox):** actividad concentrada en el milisegundo exacto de cada inicio de minuto. Con decisiones alineadas al minuto, la convención inclusiva o exclusiva del precio de referencia importa mucho.

## EXP-0003b — Referencias estrictas y antigüedad en segundos enteros (motivado por EXP-0003)
- **Estado:** DISEÑO REGISTRADO y publicado antes de ejecutar. **Diseñado después de ver EXP-0003**: no es confirmatorio y no altera el veredicto de EXP-0003.
- **Script:** `experiments/exp_0003b_strict_references.py` · **Resultado previsto:** `experiments/results/EXP-0003b.json`.
- **Criterio:** equivalencia exacta (100 %) entre etiquetas desde operaciones y desde velas de 1 s, para LAST_STRICT (< T) y FIRST_SECONDS, en todas las celdas.
- **Alcance de la conclusión:** si se cumple, las velas de 1 s son una base válida *para esas definiciones*. Cambiar el contrato de referencia (DEC-007) es una decisión de la Fase 2 (propuesta DEC-027).

### EXP-0003b — RESULTADO
- **Estado:** EJECUTADO sobre `24c0c5e` (limpio). Resultado: `experiments/results/EXP-0003b.json`.
- **Equivalencia exacta:** 0 desacuerdos de resultado o de estado evaluable en 483.456 comparaciones (BTC y ETH × 60/300/900 s × latencias 0/1/2/5 s × LAST_STRICT / FIRST_SECONDS).
- **Conclusión acotada:** para las referencias estrictas con antigüedad en segundos enteros, las velas spot de 1 s de Binance son una base exacta equivalente a las operaciones. Para "última ≤ T" (DEC-007 vigente) no lo son (EXP-0003). Latencias no enteras y referencias con ventana (mediana, VWAP) siguen requiriendo operaciones.

## EXP-0004 — ORACLE-SR-01: evaluación histórica (H-016)
- **Estado:** DISEÑO PRERREGISTRADO (`docs/PREREGISTRATION_ORACLE_SR01.md`), congelado y publicado antes de ejecutar y antes de ver ningún resultado de la estrategia.
- **Estrategia:** reversión tras shock normalizado por volatilidad con recuperación (`docs/strategies/ORACLE-SR-01.md`); configuración `config/strategies/oracle_sr01.yaml` v1.0.0.
- **Script:** `experiments/exp_0004_oracle_sr01.py`. Exige el árbol de trabajo limpio. Resultados: `experiments/results/EXP-0004.json` y `docs/strategies/ORACLE-SR-01_RESULTS.md`.
- **Datos:** velas spot de 1 s de BTCUSDT y ETHUSDT, 2022-01-01 … 2025-02-18, 38 datasets mensuales por activo (`experiments/results/EXP-0004_inputs.json`). Se cargan con propósito `research` y excluyen la semana sandbox.
- **Contraste confirmatorio:**
  - familia de 6 celdas (2 activos × 60/300/900 s) en VALIDATION 2024;
  - binomial exacta unilateral frente a 5/9 y corrección de Holm con α = 0,05;
  - reglas SUPPORTED / REFUTED / INCONCLUSIVE de `docs/strategies/ORACLE-SR-01_VALIDATION.md` §5.
- **Comparaciones:** aleatorio, momentum de 5 min y reversión simple; placebo de 24 h; sensibilidades de latencia (0/1/2/5 s), VWAP de 5 s, pagos y empates; desgloses por régimen, dirección y fase del reloj; concentración temporal.

### EXP-0004 — RESULTADO
- **Ejecución:** de 22:11:25Z a 22:17:49Z sobre `05941d1`, con el árbol limpio al empezar y al terminar.
  - `05941d1` solo añade a `31db72d` el evento EN_INVESTIGACION y `PUBLICATION.md`: los archivos congelados son idénticos (huella combinada `a6e170fc…` verificada antes de ejecutar).
  - Huella de los insumos: `20b31cdd…`, igual a la del prerregistro.
- **Datos:** 1.638.568 velas de 1 min por activo (2022-01-01 … 2025-02-18, sin la semana sandbox); 93,7 M (BTC) y 79,6 M (ETH) segundos con operaciones.
- **Actividad:**
  - 31–50 candidatos al día por activo;
  - abstención del 96,6–97,9 % de las ventanas válidas;
  - 0–130 ventanas inválidas por periodo, por huecos de origen.
- **Veredicto según las reglas prerregistradas: REFUTED en las 6 celdas** (BTCUSDT y ETHUSDT × 60/300/900 s).
  - En todas, el límite superior del IC 95 % de EV(0,80) en VALIDATION es < 0.
  - Celdas primarias (300 s, VALIDATION):
    - BTC: acierto 51,94 % (n = 7.881), EV −0,065 [−0,085, −0,044];
    - ETH: acierto 52,55 % (n = 8.315), EV −0,054 [−0,073, −0,034].
  - **H-016 → RECHAZADA** (evento 18 del registro).
- **Lo que sí muestran los datos (descriptivo, no confirmatorio):**
  - existe una reversión pequeña y estable a 300/900 s: acierto de 51,2–54,6 % según activo, horizonte y periodo;
  - supera el percentil 97,5 del benchmark aleatorio (51,1–51,3 %), el placebo de 24 h (49–50 %) y el momentum de 5 min (48,5–49,6 %);
  - a 60 s no hay ventaja: 49,8–50,6 % en VALIDATION, sin superar al aleatorio;
  - el pago neto de equilibrio observado es 0,86–0,93: muy por encima de 0,80.
- **Robustez del resultado negativo:**
  - EV(0,80) < 0 con latencias 0/1/2/5 s y con VWAP de 5 s (diferencias ≤ 0,011);
  - también < 0 sin los 5 mejores días, dejando fuera cualquier mes y en casi todos los trimestres;
  - mismo patrón con extremos de los cierres de 1 s.
- **Frente a la reversión simple:** la confirmación de recuperación no mejora en BTC (52,3 % frente a 51,9 % a 300 s) y mejora poco en ETH (52,6 % frente a 52,0 %).
- **Escenario de pago 0,90 (sensibilidad prerregistrada, no confirmatoria; 6 pagos × 6 celdas):**
  - ETH 900 s: EV +0,021 en VALIDATION (IC [−0,002, +0,043]) y +0,019 en ALL (IC [+0,006, +0,031]).
  - El resto, ≈ 0 o negativo.
  - **No es evidencia de rentabilidad:**
    - no hay corrección por multiplicidad;
    - no se sabe si alguna plataforma ofrece ese pago ni si liquida con una referencia equivalente.
  - Cualquier hipótesis derivada de aquí es nueva y requiere datos no usados (DEC-032).
- **Desgloses descriptivos (muchas categorías; sin inferencia):**
  - régimen EXTREME a 300/900 s con acierto de 54–56 % (n = 246–377);
  - fase M15 en ETH a 900 s: 59,4 % (n = 318);
  - en BTC a 300 s, CALL tras caídas acierta más (53,0 %) que PUT tras subidas (50,6 %); en ETH no hay asimetría.
- **Salidas:** `experiments/results/EXP-0004.json`, `docs/strategies/ORACLE-SR-01_RESULTS.md`.

## EXP-0005 — Descubrimiento en DEVELOPMENT (2022–2023) — RESULTADO
- **Diseño:** `docs/research/RESEARCH_PROGRAM.md`; laboratorio publicado antes de explorar (`8d7a3fa`). Validación walk-forward por trimestres (2022T3 … 2023T4) con embargo de 1 día. Informe: `docs/research/EXP-0005_DISCOVERY.md`.
- **Ensayos:** 738 celdas únicas (1.348 registros con las reejecuciones) en `experiments/results/EXP-0005_trials.jsonl`.
- **Hallazgos fuera de muestra (DEV):** la reversión intradía domina.
  - **Reglas.** Las mejores familias (con L1 equivalente):
    - HOUR_REV BTC 900 s: 59,5 %, EV(0,80) +0,070 [+0,042, +0,099];
    - QUARTER_REV BTC 300 s: 58,5 %;
    - VOL_SPIKE_REV BTC 300 s: 58,5 %;
    - REV_VWAP BTC 900 s: 57,1 %.
    7 celdas de BTC sobreviven a Holm sobre 114.
  - **Modelos.** Calibrados; con τ walk-forward, GBM y el conjunto alcanzan 56,6–58,8 %.
  - **Meta-etiquetado** de reversiones de 15 min: 58,0–58,7 % a 900 s.
  - **Variables más informativas:** posición en el rango de 4 h, desviación frente al VWAP de 60 min, hora del día y fase de financiación, régimen de volatilidad.
- **Sin ventaja:** continuación y momentum, falsas rupturas (EV < 0), squeeze y la mayoría de celdas de 60 s.
- **Selección:** 27 candidatas por regla mecánica → EXP-0006.

## EXP-0006 — Cribado de 27 candidatas congeladas (2024 + 2025-01-01..02-18)
- **Estado:** PRERREGISTRADO (`docs/PREREGISTRATION_EXP-0006.md`), publicado antes de ejecutar. Candidatas: `experiments/candidates/EXP-0006_candidates.json` (SHA-256 `5bb57415…`).

### EXP-0006 — RESULTADO del cribado
- **Ejecución:** 2026-12-06T03:08:51Z sobre `917cd3c`, con el árbol limpio y el SHA-256 de candidatas y artefactos verificado. Salidas: `experiments/results/EXP-0006.json` y `docs/research/EXP-0006_SCREENING.md`.
- **AVANZAN 5 de 27** (S1 ∧ S2 ∧ S3):
  - **C13** HOUR_REV[θ=2] ETH 900 s: 60,9 %, n = 361 (ADDITIONAL n = 43 < 100: S2 no se aplica);
  - **C20** GBM τ = 0,60 BTC 900 s: 62,7 %, n = 493, EV +0,128 [+0,046, +0,209], Holm(K) 0,035, fuerte;
  - **C22** conjunto τ = 0,60 BTC 900 s: 65,4 %, n = 237, Holm(K) 0,035, fuerte;
  - **C25** meta REV_Z[k=5] τ = 0,57 ETH 900 s: 58,0 %, n = 2.415, EV +0,045 [+0,008, +0,081], ADDITIONAL +0,034;
  - **C26** meta REV_Z[k=15] τ = 0,60 BTC 900 s: 67,6 %, n = 75 (muestra muy pequeña).
- **No avanzan:**
  - **C12** HOUR_REV[θ=1] BTC 900 s: 58,4 %, p 0,003. Falla S2: EV −0,02 en ADDITIONAL, n = 298. Conserva su camino prospectivo.
  - La mayoría de reglas se degradan en 2024: REV_VWAP y REV_Z negativos; QUARTER_REV y VOL_SPIKE_REV positivos sin significación.
  - Los modelos de 300 s casi no operan en 2024 (39–95 operaciones): el régimen cambia la distribución de p̂.
- **Siguiente paso:** EXP-0007, confirmación de C13, C20, C22, C25 y C26 en la reserva 2025, con Holm sobre 5, según el prerregistro §5.

## EXP-0007 — Confirmación en la reserva 2025 — RESULTADO
- **Ejecución:** 2026-12-06T03:12:37Z sobre `e15d7f2` (árbol limpio).
  - Datos: velas de 1 min publicadas de [2025-02-19, 2026-01-01), 455.040 min por activo, descargados con acceso auditado tras publicar el cribado (`c0741c0`) y el script (`269bf56`).
  - Salidas: `experiments/results/EXP-0007.json`, `docs/research/EXP-0007_CONFIRMATION.md`.
- **Veredictos (prerregistrados):**
  - **CONFIRMADAS 3 de 5:**
    - C13 HOUR_REV[θ=2] ETH 900 s: 62,7 %, n = 271, EV(0,80) +0,129 [+0,027, +0,231];
    - C20 GBM τ = 0,60 BTC 900 s: 60,9 %, n = 481, EV +0,097 [+0,021, +0,177];
    - C25 meta REV_Z[k=5] τ = 0,57 ETH 900 s: 57,8 %, n = 2.380, EV +0,041 [+0,005, +0,078].
    Holm = 0,0496 para las tres.
  - **NO CONCLUYENTES:** C22 (conjunto BTC 900 s, 60,0 %, n = 250) y C26 (meta BTC 900 s, n = 93).
- **Diagnósticos (no confirmatorios; `EXP-0007_diagnostics.json`):**
  - C13 y C25 superan con claridad al aleatorio con la misma proporción CALL y al placebo de 24 h, y resisten 60 s de retraso;
  - C20 opera PUT el 86 % de las veces: parte de su ventaja puede deberse a la tendencia de 2025.
- **Consecuencia:** H-017 → VALIDADA_INTERNAMENTE → PENDIENTE_VALIDACION_PROSPECTIVA. Estrategias documentadas en `docs/strategies/ORACLE-CONFIRMED-2025.md`.


## EXP-0008 — Futuros perpetuos USDⓈ-M: selección y validación económica — RESULTADO
- **Ejecución:** 2026-12-06, primero sobre el árbol de trabajo posterior a `1dd1592` (código de futuros aún sin publicar). **Reproducción** sobre el commit publicado y limpio `2db5a27`: descubrimiento y evaluación reciente con cifras idénticas. `EXP-0008_discovery.json` registra ahora `code_version = 2db5a27…`. Los scripts de señales binarias y de entrada maker se reejecutaron dos veces con JSON idénticos byte a byte.
- **Datos:** velas de 1 h y funding de perpetuos de Binance Vision 2022–2025 (`EXP-0008_inputs.json`). El descubrimiento usa solo DEV.
- **Resultados** (`docs/research/EXP-0008_FUTURES.md`):
  - **Señales binarias C12, C13, C20 y C25 como futuros:** ventaja bruta de 0,6–6 pb frente a un coste de 7–11 pb → netas negativas en todos los periodos. Maker: selección adversa.
  - **TSMOM, DONCHIAN y RANGE_REV:** walk-forward OOF negativo en ETH y BTC; **0 candidatas**.
  - **Mejor configuración a posteriori:** ETH +0,21 en 2024 (IC con 0), −0,31 en ene–feb 2025; BTC negativa.
  - **Capital:** ETH compatible con 50 USDT (riesgo del 1,0–1,5 %); BTC incompatible.
- **Consecuencia:** DEC-036 y DEC-037. Decisión de lanzamiento **NOT READY**.

## EXP-0009 — Misión 006: cribado de familias de futuros en DEV 2022-2023 — RESULTADO
- **Protocolo:** `docs/research/PREREGISTRATION_EXP-0009.md`, con adendas §6-§8 publicadas antes de
  cada ejecución.
- **Familias:** 14 familias de reglas (318 variantes) y LightGBM, en ETHUSDT y BTCUSDT; walk-forward
  trimestral por familia.
- **Pasan (p < 0,10, media > 0, ≥ 4/6 pliegues):**
  - ETH: H-018 (+70,8 pb);
  - BTC: H-018 (+44,0), H-023 (+51,7) y H-031 (+49,8).
- **No pasan:** el resto, incluido el modelo LightGBM (−16 a −22 pb).
- **Incidencias:**
  - la primera ejecución tuvo filas con OI = 0 que anulaban H-020; se conserva
    (`EXP-0009_dev_screen_run1_oi_zero_bug.json`) y se re-ejecutó con OI ≤ 0 como ausente;
  - las demás familias se reprodujeron idénticas.

## EXP-0010 — Misión 006: selección 2024-01-08 … 2025-12-31 — RESULTADO
- **Ninguna pasa** (Holm sobre 4): ETH H-018 −36,3 pb; BTC H-018 −43,1; BTC H-023 −71,0;
  BTC H-031 +12,0 (p = 0,33).
- **Descriptivas, no elegibles:** ETH H-023 +57,9 pb (p = 0,051) y ETH H-031 +68,7 pb (p = 0,12).
- **EXP-0010b, robustez de la variante después congelada** (dentro de muestra para la elección):
  - percentil frente a placebo del 96-98 %;
  - positiva con comisión × 2 y 5 pb de deslizamiento;
  - pico aislado frente a sus vecinas, cuya mediana es negativa.

## EXP-0012 — Misión 006: confirmación única de la mejor candidata en el holdout 2026 — RESULTADO
- **Prerregistro:** `docs/research/PREREGISTRATION_EXP-0012.md`. Estrategia congelada y publicada en
  `3dc326b` antes de descargar 2026.
- **2026-01-01 … 2026-12-01:** 98 operaciones, −42,8 pb, acierto 43,9 %, p = 0,775 →
  **NO CONFIRMADA**. H1 −29,4 pb; H2 −59,9 pb; siempre largo −40,3 pb.
- **EXP-0012d (diagnóstico post hoc):**
  - bruto −30,7 pb, costes 12,0 pb, funding ≈ 0;
  - largos −82 pb, cortos −12 pb;
  - familia: 12/18 variantes positivas en 2026;
  - correlación de rangos selección → 2026: −0,40.
- **Capital** (`M006_capital.json`): con 50 USDT, el riesgo hasta el stop de la orden mínima es
  ≈ 6 %; 0 % de señales operables; capital necesario ≈ 200 USDT (1,5 %).
- **Consecuencia:** DEC-041; observación prospectiva EXP-0013 (`PREREGISTRATION_EXP-0013.md`).

## M007 — Descubrimiento multiactivo — RESULTADO
- **Universo:** `M007_universe.json`, 30 perpetuos por volumen de 2021-12, incluidos los retirados.
- **Cribado DEV** (`M007_dev_screen.json`): pasa XS_PREMIUM (+6,69 pb/día, p 0,037, PBO 0,15). Las
  otras 13 familias no pasan.
- **Selección** (`M007_selection.json`): XS_PREMIUM −1,81 pb/día, PBO 0,60 → no pasa; nada que
  congelar.
- **Ronda 2** (`M007_r2.json`): ninguna pasa Holm. Mejor candidata XS_CARRY (+3,18, p 0,113,
  PBO 0,29, placebo percentil 1,0).
- **Confirmación** (`M007_confirmation.json`): XS_CARRY +3,45 pb/día, p 0,162 → **NO CONFIRMADA**.
  Por tramos: 2025 +11,3; 2026-H1 +1,8; 2026-H2 −10,7.
- **Capital** (`M007_capital.json`): mínimo técnico ≈ 281 USDT, recomendado ≈ 500. Un stop de
  15 × ATR anula el resultado.

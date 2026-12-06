# Programa de descubrimiento de estrategias de ORACLE (desde 2026-12-06)

**Objetivo:** encontrar una estrategia de contratos binarios CALL/PUT con **expectativa matemática positiva** bajo pagos y condiciones reales, que generalice a datos nuevos. No se declara ninguna estrategia rentable sin evidencia independiente (confirmación y prueba prospectiva).

Este documento fija las reglas del programa **antes** de explorar datos. Cambiarlas exige una decisión registrada en `docs/DECISIONS.md`.

## 1. Economía del contrato
Con pago neto r, acertar paga +r, fallar −1 y el empate se reembolsa (0) o se pierde (−1).

| Pago neto r | Acierto de equilibrio 1/(1+r) |
|---|---|
| 0,70 | 58,82 % |
| 0,75 | 57,14 % |
| 0,80 | 55,56 % |
| 0,85 | 54,05 % |
| 0,88 | 53,19 % |
| 0,90 | 52,63 % |
| 0,92 | 52,08 % |

- **Variable objetivo:** EV = p·r − (1−p), no el acierto aislado.
- **Pago primario de decisión:** 0,80. Se informan 0,60 … 0,92.
- **Caveat permanente:** el pago y la referencia de liquidación de Quotex son desconocidos.

## 2. Partición de datos (DEC-031)
| Uso | Datos | Regla |
|---|---|---|
| **Descubrimiento** | DEVELOPMENT 2022-01-01 … 2023-12-31 (BTCUSDT, ETHUSDT) | Toda la exploración, selección de variables, ajuste de parámetros y entrenamiento. Validación interna walk-forward purgada (§4) |
| **Cribado** | VALIDATION 2024 (sin la semana sandbox) + ADDITIONAL 2025-01-01 … 2025-02-18 | Una sola evaluación de una lista **prerregistrada y congelada** de candidatas. Parcialmente contaminado: los resultados de SR-01 en 2024 son conocidos. Por eso es un filtro y no una confirmación |
| **Confirmación** | Ventana protegida `CONFIRMATION_RESERVE_2025` [2025-02-19, 2026-01-01) | Solo para las candidatas que superen el cribado, prerregistradas y congeladas. Una evaluación, con Holm entre ellas. Velas de 1 min publicadas (contrato MA0) |
| **Prospectiva** | Desde el congelamiento de cada candidata | Puntos de control predeclarados |
| **Holdout 2026** | [2026-01-01, 2026-12-01) | Intacto. Solo con autorización explícita del usuario |

Nada de 2024 ni de la reserva se carga durante el descubrimiento: el código del laboratorio carga solo los meses del periodo pedido.

## 3. Contratos (DEC-033)
- **Primario: MA0.** Decisión al cierre de una vela de 1 min (`signal_ts`).
  - Entrada = apertura de la vela siguiente.
  - Liquidación = cierre de la vela que termina en `signal_ts + h`, con h ∈ {60, 300, 900} s.
  - Precios redondeados a 0,01; si son iguales, empate.
  - Se puede calcular con velas de 1 min en todos los periodos, incluidas la confirmación y la prospectiva.
- **Robustez obligatoria: L1** (DEC-027, latencia 1 s, referencias estrictas), donde haya velas de 1 s (descubrimiento y cribado). Una candidata cuya ventaja dependa de la latencia 0 no se acepta.
- **Selección:**
  - sin solapes por activo y horizonte, primero en llegar;
  - la frecuencia completa es secundaria (IC por bootstrap de días).
- **Variables:** solo las calculables con los campos de las velas de 1 min (OHLC, volumen base y cotizado, número de operaciones, volumen comprador tomador). Así lo descubierto se puede confirmar y vigilar en prospectiva sin velas de 1 s.

## 4. Validación interna en el descubrimiento
- **Walk-forward expansivo por trimestres:** se prueba en 2022T3 … 2023T4 (6 pliegues) y se entrena con todo lo anterior al pliegue, con **1 día de embargo**.
- **Toda selección se hace dentro del pliegue de entrenamiento:** parámetros de reglas, hiperparámetros, umbrales y calibración. Las métricas de descubrimiento son las de los pliegues de prueba concatenados (fuera de muestra, OOF).
- **Modelos:**
  - los umbrales se expresan sobre probabilidades **calibradas** con un tramo final del entrenamiento que el modelo no usó;
  - se opera solo si p̂ ≥ 1/(1+r) + δ.

## 5. Multiplicidad
- **Registro de ensayos:** cada configuración evaluada en el descubrimiento se anota en `experiments/results/EXP-0005_trials.jsonl`, incluidas las descartadas. El número de ensayos se informa siempre.
- **Cribado:**
  - lista cerrada de K candidatas;
  - p unilateral conservador (máx. de la binomial exacta y del p robusto por días);
  - Holm sobre K; criterios fijados en su prerregistro.
- **Confirmación:** Holm sobre las candidatas que lleguen; reglas tipo SR-01 (§5 de su protocolo).
- **Prohibido:** usar el cribado o la confirmación para elegir parámetros. Toda variante posterior es una candidata nueva que necesita datos nuevos.

## 6. Familias de estrategias y prioridad inicial
Priorizadas con las lecciones de SR-01 (`docs/research/LESSONS_SR01.md`) y la revisión de literatura:

| Familia | Mecanismo | Prioridad inicial |
|---|---|---|
| B. Reversión a la media | Sobrerreacción y provisión de liquidez (la evidencia de SR-01 muestra 52–54 % a 5–15 min) | Alta |
| M. Flujo tomador × precio × volumen | Desequilibrio comprador/vendedor; movimientos impulsados por flujo frente a los que no lo son | Alta |
| E. Régimen | La reversión mejora en volatilidad extrema (descriptivo en SR-01) | Alta |
| L. Estacionalidad intradía | Marcas de 5/15/60 min, horas UTC, horarios de financiación | Media |
| C. Rupturas y falsas rupturas | Fallo de una ruptura de rango → reversión | Media |
| D. Compresión → expansión | Rupturas tras baja volatilidad → continuación | Media |
| F. Velocidad y aceleración | Agotamiento (desaceleración) frente a impulso | Media |
| A. Momentum | Continuación; a 5 min perdió en SR-01 (≈ 49 %) | Baja como continuación; útil como contraria |
| Cruce BTC↔ETH | Adelanto y retardo; convergencia | Media |
| J/I/N. Aprendizaje automático y búsqueda de patrones | Combinación no lineal de las anteriores; meta-selección de señales | Alta (es la vía para concentrar la ventaja) |
| OTC | Sin datos contractuales verificables | Bloqueada |

## 7. Lo que no se hace
- Dinero real o distribución de señales.
- Martingala o aumento de la apuesta tras pérdidas.
- Mezclar OTC con mercado real.
- Información futura: todas las variables tienen pruebas de invariancia de prefijo y de mutación.

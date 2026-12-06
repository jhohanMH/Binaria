# Estrategias con ventaja confirmada en datos históricos independientes (EXP-0005 → EXP-0007)

**Estado (2026-12-06):** H-017 está en **VALIDADA_INTERNAMENTE → PENDIENTE_VALIDACION_PROSPECTIVA**.
- **Sí demostrado:** con precios de referencia de Binance spot y el contrato MA0, estas 3 candidatas superan el acierto de equilibrio de un pago neto de 0,80 en datos de 2025 **no usados** para seleccionarlas. Prerregistro y confirmación publicados antes de ver los datos.
- **No demostrado:**
  - rentabilidad en Quotex ni en ninguna plataforma, cuyo pago y precio de liquidación son desconocidos;
  - el comportamiento futuro, que exige la prueba prospectiva.

Las especificaciones exactas y congeladas están en `experiments/candidates/EXP-0006_candidates.json` (SHA-256 `5bb57415…`), y las variables en `src/oracle/lab/features.py`.

## 1. Reglas
Notación: la decisión se toma al cierre de la vela de 1 min t (`signal_ts`). σp = desviación típica de los 60 retornos logarítmicos de 1 min r_(t−64) … r_(t−5). Requisito común: 305 minutos consecutivos de datos de ambos activos.

### C13 — Reversión en la marca horaria (ETHUSDT, vencimiento 15 min)
- **Cuándo:** solo en decisiones a las HH:00 UTC.
- **Variable:** z15 = ln(C_t / C_(t−15)) / (σp·√15).
- **Dirección:**
  - **CALL** si z15 ≤ −2;
  - **PUT** si z15 ≥ +2;
  - abstención en otro caso.
- **Ejecución:** entrada en la apertura del minuto siguiente; vencimiento a 15 min; sin solapes.
- **Mecanismo:** coherente con la negociación algorítmica periódica en marcas horarias y de cuarto de hora (Kim y Hansen, 2026).

### C20 — Modelo LightGBM (BTCUSDT, vencimiento 15 min)
- **Modelo:** p̂ = P(sube a 15 min | x_t). LightGBM calibrado con regresión isotónica temporal y entrenado solo con 2022–2023.
- **Variables:** 92 variables causales (posición en el rango de 4 h, hora del día, régimen de volatilidad, reversión de 30–60 min…).
- **Dirección:**
  - **CALL** si p̂ ≥ 0,60;
  - **PUT** si p̂ ≤ 0,40;
  - abstención en otro caso.
- **Artefacto:** local (no se distribuye: licencia). Su SHA-256 y su huella de predicciones están en el prerregistro.

### C25 — Reversión de 5 min filtrada por meta-modelo (ETHUSDT, vencimiento 15 min)
- **Evento base:** z5 = ln(C_t/C_(t−5))/(σp·√5).
  - **CALL** si z5 ≤ −2;
  - **PUT** si z5 ≥ +2.
- **Filtro:** se toma el evento solo si el meta-modelo LightGBM calibrado estima P(la reversión gana) ≥ 0,57.

## 2. Resultados por periodo (contrato MA0, pago 0,80, empates reembolsados)
| Id | Periodo | Operaciones | Acierto | EV(0,80) [IC 95 % por días] |
|---|---|---|---|---|
| C13 | DEV 2022–23 (OOF) | 2795 | 58.2 % | +0.048 [+0.015, +0.081] |
| C13 | Cribado 2024 | 361 | 60.9 % | +0.097 [-0.001, +0.185] |
| C13 | **Confirmación 2025** | 271 | **62.7 %** | **+0.129 [+0.027, +0.231]** |
| C20 | DEV 2022–23 (OOF) | 5806 | 58.0 % | +0.044 [+0.022, +0.068] |
| C20 | Cribado 2024 | 493 | 62.7 % | +0.128 [+0.045, +0.209] |
| C20 | **Confirmación 2025** | 481 | **60.9 %** | **+0.096 [+0.021, +0.177]** |
| C25 | DEV 2022–23 (OOF) | 5612 | 57.6 % | +0.036 [+0.013, +0.059] |
| C25 | Cribado 2024 | 2415 | 58.0 % | +0.045 [+0.008, +0.081] |
| C25 | **Confirmación 2025** | 2380 | **57.8 %** | **+0.041 [+0.005, +0.078]** |

- **Confirmación (prerregistrada):** Holm sobre las 5 candidatas avanzadas = 0,0496 para las tres. Es significativa, pero en el límite.
- **Por mes en 2025:**
  - C25: acierto ≥ 54 % en los 11 meses;
  - C20: débil en junio y julio;
  - C13: débil en octubre y noviembre.

## 3. Economía (reserva 2025)
| Id | EV 0,70 | EV 0,75 | EV 0,80 | EV 0,85 | EV 0,90 | Pago de equilibrio observado | Operaciones/día |
|---|---|---|---|---|---|---|---|
| C13 | +0.066 | +0.098 | +0.129 | +0.161 | +0.192 | 0.594 | 1.5 |
| C20 | +0.036 | +0.066 | +0.096 | +0.127 | +0.157 | 0.642 | 2.6 |
| C25 | -0.017 | +0.012 | +0.041 | +0.070 | +0.099 | 0.729 | 7.5 |

- **Las tres juntas:** ≈ 11,6 operaciones/día; 3.132 operaciones, acierto 58,7 %, EV(0,80) ≈ +0,057 y EV(0,85) ≈ +0,086 por unidad apostada. Son unidades hipotéticas sobre precios de referencia, sin comisiones de plataforma.
- **Sin martingala:** importe fijo por operación, siempre.

## 4. Diagnósticos (no confirmatorios)
| Id | Acierto | Aleatorio con la misma proporción CALL (p99,9) | Placebo de 24 h | Con 60 s de retraso (EV 0,80) | Proporción CALL |
|---|---|---|---|---|---|
| C13 | 62.7 % | 59.0 % | 46.9 % | 61.6 % (+0.109) | 52 % |
| C20 | 60.9 % | 61.1 % | 52.4 % | 58.2 % (+0.048) | 14 % |
| C25 | 57.8 % | 52.8 % | 48.3 % | 56.5 % (+0.017) | 62 % |

- **C13 y C25:** su ventaja supera con claridad la deriva, el azar y el placebo, y resiste un retraso de 60 s.
- **C20:** opera PUT el 86 % de las veces. Su acierto queda al nivel del p99,9 de un aleatorio con la misma proporción sobre los mismos minutos, así que **parte de su ventaja puede venir de la tendencia de 2025**. Se mantiene en observación.

## 5. Antes de cualquier uso real (no autorizado en ORACLE)
1. **Prueba prospectiva** desde el congelamiento (2026-12-06T02:07Z), con puntos de control 2027-03-07 y 2027-06-07 (α = 0,025 por mirada).
2. **Verificar en la plataforma:**
   - pago neto real por activo y vencimiento;
   - precio de liquidación frente a Binance spot: con un acuerdo de signo a, el acierto observado ≈ 0,5 + (2a−1)(p−0,5);
   - latencia real de entrada.
3. **No se ejecuta dinero real ni se distribuyen señales.** OTC: sin datos verificables; no aplicable.

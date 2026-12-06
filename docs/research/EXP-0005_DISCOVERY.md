# EXP-0005 — Informe del descubrimiento (DEVELOPMENT 2022–2023)

**Alcance:** solo DEV. Todas las cifras de decisión son **fuera de muestra** (walk-forward trimestral 2022T3 … 2023T4, embargo de 1 día). Las tablas completas están en `experiments/results/EXP-0005_{describe,rules,models,meta}.json` y el registro de ensayos en `EXP-0005_trials.jsonl`.

**Esto es descubrimiento, no confirmación.** Lo que aquí se ve debe sobrevivir al cribado (2024) y a la confirmación en datos no usados (reserva 2025).

## 1. Mapa de la información (descriptivo, todo DEV)
- **Variables más informativas** (información mutua y deciles):
  - fracciones de recuperación y retroceso;
  - posición en el rango de 60 y 240 min;
  - desviación frente al VWAP de 60 min;
  - rupturas y falsas rupturas de rangos;
  - retornos de 30–60 min.
- **Forma de la relación:** reversión monótona. En el decil extremo de `vwap_dev60`, P(sube) es ≈ 0,56–0,57 frente a ≈ 0,43–0,45 en el opuesto, a 15 min.
- **Importancia en LightGBM:** posición en el rango de 4 h, hora del día (seno y coseno), fase de financiación, régimen de volatilidad a 30 días, día de la semana, correlación BTC/ETH.

## 2. Reglas por familia (selección walk-forward; 114 celdas familia × activo × horizonte)
| Familia | Activo | h | n | Acierto | EV(0,80) [IC 95 %] | L1 EV | Trimestres + | Holm(114) |
|---|---|---|---|---|---|---|---|---|
| HOUR_REV (marca horaria, contra el movimiento de 15 min) | BTC | 900 | 3.304 | 59,47 % | +0,070 [+0,042, +0,099] | +0,076 | 6/6 | < 0,001 |
| QUARTER_REV (marca de 15 min, contra el movimiento de 5 min) | BTC | 300 | 5.648 | 58,50 % | +0,053 [+0,028, +0,078] | +0,046 | 6/6 | 0,002 |
| VOL_SPIKE_REV (pico de volumen + movimiento) | BTC | 300 | 3.778 | 58,45 % | +0,052 [+0,025, +0,081] | +0,050 | 5/6 | 0,019 |
| QUARTER_REV | BTC | 900 | 3.097 | 58,68 % | +0,056 [+0,025, +0,086] | +0,060 | 4/6 | 0,026 |
| EXHAUST (agotamiento) | BTC | 900 | 3.073 | 58,77 % | +0,058 [+0,028, +0,088] | +0,064 | 3/6 | 0,019 |
| REV_Z (reversión de z) | BTC | 300 | 10.756 | 57,38 % | +0,033 [+0,015, +0,051] | +0,028 | 5/6 | 0,014 |
| REV_VWAP (θ = 5) | BTC | 900 | 18.423 | 57,10 % | +0,028 [+0,014, +0,041] | +0,026 | 4/6 | 0,001 |
| HOUR_REV | ETH | 900 | 2.795 | 58,22 % | +0,048 [+0,015, +0,081] | +0,051 | 5/6 | 0,25 |

- **Familias sin ventaja** (EV < 0 fuera de muestra en casi todas sus celdas): continuación (FLOW_CONT, BREAKOUT_CONT, IMPULSE_CONT, MOM_LONG), squeeze (break y fade), falsas rupturas, adelanto y retardo entre activos, rachas. El flujo tomador por sí solo (REV_FLOW) queda alrededor del equilibrio.
- **Lectura:**
  - El mecanismo dominante es la **reversión a 5–15 min**: es más fuerte en marcas de reloj (hora y cuartos) y tras picos de volumen, y más clara en BTC que en ETH.
  - Coincide con Kim y Hansen (2026) sobre los efectos de cuarto de hora.
  - Algunas familias (REV_VWAP, REV_Z en ETH) **se debilitan en 2023T3–T4**.

## 3. Modelos (logística, LightGBM, árbol de profundidad 3 y conjunto)
- **Calibración:** razonable. El decil superior de p̂ ≈ 0,57–0,58 tiene un acierto realizado de 0,555–0,566.
- **Con el τ predeclarado (0,56)** ninguna celda cumple la regla: el conjunto da 55,9–56,1 %, con un IC de EV que contiene 0.
- **Con τ elegido walk-forward:**
  - GBM y el conjunto: 56,6–58,8 % (p. ej., conjunto BTC 900 s, τ final 0,60: 58,75 %, EV +0,057 [+0,029, +0,086], 6/6 trimestres);
  - todos robustos con L1.
- **Árbol de profundidad 3:** su primera división es `pos240 ≤ 0,51 → sube`, es decir, reversión dentro del rango de 4 h.

## 4. Meta-etiquetado (qué reversiones tomar)
- Sobre los eventos REV_Z(θ = 2), un LightGBM calibrado eleva el acierto:
  - k = 15 a 900 s: de 56,8–57,0 % (todos los eventos) a 58,0–58,7 % (τ walk-forward);
  - k = 5 a 300 s en BTC: 57,1 %.

## 5. Multiplicidad y advertencias
- 738 celdas únicas evaluadas. La selección final usa **solo caminos walk-forward** y una regla mecánica.
- Las cifras de DEV están inevitablemente infladas por la selección, aunque cada camino sea fuera de muestra.
- El escenario de pago 0,80 es una hipótesis: el pago real y el precio de liquidación de cualquier plataforma pueden anular la ventaja. Con un acuerdo de signo a entre la referencia de la plataforma y Binance, el acierto observado ≈ 0,5 + (2a−1)(p−0,5).

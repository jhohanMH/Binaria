# ORACLE-SR-01 — Volatility-Normalized Shock & Recovery Reversal

**Hipótesis:** H-016 · **Versión de la regla:** 1.0.0 (`config/strategies/oracle_sr01.yaml`) · **Estado:** hipótesis de investigación, **no** una ventaja demostrada.
**Código:** `src/oracle/strategies/oracle_sr01.py` (señales), `src/oracle/simulation/` (precios, contratos, selección, métricas), `src/oracle/features/regime.py` (régimen), `experiments/exp_0004_oracle_sr01.py` (evaluación).

## 1. Hipótesis
Tras un movimiento adverso brusco de 5 minutos, medido en unidades de la volatilidad **anterior** al movimiento, que ya ha empezado a revertir (recuperación ≥ 35 % y última vela a favor), el precio a 60/300/900 s tiende a estar más cerca de la reversión que de la continuación. La reversión se apuesta mediante un contrato binario de dirección (CALL tras caída, PUT tras subida).

Hipótesis principal (prerregistrada): en BTCUSDT y en ETHUSDT por separado, con horizonte **300 s**, la tasa de acierto sin empates de SR-01 supera el equilibrio de un pago neto de 0,80 (p > 5/9 ≈ 55,56 %), con expectativa positiva. Los horizontes de 60 y 900 s son secundarios predefinidos. Los 6 contrastes (2 activos × 3 horizontes) se corrigen conjuntamente con Holm.

## 2. Fundamentación (y sus límites)
- La reversión a muy corto plazo tras movimientos extremos se ha documentado en varios mercados. Suele atribuirse a la provisión de liquidez (quien absorbe órdenes agresivas exige una compensación) o a la sobrerreacción. También existe evidencia de **continuación** intradía (momentum) en criptoactivos. Por eso la dirección no se presupone y se contrasta frente a un benchmark de momentum. Referencias verificadas: `docs/strategies/ORACLE-SR-01_LITERATURE.md`.
- Normalizar el shock por la volatilidad previa evita que el umbral dependa del nivel de precio o del régimen. Exigir recuperación parcial y una vela de confirmación intenta separar el agotamiento del movimiento de su continuación.
- **Explicaciones alternativas que el diseño contrasta:**
  1. *Rebote bid-ask* en precios de operación: sensibilidad con VWAP de 5 s.
  2. *Impresiones aisladas* que crean mínimos o máximos artificiales: variante de diagnóstico con extremos de los cierres de 1 s.
  3. *Anticipación de información* en la construcción de velas: pruebas de invariancia de prefijo.
  4. *Concentración* en unos pocos episodios: concentración temporal y exclusión de los 5 mejores días.
  5. *Selección* de muestras solapadas: política sin solapes y evaluación de frecuencia completa por separado.

## 3. Datos y temporalidad
- **Fuente:** velas spot de 1 s de Binance Vision (BTCUSDT, ETHUSDT), 2022-01-01 … 2025-02-18 (última fecha publicada en 1 s). Uso: investigación histórica personal, no comercial (`config/licenses.yaml`).
- **Velas de 1 min:** construidas **solo** desde velas de 1 s con operaciones. Sin relleno: un minuto sin operaciones no existe.
- Se excluyen la semana sandbox 2024-01-01..07, el holdout 2026, la cuarentena y la prueba prospectiva (cargas con propósito `research`).

## 4. Fórmulas (vela de 1 min *t* ya cerrada)
| Magnitud | Definición |
|---|---|
| Retorno | r_t = ln(C_t / C_{t−1}) |
| Volatilidad previa | σ_pre = std(r_{t−64}, …, r_{t−5}): 60 retornos, ddof = 1. Excluye las 5 velas del shock |
| Extremos del shock | L5 = min(L_{t−4..t}); H5 = max(H_{t−4..t}) |
| Intensidad | down_shock_z = ln(L5/C_{t−5}) / (σ_pre·√5); up_shock_z = ln(H5/C_{t−5}) / (σ_pre·√5) |
| Recuperación | recovery = (C_t − L5)/(C_{t−5} − L5) [si C_{t−5} > L5]; retracement = (H5 − C_t)/(H5 − C_{t−5}) [si H5 > C_{t−5}] |
| Validez | Las 66 velas t−65..t existen y son minutos consecutivos; σ_pre finita y > 0; magnitudes finitas |

## 5. Condiciones
- **CALL:** válido ∧ down_shock_z ≤ −2,0 ∧ recovery ≥ 0,35 ∧ C_t > C_{t−1}.
- **PUT:** válido ∧ up_shock_z ≥ 2,0 ∧ retracement ≥ 0,35 ∧ C_t < C_{t−1}.
- **ABSTAIN** en cualquier otro caso, incluidos datos insuficientes, denominadores nulos, valores no finitos o CALL y PUT a la vez. La abstención es la salida normal. No hay mínimo de operaciones.

## 6. Contrato simulado (DEC-027)

| Elemento | Definición |
|---|---|
| Señal | `signal_ts` = cierre de la vela t = ts_open_t + 60 s |
| Entrada | T_e = signal_ts + L, con L = 1 s (primaria); 0, 2 y 5 s como sensibilidad |
| Precio de entrada | Primera operación con ts ≥ T_e, si existe en [T_e, T_e + 5 s): apertura de la primera vela de 1 s con operaciones que empieza en [T_e, T_e+4] |
| Vencimiento | T_x = T_e + h, con h ∈ {60, **300**, 900} s |
| Precio de liquidación | Última operación con ts **<** T_x, si existe en [T_x − s_h, T_x), con s_h = 5/10/20 s. Referencia causal: no usa nada en T_x ni después |
| Igualdad | Precios redondeados a 0,01; iguales → TIE |
| Datos ausentes | Sin precio válido → NOT_EVALUABLE (nunca se rellena). Si la entrada no es posible, no hay contrato |
| Sensibilidad de referencia | VWAP de 5 s en entrada [T_e, T_e+5) y en liquidación [T_x−5, T_x) |

Son **precios de referencia de Binance spot**. No son precios ejecutables (no incluyen spread ni impacto) ni el precio contractual de Quotex ni de ninguna plataforma binaria.

## 7. Selección de operaciones
- Por activo y horizonte: como máximo un contrato activo (de T_e a T_x).
- Primero en llegar: se acepta un candidato si su entrada es posible y T_e ≥ vencimiento del último aceptado. Una entrada imposible no bloquea.
- Horizontes evaluados por separado. Las señales ambiguas producen abstención.
- Se registran instante, dirección y estado de cada decisión.
- **Evaluación secundaria:** todas las señales (frecuencia completa) con IC por bootstrap de días.

## 8. Pago y expectativa
- **Pagos netos de escenario:** 0,60 / 0,70 / 0,75 / **0,80** / 0,85 / 0,90. Son escenarios matemáticos; no se sabe qué ofrece Quotex ni si el pago es constante.
- **Fórmulas:** EV_reembolso = (W·r − L)/N; EV_empate-pérdida = (W·r − L − T)/N.
- **Pago de equilibrio** observado: L/W.

## 9. Régimen de volatilidad (solo análisis)
- Percentil de σ_pre frente a los valores **anteriores** de los últimos 30 días.
- Clases: LOW ≤ 20; NORMAL ≤ 80; HIGH ≤ 95; EXTREME > 95. UNKNOWN si hay menos del 50 % de cobertura.
- No filtra la versión primaria. Una versión con filtro sería una hipótesis nueva.

## 10. Limitaciones
- Una sola fuente (Binance spot) y dos activos muy correlacionados.
- Los precios de referencia no son ejecutables; el pago real es desconocido.
- La definición de shock mezcla un extremo intrabarra (mínimo) con una volatilidad de cierre a cierre. Bajo un browniano sin deriva, P(down_shock_z ≤ −2) = 2Φ(−2) ≈ 4,6 % por ventana, el doble del 2,3 % de una normal (principio de reflexión). No es un defecto, pero debe tenerse en cuenta al interpretar el umbral −2.
- Desde el 12-feb-2026 hay indicios de ráfagas de flujo en Binance alineadas con marcas de 5 min (contratos de 5 min de Polymarket; `ORACLE-SR-01_LITERATURE.md` §3). Es posterior a los datos históricos, pero afecta a la prueba prospectiva. Por eso se informa el desglose por fase del reloj.
- Las velas de 1 s no existen después del 2025-02-18. La prueba prospectiva tendrá que reconstruirlas desde aggTrades, cuya equivalencia exacta se demostró en EXP-0003b.
- El conocimiento previo del investigador (modelo entrenado hasta ~junio de 2026) no afecta a 2022–2025 de forma específica, pero no puede descartarse un conocimiento general de esos años.

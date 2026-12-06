# Lecciones de ORACLE-SR-01 (EXP-0004) para el programa de descubrimiento

**Fuente:** `experiments/results/EXP-0004.json`. Las cifras de VALIDATION 2024 ya son conocidas, así que **no** sirven para confirmar hipótesis derivadas de ellas: solo orientan la búsqueda, que se hace en DEVELOPMENT.

| # | Observación | Evidencia | Implicación para el programa |
|---|---|---|---|
| 1 | La reversión tras un shock existe pero es pequeña: acierto de 52–54 % a 5–15 min, estable entre periodos | DEV 53,4 % / VAL 51,9 % / ADD 53,2 % (BTC 300 s); ETH 900 s 53,6 % / 53,8 % / 53,2 % | La familia B tiene información real. Falta **concentrarla**: hace falta un subconjunto con p ≥ 0,556 |
| 2 | El filtro de recuperación + confirmación no aporta (BTC) o aporta poco (ETH) | Reversión simple 52,3 % frente a SR-01 51,9 % (BTC 300 s, VAL) | El componente informativo es el **shock**, no la recuperación. Investigar la intensidad del shock (relación dosis-respuesta en z) y su contexto |
| 3 | A 1 min no hay ventaja (≈ 50 %) | 49,8–51,2 % en todas las celdas | Prioridad baja para 60 s salvo variables de microestructura nuevas |
| 4 | El régimen de volatilidad EXTREME acierta más (54–56 %, n pequeño) | Desglose descriptivo de VAL | Coherente con Nagel (2012): la provisión de liquidez paga más en turbulencia. Condicionar por régimen (familia E) |
| 5 | Asimetría en BTC: CALL tras caída 53,0 % frente a PUT tras subida 50,6 % (300 s) | Desglose de VAL | Coherente con Corbet y Katsiampa (2020). Modelar la dirección por separado |
| 6 | La continuación (momentum de 5 min) pierde: 48,5–49,6 % | Benchmark de VAL | Es la otra cara de la reversión: la ventaja está en ir **contra** el movimiento de 5 min |
| 7 | Resultado robusto a latencia 0/1/2/5 s y a VWAP de 5 s | Diferencias de EV ≤ 0,011 | El contrato MA0 (latencia 0) es una aproximación razonable para el descubrimiento, siempre con L1 como control |
| 8 | Fase M15 en ETH a 900 s: 59,4 % (n = 318) | Desglose de VAL (posterior a los datos; muchas categorías) | Hipótesis débil de estacionalidad horaria (Kim y Hansen, 2026). Solo se evalúa en DEV y después en datos nuevos |
| 9 | Pago de equilibrio observado: 0,86–0,93 | VAL 300/900 s | Con pagos de 0,80, la tasa de acierto de la reversión "media" no basta: hay que seleccionar los mejores ≈ 5–20 % de los casos |

## Hipótesis de trabajo que se derivan (se exploran en DEVELOPMENT)
- **H-A (concentración por intensidad):** el acierto crece con |z| del movimiento de 5–15 min.
- **H-B (flujo):** los movimientos impulsados por flujo tomador desequilibrado y volumen anómalo revierten de forma distinta a los movimientos sin flujo. Kitron y Wengrowicz (2026) encuentran la reversión concentrada tras movimientos impulsados por flujo tomador.
- **H-C (régimen):** la reversión es más fuerte con volatilidad alta o extrema y en mercados sin tendencia (baja eficiencia direccional).
- **H-D (meta-selección):** un modelo que combine intensidad, flujo, régimen, estacionalidad y dirección puede elevar p̂ por encima de 0,556 en un subconjunto. Debe verificarse con probabilidades calibradas fuera de muestra.
- **H-E (horizonte):** 15 min ≥ 5 min ≫ 1 min.

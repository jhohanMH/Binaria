# EXP-0005 — Diseño del segundo experimento: aprendizaje automático sobre shocks (NO ejecutado, NO registrado)

**Estado:** diseño (Mission 001 §13). No se ha entrenado ningún modelo ni se han tocado datos para este experimento.

**Relación con SR-01:**
- SR-01 sigue siendo la estrategia primaria, una regla explícita sin aprendizaje automático. EXP-0005 no la sustituye.
- Su pregunta es otra: si un modelo con las mismas variables de shock, recuperación y régimen aporta capacidad predictiva **fuera de muestra** sobre la regla fija.
- El hash de este documento no forma parte del prerregistro de SR-01. Si se aprueba EXP-0005, tendrá un prerregistro propio y congelado antes de ejecutarse.

## 1. Preguntas
- **Q1 (principal).** Entre los candidatos de shock de SR-01 (|z| ≥ 2 con la misma definición), ¿mejora un clasificador la tasa de acierto sin empates o el EV de la selección, al decidir **si** tomar la señal (meta-etiquetado; López de Prado, 2018, cap. 3)? Se compara con SR-01 en los mismos instantes y con las mismas convenciones DEC-027.
- **Q2 (secundaria).** ¿Mejora un clasificador de dirección, aplicado a todos los minutos con |z| ≥ 1,5, frente a SR-01 y frente a los benchmarks (aleatorio, momentum 5 min, reversión simple)?
- **Q3 (exploratoria, sin inferencia).** ¿Qué variables explican la variación del acierto (importancias por permutación sobre un periodo de validación)?

## 2. Población, etiquetas y horizonte
- **Decisiones:** cierre de cada vela de 1 min válida (66 velas consecutivas construidas desde velas de 1 s), con el mismo `signal_ts` que SR-01.
- **Etiquetas:** contrato DEC-027 con latencia 1 s, referencias estrictas y precios redondeados a 0,01.
  - Q1: 1 si la dirección de reversión gana, 0 si pierde. Los empates se excluyen del entrenamiento y cuentan según las dos reglas en la evaluación.
  - Q2: CALL frente a PUT, con la misma exclusión de empates.
- **Horizonte primario:** 300 s; 60 y 900 s son secundarios. La selección sin solapes se aplica **después** de la predicción, igual que en SR-01.

## 3. Variables (todas causales: solo velas cerradas hasta t; se reutiliza `oracle.features`)
| Grupo | Variables |
|---|---|
| Shock | down_shock_z, up_shock_z, recovery_fraction, retracement_fraction, signo y tamaño de la vela de confirmación en unidades de σ_pre |
| Volatilidad y régimen | σ_pre, percentil causal a 30 días, volatilidad de Parkinson de 60 velas, cociente σ_5 / σ_pre |
| Actividad | n_trades y volumen de la ventana del shock frente a su media de 60 velas; proporción de segundos con operaciones |
| Trayectoria de 1 s | segundos desde el extremo del shock, número de nuevos extremos dentro de la ventana, extremo de cierres de 1 s frente al extremo intrabarra |
| Reloj | minuto de la hora, fase M5/M15, hora del día UTC y día de la semana, codificados de forma cíclica |
| Cruce de activos | shock z del otro activo (BTC↔ETH) en la misma vela cerrada |
| Historia | número de shocks en las 24 h previas y minutos desde el último shock |

**Excluidas:**
- cualquier dato posterior al cierre de la vela t;
- precios de entrada o de liquidación;
- variables construidas con estadísticos del conjunto completo (las normalizaciones son siempre causales o se ajustan solo con el tramo de entrenamiento).

## 4. Modelos (en orden de complejidad; se avanza solo si el anterior lo justifica)
1. **Regresión logística regularizada (L2)** con variables estandarizadas con el tramo de entrenamiento. Es la referencia obligatoria.
2. **Árboles con boosting.** LightGBM o XGBoost (licencias MIT y Apache-2.0; verificar antes de instalar) y un bosque aleatorio. Sin búsqueda extensa de hiperparámetros: rejilla pequeña predeclarada.
3. **HMM de dos o tres estados** sobre retornos y volatilidad de 1 min, ajustado solo con el tramo de entrenamiento. Se usa como **variable** de estado filtrado, nunca suavizado: el suavizado usa información futura.
4. **Modelos secuenciales** (LSTM, GRU, TCN, transformer) sobre la secuencia de 66 velas de 1 min o de 300 velas de 1 s. **Solo** si (2) supera a (1) fuera de muestra con significancia y hay al menos 10⁴ ejemplos de entrenamiento por clase. En caso contrario no se justifica la complejidad (regla 21 del encargo).
5. **Conjuntos** (media de probabilidades de 1 y 2) solo como variante predeclarada.

## 5. Validación
- **Walk-forward purgado** en DEVELOPMENT (2022–2023):
  - ventanas de entrenamiento expansivas y bloques de prueba trimestrales;
  - **purga** de ejemplos cuyo intervalo [signal_ts − 66 min, T_x] se solapa con el bloque de prueba;
  - **embargo** de 1 día tras cada bloque;
  - selección de modelo e hiperparámetros solo con esta validación interna.
- **Calibración:** isotónica o Platt, ajustada solo con el último tramo de entrenamiento. El umbral de decisión se fija desde el pago: tomar la señal si p̂ > 1/(1+r) + δ, con δ predeclarado.
- **Prueba confirmatoria: no puede usar 2024 ni 2025-01-01..02-18.** EXP-0004 habrá mostrado resultados de SR-01 en esos datos con las mismas variables, y cualquier diseño posterior queda contaminado. Opciones limpias, por orden:
  1. **2025-02-19 … 2025-12-31**, reconstruido desde aggTrades. Hoy no lo ha tocado ningún análisis. Solo es utilizable si EXP-0005 se congela y publica antes de cualquier análisis de ese tramo. Se propone reservarlo formalmente (decisión pendiente; ver §8).
  2. **Prueba prospectiva** desde la publicación del prerregistro de EXP-0005.
  - El holdout ciego de 2026 **no** se toca sin autorización explícita del usuario.
- **Métricas:**
  - acierto sin empates con IC de Wilson y bootstrap por días;
  - EV con pagos de 0,60 a 0,90 y reglas de empate;
  - log-loss y Brier, con diagrama de fiabilidad;
  - número de operaciones y caída máxima;
  - diferencia frente a SR-01 en los mismos instantes: prueba de McNemar sobre aciertos pareados y bootstrap por días de la diferencia de EV.
- **Corrección por multiplicidad:**
  - Holm sobre la familia predeclarada (modelos × activos × horizonte primario);
  - además, Reality Check / SPA (White, 2000; Hansen, 2005) sobre todos los modelos probados, **incluidos los descartados**, y PBO/CSCV (Bailey et al., 2017).
- **Controles negativos:**
  - etiquetas permutadas dentro de cada día (el acierto debe caer al azar);
  - variables desplazadas al futuro (debe detectarse la fuga);
  - placebo de 24 h.

## 6. Riesgos específicos
- **Tamaño de muestra.** Si SR-01 genera del orden de decenas de candidatos al día por activo, 2022–2023 da del orden de 10⁴ ejemplos. Basta para logística o boosting, pero no para redes profundas sin sobreajuste.
- **No estacionariedad.**
  - 2022 (bajista con colapsos) difiere de 2023–2024.
  - Desde 2026 hay ráfagas periódicas en marcas de 5 min (literatura, §3): un modelo entrenado antes de 2026 puede degradarse en el periodo prospectivo.
- **Fuga** por normalizaciones o selección de variables con todo el conjunto: todas se ajustan dentro de cada tramo de entrenamiento, con pruebas de invariancia de prefijo y de mutación como en SR-01.
- **Inflación de resultados** por probar muchas variantes: se registran **todas** las configuraciones probadas en `experiments/results/EXP-0005_trials.jsonl`.

## 7. Entregables previstos (cuando se apruebe)
- `src/oracle/models/` (logística, boosting, HMM-filtro) con pruebas de causalidad.
- `experiments/exp_0005_ml_shock.py`.
- `docs/PREREGISTRATION_EXP-0005.md` y una hipótesis H-017 registrada antes de la prueba confirmatoria.

## 8. Decisiones pendientes (del usuario o del comité)
- **DEC-031 (propuesta):** reservar 2025-02-19 … 2025-12-31 como periodo intacto para la confirmación de EXP-0005 o para una réplica adicional de SR-01. Requiere decidir su uso **antes** de analizarlo; no se puede usar para ambas cosas si una se diseña después de ver la otra.
- **Dependencias.** Antes de instalar paquetes de aprendizaje automático, revisar sus licencias y fijar versiones en `uv.lock`.

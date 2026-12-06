# Prerregistro M007 — Ronda 2 (desarrollo completo 2022-2025 y confirmación única)

**Publicado el 2026-12-07, antes de calcular la ronda 2 y antes de abrir ningún dato de
confirmación.**

## 1. Por qué una segunda ronda
- **Ronda 1** (`0d18a9a`, `24decfd`):
  - solo M7_XS_PREMIUM pasó DEV;
  - en selección dio −1,8 pb/día, con PBO 0,60;
  - por regla no se congeló nada.
- **Datos de confirmación intactos:** 2025-02-19 … 2026-12-01 de los activos distintos de BTC y
  ETH (verificado en `logs/holdout_access.jsonl`).
- **Objetivo:** el encargo pide no abandonar tras un resultado negativo y emitir una conclusión
  concreta. La forma honesta de usar esos datos una vez es elegir la candidata con TODA la historia
  de desarrollo y una regla fijada aquí, y confirmarla una sola vez.
- **Por qué la inferencia sigue siendo válida:** la elección de qué confirmar puede usar cualquier
  dato de desarrollo, siempre que la confirmación sea única, con datos no abiertos y esté
  prerregistrada.
- **Riesgo asumido:** si la candidata falla, esos datos quedan usados y solo queda la prueba
  prospectiva.

## 2. Desarrollo (`experiments/m007_screen.py --phase r2`)
- **Universo, costes, motor y familias:** los mismos 30 activos, los mismos costes y el mismo motor
  que la ronda 1, y las **mismas 14 familias y 126 variantes** de la adenda, sin cambios.
- **Walk-forward por familia:**
  - pliegues trimestrales 2022-07 … 2025-01 (11 pliegues);
  - entrenamiento creciente desde 2022-01-01, con 2 días de embargo;
  - la variante se elige por el mayor t de entrenamiento;
  - se cobra una rotación completa en cada cambio de variante.
- **Elegible:** media OOF > 0, **PBO ≤ 0,5** (CSCV sobre las variantes 2022-2025) y **≥ 6 de 11**
  pliegues positivos.
- **Pasa:** Holm < 0,05 entre las elegibles.
- **Principal y alternativa:**
  - principal: la de mayor t entre las que pasan;
  - alternativa: solo si también pasa y su PnL diario tiene correlación < 0,3 con la principal.
- **Si ninguna pasa:** la «mejor candidata» es la elegible de mayor t. Se congela y confirma, pero
  el resultado máximo posible es **PROMETEDORA** (B).
- **Si ninguna es elegible:** no se confirma nada. Se elige para observación prospectiva la de
  mayor t con media > 0 (resultado C).

## 3. Congelamiento y confirmación (`experiments/m007_confirm.py --freeze --source M007_r2.json`)
- **Variante congelada:** la del mayor t con todo lo anterior a 2025-01-29.
- **Huellas:** SHA-256 de todo el código que se ejecuta. Se publica antes de descargar la
  confirmación.
- **Confirmación única (`--confirm`):**
  - activos del universo salvo BTC y ETH;
  - 2025-02-19 … 2026-12-01, con calentamiento desde 2024-11-01;
  - mismos costes y deslizamiento ≥ ½ tick.
  - **CONFIRMADA** si media diaria neta > 0 y p < 0,05 (Holm si son dos).
  - Se informan aparte 2025, 2026-H1 y 2026-H2 (posterior al corte de conocimiento del modelo) y
    la referencia «largo en todo el universo».

## 4. Consecuencias fijadas de antemano
- **CONFIRMADA y pasó Holm en desarrollo:** VALIDADA (A).
  - Se pasa a la evaluación operativa controlada (paper/Demo), con el capital calculado.
- **CONFIRMADA siendo «mejor candidata»:** PROMETEDORA (B).
  - Paper/prospectiva antes de cualquier capital.
- **NO CONFIRMADA:** SIN VENTAJA DEMOSTRADA (C).
  - La candidata queda en observación prospectiva simulada.
- **En ningún caso** se habilita dinero real desde la investigación.

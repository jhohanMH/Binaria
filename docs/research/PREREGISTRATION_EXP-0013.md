# Prerregistro — EXP-0013 (Misión 006): observación prospectiva de la candidata H-023

**Escrito y publicado el 2026-12-06, antes de que exista ningún dato del periodo evaluado.**

## 1. Motivo
- EXP-0012 (holdout 2026) dio **NO CONFIRMADA**. El prerregistro EXP-0012 §5 fijó de antemano el
  paso siguiente: la candidata queda en observación prospectiva simulada y la investigación sigue
  con datos nuevos.
- Para ETHUSDT y BTCUSDT ya no quedan datos históricos limpios: 2022-2023 se usó para descubrir,
  2024-2025 para seleccionar y 2026 para confirmar.

## 2. Qué se observa
- **La estrategia congelada, sin ningún cambio:**
  - archivo `config/strategies/m006_frozen.json`, SHA-256
    `20946bf7d6dea1e8d4ae7d64df0798c8c5f9a4e740c2096eaddb4d4068fdc426`;
  - H-023 EFFICIENT_TREND ETHUSDT [L = 24, er = 0,4, h = 48], stop de 15 × ATR24;
  - costes `Costs()`: 0,05 % de comisión y 0,01 % de deslizamiento por lado, 0,03 % en stops, más
    el funding real.
- **Periodo:** decisiones desde **2026-12-08 00:00 UTC**.
  - El calentamiento de 48 h empieza en 2026-12-06 00:00 UTC, dentro de PROSPECTIVE_TEST.
  - La cuarentena EXCLUSION 2026-12-01…06 no se toca.

## 3. Cómo se evalúa
- **Puntos de control intermedios:** 2027-03-08, 2027-06-08 y 2027-09-08.
  - Solo descriptivos: número de operaciones, media neta y acierto.
  - No se decide nada y no se cambia ningún parámetro.
- **Evaluación final única: 2027-12-08**, con los datos hasta 2027-12-01.
  - Mismo código y criterio que EXP-0011/0012: `simulate` con el stop congelado y `summarize`, con
    bootstrap de bloques de 7 días del PnL diario.
  - **CONFIRMADA PROSPECTIVAMENTE** si la media neta por operación es > 0 y p < 0,05 (unilateral).
  - En otro caso, **NO CONFIRMADA**.
- **Datos:**
  - para el veredicto, velas y funding de la API oficial de Binance o de Binance Vision, solo para
    investigación;
  - el panel móvil es solo un visor y no cuenta para el veredicto.
- **Potencia declarada:**
  - con ≈ 100 operaciones al año y ≈ 5 % de desviación por operación, la prueba detecta con un 80 %
    de potencia ventajas de ≳ 120 pb por operación;
  - una ventaja como la de la selección (+58 pb) tiene ≈ 30 % de probabilidad de salir significativa
    en un año.
  - Un NO CONFIRMADA no demostraría que la ventaja sea nula; un CONFIRMADA sí sería evidencia limpia.

## 4. Consecuencias fijadas de antemano
- **CONFIRMADA:**
  - re-derivar con datos que permitan operar (DEC-039);
  - probar en Demo con el motor (DEC-037);
  - revisar el capital: con 50 USDT la regla de riesgo impide operarla (M006_capital.json).
- **NO CONFIRMADA:** se archiva la candidata.
- **En ningún caso** se habilita dinero real a partir de este experimento solo.

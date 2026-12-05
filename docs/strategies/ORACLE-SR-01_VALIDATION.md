# ORACLE-SR-01 — Protocolo de validación

Se aplica tal cual a EXP-0004. Las reglas de decisión están congeladas en `docs/PREREGISTRATION_ORACLE_SR01.md`.

## 1. Periodos (por instante de señal, UTC)
| Periodo | Rango | Papel |
|---|---|---|
| DEVELOPMENT | 2022-01-01 … 2023-12-31 | Descriptivo y de consistencia. **La regla no se ajusta** (los parámetros vienen fijados de antemano) |
| VALIDATION | 2024-01-01 … 2024-12-31, sin la semana sandbox 2024-01-01..07 | **Confirmatorio** (familia de Holm) |
| ADDITIONAL | 2025-01-01 … 2025-02-18 | Réplica histórica adicional |
| PROSPECTIVE | desde 2026-12-06T00:00Z (publicado antes) | Prospectivo; se evaluará en puntos de control (§6) |

- No se usan el holdout histórico 2026, la ventana de exclusión ni la semana sandbox.
- La regla es fija, así que el walk-forward se reduce a evaluar periodos sucesivos sin reajuste. La estabilidad se mide por trimestres y dejando fuera un mes cada vez.
- Purga y embargo: con la selección sin solapes, las operaciones de un mismo activo y horizonte no se solapan. Entre periodos solo podría solaparse una operación de frontera, asignada por su instante de señal.
- **Semana sandbox:** las señales con instante en [2024-01-01, 2024-01-08) no pertenecen a ningún periodo. Además, el script aborta si una carga de investigación contiene datos de esa semana.
- **Recuento de días:** la vela de las 23:59 genera su señal a las 00:00 del día siguiente, que cuenta como día de esa señal.
- Toda variante motivada por estos resultados es un experimento NUEVO: se evalúa solo en datos que no la motivaron (en la práctica, el periodo prospectivo).

## 2. Contrastes
- **Familia confirmatoria (m = 6):**
  - SR-01 × {BTCUSDT, ETHUSDT} × {60, 300, 900} s, en VALIDATION;
  - latencia 1 s, referencias estrictas (DEC-027), selección sin solapes, pago 0,80, empates reembolsados;
  - prueba binomial **exacta unilateral** sobre operaciones no empatadas, H0: p ≤ 5/9;
  - como la binomial supone independencia, también un p unilateral de Wald con error típico **robusto por conglomerados de día** (CR1);
  - p de decisión de cada celda = **máx(p exacto, p por conglomerados)**;
  - corrección de **Holm** sobre esos p, con α = 0,05. Se informa también Holm sobre los p exactos solos, sin efecto en la decisión.
- **Primarios:** las dos celdas de 300 s. Secundarios: 60 y 900 s.
- **Intervalos:** EV con bootstrap por **días** (2.000 réplicas, semilla 20261205), con empates reembolsados y como pérdida; tasa de acierto con Wilson y bootstrap por días.
  - Se calculan en todas las celdas de SR-01: latencias 0/1/2/5 s, VWAP de 5 s y frecuencia completa.
  - Los benchmarks llevan estimaciones puntuales.
  - En la frecuencia completa, los p binomiales no son válidos (operaciones solapadas) y se marcan como tales.
- **Potencia:** se informa el menor acierto detectable (80 % de potencia, α/6) para el n observado.

## 3. Sensibilidades obligatorias (DEC-024, adaptadas)
- **Latencia:** 0, 1, 2 y 5 s. La latencia de 0,5 s de DEC-024 no es representable con velas de 1 s y queda **fuera de esta evaluación** (limitación declarada).
- **Referencia:** estricta (primaria) y VWAP de 5 s. La mediana de 1 s de DEC-024 no se puede reconstruir desde velas de 1 s (limitación declarada).
- **Pago neto:** 0,60 … 0,90. **Empates:** reembolso o pérdida.

## 4. Comparaciones (mismas convenciones de entrada, liquidación y selección)
- **B1 dirección aleatoria:** mismas operaciones que SR-01; dirección CALL con la probabilidad observada en SR-01; 1.000 réplicas.
- **B2 momentum de 5 min:** C_t frente a C_{t−5} en todas las velas válidas.
- **B3 reversión simple:** el mismo shock (|z| ≥ 2) sin recuperación ni confirmación.
- **Placebo P1:** direcciones de SR-01 aplicadas al resultado del mismo instante 24 h después.
- **Diagnóstico de robustez:** mínimo y máximo del shock tomados de los cierres de 1 s (atenúa impresiones aisladas).
- **Régimen:** resultados por LOW / NORMAL / HIGH / EXTREME / UNKNOWN.
- **Dirección y fase del reloj (descriptivo, motivado por la literatura):**
  - por dirección: CALL / PUT;
  - por fase de la señal: M15 = múltiplo de 900 s; M5 = múltiplo de 300 s que no lo es de 900 s; OTHER.
  - No forman parte de la familia confirmatoria.
- **Concentración:** unidades netas de los 5 mejores días, EV sin ellos, EV dejando fuera cada mes y EV por trimestre.
- **Trayectoria:** movimiento firmado del cierre de señal a la entrada y de la entrada al vencimiento (pb).

## 5. Reglas de decisión (por celda activo × horizonte; las de 300 s son las primarias)
**SUPPORTED** si se cumplen TODAS:
1. p de Holm < 0,05 en VALIDATION, calculado sobre el p de decisión, máx(binomial exacta, robusto por conglomerados de día);
2. límite inferior del IC 95 % (bootstrap por días) de EV(0,80, reembolso) > 0 en VALIDATION;
3. EV(0,80) > 0 en DEVELOPMENT;
4. EV(0,80) > 0 en ADDITIONAL;
5. EV(0,80) > 0 en VALIDATION con latencias 0, 1, 2 y 5 s;
6. EV(0,80) > 0 en VALIDATION con VWAP de 5 s;
7. acierto de SR-01 > percentil 97,5 del benchmark aleatorio (VALIDATION);
8. acierto de SR-01 > acierto de la reversión simple (VALIDATION).

**REFUTED** si el límite superior del IC 95 % de EV(0,80) en VALIDATION < 0.
Un criterio sin dato (p. ej., sin operaciones no empatadas) cuenta como **no cumplido**.
La garantía de error familiar la da el criterio 1. Los demás solo pueden reducir los falsos positivos, porque SUPPORTED exige todos.
**INCONCLUSIVE** en cualquier otro caso.

Consecuencias en el registro de hipótesis (H-016):
- SUPPORTED en alguna celda primaria → VALIDADA_INTERNAMENTE y PENDIENTE_VALIDACION_PROSPECTIVA. **No** autoriza nada más.
- REFUTED en ambas celdas primarias → RECHAZADA.
- En otro caso, sigue EN_INVESTIGACION con el resultado documentado.

## 6. Prueba prospectiva (plan congelado)
- **Datos:** desde 2026-12-06T00:00Z, reconstruidos desde aggTrades diarios de Binance Vision (equivalencia segundo a segundo verificada, EXP-0003b), con la misma regla y el mismo código congelado.
- **Puntos de control:** 2027-03-06 y 2027-06-06, con α = 0,025 cada uno (Bonferroni sobre dos miradas).
- **Mismas reglas de la §5,** aplicadas a la celda primaria.
- **Licencia:** el uso de esos archivos para evaluar predicciones ya congeladas se considera investigación histórica (HISTORICAL_RESEARCH). No hay operativa ni distribución de señales.

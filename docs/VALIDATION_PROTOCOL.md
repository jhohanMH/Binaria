# Protocolo de validación

Estado: los elementos marcados **[vigente]** ya están implementados; los **[Fase 4]** son compromisos de diseño.

## 1. Datos reservados [vigente]
- Holdout REAL `[2026-01-01, 2026-12-01)`, fijado el 2026-12-05 sin haber analizado datos (DEC-006).
- Carga bloqueada por defecto; los accesos autorizados quedan registrados y se informan en cualquier resultado final.
- OTC: sin holdout ⇒ sin investigación.

## 2. Particiones cronológicas [Fase 4]
- Desarrollo ≤ 2025-12-31, dividido cronológicamente (punto de partida 60/20/20 dentro del desarrollo, ajustado a regímenes).
- Walk-forward con reentrenamiento periódico.
- **Purga y embargo:** cada etiqueta trae `[label_start, label_end]`; se excluyen del entrenamiento las observaciones cuyo intervalo se solapa con el de prueba, más un embargo de al menos un horizonte.
- Nunca partición aleatoria simple.

## 3. Etiquetas [vigente]
- Contrato explícito: selección de precio, redondeo, antigüedad máxima, latencia.
- `NOT_EVALUABLE` nunca se rellena ni se descarta en silencio.
- Resolución declarada; `APPROXIMATE_BAR` no valida 60 s.

## 4. Métricas obligatorias [Fase 3–4]
Acierto, nº de operaciones, cobertura, expectativa neta con su intervalo, Brier, log loss, ECE y diagramas de fiabilidad, precisión/recall, drawdown de la secuencia, profit factor, ROI; desglose por activo, horizonte, régimen, franja horaria y nivel de pago.

## 5. Controles de sobreajuste [Fase 4]
Holm-Bonferroni/FDR sobre el total de pruebas registradas; bootstrap por bloques; Probability of Backtest Overfitting; Deflated Sharpe Ratio cuando aplique; análisis de sensibilidad y estabilidad temporal.

## 6. Puertas de aprobación
1. EV neta > 0 con **límite inferior** del intervalo > 0 (no basta el valor puntual).
2. Calibración adecuada (ECE y fiabilidad por tramos).
3. Calidad de datos sin FAIL y etiquetas `EXACT_TICK` para el horizonte evaluado.
4. Pruebas de fuga superadas.
5. Consistencia en periodos no usados para entrenar y en el holdout (un único acceso).
6. Robustez ante cambios razonables de parámetros.
7. Tamaño muestral suficiente según potencia (`oracle sample-size`), corregido por dependencia.
8. Evidencia prospectiva (paper trading) antes de cualquier otra consideración.

## 7. Pruebas de software [vigente]
`uv run pytest` (sin red) y `uv run pytest -m network` (descarga real). Cubren fugas (propiedad `test_no_lookahead`), alineación temporal, etiquetas, duplicados, huecos, empates, pago variable, separación OTC/REAL, inmutabilidad y versionado de datos, y la integridad del registro de hipótesis. **Las pruebas unitarias no son validación predictiva.**

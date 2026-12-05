# Protocolo de validación

**Versión:** 1.1 (2026-12-05, post-auditoría) · v1.0 en `docs/history/v1.0/VALIDATION_PROTOCOL.md`.
**[vigente]** = implementado y probado · **[Fase 4]** = compromiso de diseño.

**Cambios respecto a v1.0:**
- §1 ventanas protegidas múltiples y regla prospectiva;
- §3 puerta de sensibilidad de etiquetas;
- §6 potencia con DEFF y segmentación;
- §7 prohibición de excluir datos por marcas de calidad.

## 1. Conjuntos protegidos [vigente]

| Ventana | Tipo | Rango (UTC) | Uso permitido |
|---|---|---|---|
| METHODOLOGY_SANDBOX_2024W01 | Sandbox | [2024-01-01, 2024-01-08) | Solo experimentos de método; excluida de la evaluación de hipótesis |
| HISTORICAL_BLIND_HOLDOUT | Holdout histórico ciego | [2026-01-01, 2026-12-01) | Una única evaluación final; acceso nominal y registrado. **No es prospectivo** |
| EXCLUSION_2026_12_01_TO_06 | Cuarentena | [2026-12-01, 2026-12-06) | Ninguno |
| PROSPECTIVE_TEST | Prospectiva | [2026-12-06, abierta) | Evaluación en puntos de control predeclarados |

- **Desarrollo:** solo datos < 2026-01-01 y fuera del sandbox.
- **Regla prospectiva:** para cada hipótesis o modelo, solo cuenta como prospectivo el tramo posterior a su propio registro o congelamiento (fecha del commit). Los puntos de control y el tamaño muestral se fijan al registrar la hipótesis.
- **Ingesta:** descargar datos de ventanas protegidas exige autorización nominal; el informe de calidad queda sellado.
- **Informe del holdout:** resultados por separado de enero–junio (posible conocimiento previo del investigador) y julio–noviembre de 2026 (AUD-0001 §5).
- **Accesos:** a partir del segundo acceso, el holdout queda registrado como `NO_LONGER_BLIND`.

## 2. Particiones cronológicas [Fase 4]
Sin cambios: walk-forward, purga con `[label_start, label_end]`, embargo ≥ 1 horizonte y nunca una partición aleatoria.

## 3. Etiquetas [vigente + nueva puerta]
- Contrato explícito; `NOT_EVALUABLE` nunca se rellena; resolución declarada.
- **Puerta de sensibilidad (DEC-024):** cada resultado se recalcula con latencias {0,5; 1; 2; 5} s y con las referencias último negociado, mediana de 1 s y VWAP de 5 s. Se rechaza si el límite inferior del intervalo de EV ≤ 0 en cualquiera de ellas.
- Las etiquetas de un proveedor representan **su** referencia y no la liquidación de una plataforma OTC.

## 4. Métricas obligatorias [Fase 3–4]
Sin cambios respecto a v1.0.

## 5. Controles de sobreajuste [Fase 4]
- Holm-Bonferroni/FDR sobre **todas** las pruebas registradas (cada combinación hipótesis × activo × horizonte cuenta como una).
- Bootstrap por bloques (bloque ≥ horizonte; EXP-0001-v2 usa bloques de 60 decisiones).
- PBO y DSR cuando apliquen.

## 6. Potencia y tamaño muestral [vigente: `oracle.stats.power`]
- Prueba binomial exacta unilateral; se usa el **n estable**.
- n_operaciones = n_independiente × DEFF / (1 − p_empate). DEFF de solapamiento con la fórmula (2/π)·asin(f), contrastada empíricamente (EXP-0002). La autocorrelación no solapada se estima solo dentro de los pliegues de entrenamiento.
- Referencia (pago 0,80, δ = 0,02, potencia 0,8): 3.883 independientes con m = 1; 10.593 con m = 100; 10.436 por segmento con m = 90 (2 activos × 3 horizontes × 15 hipótesis).
- Ninguna hipótesis se acepta si el n efectivo es inferior al requerido para su m.

## 7. Datos [vigente]
- Las marcas de calidad (`abnormal_jumps`, `outlier_prints`) **no** excluyen datos (DEC-022).
- No se mezclan resoluciones del proveedor (DEC-023).

## 8. Puertas de aprobación
Las de v1.0, más:
- 9. Supera la puerta de sensibilidad de etiquetas (§3).
- 10. n efectivo ≥ n requerido (§6).
- 11. Licencia de los datos compatible con el uso (`LicenseRegistry`).

## 9. Pruebas de software [vigente]
- `uv run pytest`: 120 pruebas sin red.
- `uv run pytest -m network`: 1 prueba con red.
- **Las pruebas unitarias no son validación predictiva.**

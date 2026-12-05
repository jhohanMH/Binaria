# ORACLE-SR-01 — Auditoría adversarial previa al congelamiento

**Fecha:** 2026-12-05.
**Auditor:** subagente independiente D, de solo lectura. No modificó archivos; trabajó solo con comprobaciones sobre datos sintéticos.
**Alcance:**
- estrategia (`src/oracle/strategies/oracle_sr01.py`);
- motor de simulación (`src/oracle/simulation/`);
- régimen;
- etiquetas;
- script de EXP-0004 y su configuración;
- pruebas;
- documentos de estrategia, validación y prerregistro.

No se ejecutó la estrategia sobre datos históricos: no hay ningún resultado de SR-01 a la vista.

**Conclusión del auditor:** ningún error CRÍTICO ni ALTO. Las fórmulas, la temporalidad, la selección y la lógica confirmatoria coinciden con la especificación.

## Hallazgos y resolución (todas antes del congelamiento)
| # | Severidad | Hallazgo | Resolución |
|---|---|---|---|
| 1 | MEDIO | La binomial exacta supone operaciones independientes; con dependencia dentro del día, los p de Holm serían anticonservadores | `cluster_robust_pvalue`: p de Wald con error típico robusto por conglomerados de día (CR1). **p de decisión = máx(exacto, conglomerados)** y Holm sobre esos p. Se documenta en VALIDATION §2/§5 y en el prerregistro §3. Pruebas: `test_cluster_robust_pvalue` y `test_refuted_and_holm_uses_conservative_p` |
| 2 | MEDIO | El prerregistro §4 prometía métricas que el script no calculaba | El bootstrap por días se extiende a todas las celdas de SR-01 (latencias 0/1/2/5 s y VWAP de 5 s). Se añaden el IC de EV con empate como pérdida y la caída máxima con ambas reglas de empate. El §4 se reescribe celda a celda según lo que el script calcula realmente |
| 3 | MEDIO | Faltaban pruebas de regresión de `load_asset`, `period_labels`, `confirmatory` y de las sensibilidades | `tests/test_sr01_audit_regressions.py` (19 pruebas): equivalencia de `load_asset` partido por meses frente al cálculo de una vez (frontera de mes y hora siguiente), rechazo de filas del sandbox, etiquetas de periodo, validación de insumos, correspondencia criterio a criterio → veredicto y valores ausentes |
| 4 | BAJO | `confirmatory` lanzaba `TypeError` si `win_rate_nontie` era None | Funciones auxiliares `_num` y `_ev`: un criterio sin dato cuenta como no cumplido (prueba con `wr=None`) |
| 5 | BAJO | En polars NaN es mayor que cualquier número: un C_t NaN podía producir un CALL | `valid` exige la finitud de C_t, C_{t−1}, C_{t−5}, L5 y H5; recovery y retracement deben ser finitos (`test_nan_prices_never_produce_a_signal`) |
| 6 | BAJO | VWAP por diferencia de sumas acumuladas del mes: pérdida de precisión y dependencia de la partición | VWAP por suma directa de cada ventana: a lo sumo w velas de 1 s en w segundos (`test_vwap_is_exact_and_partition_independent`) |
| 7 | BAJO | Sin defensa en profundidad: etiquetas del sandbox y cobertura de los insumos | `period_labels` deja la semana sandbox sin periodo; `load_asset` aborta si llegan filas del sandbox; `check_inputs` exige los activos esperados, 38 meses contiguos y ningún FAIL |
| 8a | INFO | El percentil de régimen incluía σ_pre de ventanas no válidas | La referencia del régimen usa solo ventanas válidas |
| 8b | INFO | Las celdas de frecuencia completa publicaban p binomiales con operaciones solapadas | Se añade una nota en la propia celda: p no válidos, usar el bootstrap por días |
| 8c | INFO | El script fija el reembolso y la frecuencia completa sin leer el YAML | El script aborta si `primary_tie_rule` ≠ REFUND o si `secondary_full_frequency` es falso |
| 8d | INFO | BTC y ETH usan las mismas semillas (remuestreos emparejados) | Se mantiene: no introduce sesgo y se documenta aquí |
| 8e | INFO | La vela de las 23:59 da señal a las 00:00 del día siguiente | Documentado en VALIDATION §1 |

## Verificado como correcto por el auditor
- **σ_pre:** índices exactos y error relativo de 4e-16.
- **Señales:** 0 discrepancias frente a una implementación ingenua en 60.000 velas con 120 huecos aleatorios.
- **Velas de 1 min:** sin relleno ni datos posteriores al cierre.
- **SecondPrices:** 0 discrepancias frente a fuerza bruta.
- **`load_asset`:** idéntico al cálculo de una sola vez; sin datos del sandbox.
- **Causalidad:** alterar los datos posteriores a X no cambia señales, resultados ni selección anteriores a X.
- **Selección:** correcta.
- **Estadística:**
  - p exacto idéntico a `binomtest`;
  - Holm idéntico a una implementación de referencia en 1.000 casos aleatorios;
  - tamaño y potencia del MDE correctos;
  - fórmulas de EV y bootstrap correctas;
  - placebo de 24 h y benchmark aleatorio correctos;
  - régimen estrictamente causal;
  - correspondencia criterio → veredicto conforme a §5.
- **Determinismo:** correcto.

## Estado tras las correcciones
- Pruebas: 179 pasan.
- `ruff check` y `ruff format --check` sin incidencias en todo el repositorio.
- `mypy --strict` sin incidencias en el paquete, las pruebas y los scripts de EXP-0004.

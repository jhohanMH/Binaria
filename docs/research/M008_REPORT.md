# Misión 008 — Informe final

**Fecha:** 2026-12-07 · **Conclusión (encargo §XIV): C — SIN VENTAJA DEMOSTRADA.**

La cobertura spot–perpetuo pasiva fue la única estrategia que superó el desarrollo con Holm
(+0,81 pb/día, t 7,0). En su confirmación única, sobre 20 activos nunca abiertos, dio −0,065 pb/día
(p 0,768). La prima de financiación que pagaban los grandes en 2022-2025 casi no existió en esos
activos en 2025-2026. No se recomienda ningún depósito.

**Dinero real:** deshabilitado; ninguna orden ni transferencia.

## 1. Lo que se hizo, en orden y publicado antes de cada paso

| Paso | Commit | Evidencia |
|---|---|---|
| Fuentes y licencias | e800b8b | `M008_DATA_SOURCES.md` |
| Universo nuevo por regla (antes de ver rendimientos) | 942039e | `M008_universe.json`, 0 accesos previos en ventanas protegidas |
| Prerregistro (H-020, 3 familias, 31 variantes) | 942039e | `PREREGISTRATION_M008.md` |
| Corrección previa a resultados (`spot_panel` con datos reales) y control de base | 69a77c5 | `M008_basis_quality.json` |
| Desarrollo, ejecución única | 04a001d | `M008_dev.json` |
| Spot diario para el mes sin archivo mensual, antes de congelar | 404b51c | `m008_data.py` |
| Congelamiento | 229b103 | `config/strategies/m008_frozen.json` |
| Confirmación única | 7e4980f | `M008_confirmation.json` |

- **Incidencias de ejecución,** ninguna con datos de evaluación:
  - la ingesta de confirmación en serie tardaba ~3 h; se detuvo y se repitió en 4 procesos, con el
    mismo motivo y las mismas ventanas;
  - una ejecución de `--phase confirm` se abortó por un error de red al listar archivos.
  - En ambos casos hubo **0 cargas de investigación** de esos activos antes de la ejecución válida
    (`logs/holdout_access.jsonl`).

## 2. Mecanismo e implementación (H-020)
- **Operación económica:** LARGO spot sin apalancamiento y CORTO del perpetuo del mismo activo a 1×
  con margen aislado, por la misma cantidad. Se cobra el funding que pagan los largos apalancados.
- **No es arbitraje libre de riesgo:** quedan la base, el funding negativo, la liquidación del corto
  y la contraparte.
- **Código:**
  - `src/oracle/futures/carry.py`: panel cubierto, comisiones por pata, filtro de base ±5 %,
    máquina de estados y diagnóstico de subida de la pata corta;
  - `multi.py`: comisión por columna;
  - ingesta spot mensual en `ingestion/pipeline.py`;
  - pruebas en `tests/test_carry.py` y `tests/test_m008_data.py`.
- **Costes:** spot 0,10 % por lado, perpetuo 0,05 %, deslizamiento máx(1 pb, ½ tick), funding real y
  banda de reequilibrio del 25 %.

## 3. Comparación cuantitativa de candidatas (desarrollo 2022-07…2025-01, 11 pliegues)

| Familia | Variantes | pb/día OOS | t | Pliegues + | PBO | Resultado |
|---|---|---|---|---|---|---|
| M8_ALWAYS_HEDGED (pasiva) | 1 | **+0,81** | 7,02 | 9/11 | — | **Pasa Holm → congelada** |
| M8_HEDGED_CARRY (funding alto) | 18 | −0,22 | −1,92 | 2/11 | 0,00 | No elegible |
| M8_PREMIUM_CONV (prima) | 12 | −0,36 | −4,77 | 0/11 | 0,00 | No elegible |

- **Por qué fallan las de selección:** el ranking entre pares rota a diario. Comisiones −47 % frente a
  funding +15 % en la variante H=72, K=6.
- **Pasiva, 2022-01…2025-02:**
  - funding +7,96 %, precio −0,35 %, comisiones −1,46 %;
  - ≈ 2,95 %/año, volatilidad 0,67 %, máxima caída 1,19 %;
  - con comisiones ×2, +0,46 pb/día.
- **Dependencia del régimen:** pliegues negativos en 2022-Q3 (−0,28) y 2022-Q4 (−0,83, FTX). El mejor,
  2024-Q1 (+3,03 pb/día).
- **DSR = 0, no informativo aquí:** la dispersión de los 31 ensayos se debe a costes deterministas,
  no a ruido.
- **Placebo:** no aplica a la pasiva, que no selecciona.

## 4. Confirmación única (2025-02-19…2026-12-01, 650 días, 20 activos nuevos)

| Tramo | pb/día | p |
|---|---|---|
| Completo | **−0,065** (IC95 −0,23…+0,11) | **0,768 → NO CONFIRMADA** |
| 2025 | −0,04 | — |
| 2026-H1 | −0,42 | — |
| 2026-H2 | +0,29 | — |
| Comisiones ×1,5 / ×2 | −0,10 / −0,14 | — |

- **Descomposición:** funding +0,23 % en todo el periodo, comisiones −0,58 % y base −0,07 %.
- **Riesgo de la pata corta:** una subió +112 % con la cobertura abierta (3 tramos por encima de +80 %).
- **Ahora (2026-12-07 01:37 UTC, conector de solo lectura):** funding medio de los 20 pares
  −0,0051 % por 8 h, ≈ −2,9 %/año sobre el capital. Hoy la cobertura paga en lugar de cobrar.

## 5. Capital (`M008_capital.json`; filtros de producción; 1×)

| Capital | Coberturas | Nocional por pata | Margen del corto | Ida y vuelta | Riesgo de cola por cobertura* |
|---|---|---|---|---|---|
| 50 | 3 | 7,58 | 22,7 | 0,08 | 3,6 % |
| 100 | 7 | 6,49 | 45,4 | 0,15 | 1,6 % |
| 150 | 11 | 6,20 | 68,2 | 0,23 | **0,99 %** |
| 200 | 15 | 6,06 | 90,9 | 0,31 | 0,7 % |
| 250 | 17 | 6,68 | 113,6 | 0,39 | 0,6 % |
| 300 | 17 | 8,02 | 136,4 | 0,46 | 0,6 % |
| 500 | 18 | 12,63 | 227,3 | 0,77 | 0,6 % |
| 1.000 | 18 | 25,25 | 454,5 | 1,55 | 0,6 % |

\* Una pata con la mayor base observada en desarrollo (24 %, SOL en 2022-11), sobre el capital.

- **Notas:**
  - Cartera completa de 20 pares: ≈ 1.056 USDT (ETC y BCH exigen 20 USDT por pata).
  - Sin stop: la cobertura no lleva stop de precio; el límite es la liquidación del corto, hacia
    +90-99 %.
  - Hay que reponer margen. En desarrollo, mediana de 7,4 subidas del 25 % por par y año (p90 10,9);
    cada una es una transferencia interna Spot → Futuros que hace el usuario.
- **Diversificación (desarrollo, 100 carteras al azar por tamaño):**
  - con 1 o 2 pares, el 16-17 % de las carteras queda en pérdida;
  - con 3, el 6 %; con 5, el 2 %; con 8 o más, ninguna.
- **Capital técnico:**
  - mínimo con riesgo de cola ≤ 1 %: **150 USDT** (11 coberturas);
  - 50 USDT funcionan técnicamente (3 coberturas), pero dejan solo ~1,5 USDT al año con el
    rendimiento de desarrollo y superan el techo de riesgo del 1,5 %.
- **Capital recomendado:** ninguno. Con resultado C no se recomienda depositar.

## 6. Observaciones independientes (no mezcladas)
- **M7_XS_CARRY:** sigue en observación prospectiva simulada (M007, NO CONFIRMADA, p 0,162). Sin
  cambios.
- **H-018** (`M008_H018_decomposition.json`; descriptivo, datos ya usados, fuera de ventanas
  protegidas):
  - Por operación de 24 h, el funding aportó de +1,4 a +4,6 pb, frente a ±20-80 pb de precio: no es
    una estrategia de funding.
  - DEV: precio ETH +77 y BTC +49 pb, con la elección del momento en los percentiles 0,99 y 0,97
    frente al mismo lado al azar.
  - SEL: percentiles 0,57 y 0,59, sin ventaja de momento. Las pérdidas vinieron de los cortos
    (−74 y −78 pb) en mercado alcista.
  - Los largos tras funding muy negativo fueron positivos en ambos tramos. Coincide con H-031 de M006,
    tampoco confirmada.

## 7. Validación adversarial y límites
- **Controles aplicados:**
  - prerregistro y orden publicado;
  - universo por regla con datos anteriores;
  - walk-forward con embargo;
  - bootstrap de bloques;
  - Holm, PBO y DSR;
  - sensibilidad a comisiones;
  - subperiodos;
  - diferencia frente a la pasiva;
  - subida de la pata corta;
  - huellas SHA-256 del código y de los datos (desarrollo `eb17d4d9…`, confirmación `f1fe1eec…`).
- **Grado de libertad declarado:** el mecanismo se eligió sabiendo que el funding de los activos de
  M007 fue positivo en 2025-2026. Aun así, no se confirmó en otros activos.
- **Sin modelos entrenados:** la prima es estructural y una regla basta. M7_ML_RANK ya había fallado
  en M007.
- **Auditoría y mapa de limitaciones de M007:** `M008_M007_AUDIT.md`.
- **Microestructura, cascadas de liquidación y arbitraje entre exchanges:** no se reintentan. Faltan
  datos legítimos gratuitos o la ventaja no cubre costes, y el usuario no puede ejecutar el
  arbitraje (§3-4 de `M008_DATA_SOURCES.md`).

## 8. Capacidades usadas (inventario, 2026-12-07)
- **Modelo:**
  - Claude Opus 5.5 (`claude-opus-5-5`, el último servido), esfuerzo máximo, ultracode activo,
    contexto de 1 M tokens.
  - Fable 5.2 existe en la familia Claude 5, pero cambiar de modelo lo hace el usuario (`/model`) y
    podría facturarse aparte. No se autorizó ningún cargo.
- **Uso:** los metadatos de la sesión indicaron uso por encima del límite de 5 h (*overage*) hasta
  las ~04:30 UTC. Para minimizarlo, el trabajo final se limitó a lo esencial y se usaron solo 2
  agentes (fuentes y filtros spot), en lotes pequeños.
- **Entorno:** 4 CPU y 15 GB de RAM.
- **MCP:**
  - Binance, en solo lectura de mercado;
  - artifacts (panel);
  - memoria;
  - Claude Docs y Google Drive, no usados.
- **Proyecto:**
  - skills `oracle-preregister`, `oracle-run-research` y `oracle-update-dashboard`;
  - 7 agentes en `.claude/agents/`;
  - hook `guard.py`, que bloquea órdenes y el modo live;
  - hook de cierre que exige commit y push.
- **Red:**
  - api y fapi de Binance devuelven 451; se usa el conector MCP;
  - Vision accesible;
  - la API de Bybit está bloqueada por geolocalización (403) y no se elude;
  - OKX y Deribit públicos accesibles.

## 9. Mayor potencial y trabajo prospectivo (resultado C)
1. **Cobertura pasiva en observación SIMULADA:**
   - `experiments/m008_paper.py` y registro `M008_paper_ledger.jsonl`, desde el 2026-12-07;
   - panel: https://claude.ai/artifact/2HGvoMi6VqqHtGu8XNndVq.
   - Revisión con datos prospectivos limpios: 2027-03-07 y 2027-06-07.
2. **Hipótesis nuevas solo para lo prospectivo, sin ventana histórica limpia:**
   - (a) carry cubierto condicionado al régimen: cubrir solo con funding medio del universo a 30 días
     claramente positivo y con rotación mínima;
   - (b) largo tras funding muy negativo (de H-018/H-031).
   - Cada una necesita su propio prerregistro antes de mirar datos nuevos.
3. **Siguiente fuente gratuita:** `metrics` (OI de 5 min) de Vision para todo el universo, que
   permitiría estudiar posicionamiento entre activos (limitación 1 de M007).

## 10. Reproducir
```bash
uv run --no-sync python experiments/m008_screen.py --phase dev
```
- `--phase freeze` y `--phase confirm` se niegan a repetirse o a correr con el código cambiado.
- Capital y libro: `experiments/m008_capital.py`, `experiments/m008_paper.py` y
  `experiments/m008_build_dashboard.py`.

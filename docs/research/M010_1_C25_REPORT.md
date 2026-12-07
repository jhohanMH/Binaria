# M010.1 — C25 con su meta-modelo congelado: evaluador, fidelidad y registro

**Fecha:** 2026-12-07.

**Estado:** **COMPLETADO, con la alternativa prevista.** La ejecución del meta-modelo en vivo dentro
del Artifact queda **BLOQUEADA por licencia** (§3).

## 1. Qué se entrega
- **`experiments/m010_c25.py` (`C25Evaluator`):**
  - **Hashes:** verifica el SHA-256 de las candidatas (`5bb57415…`), del meta-modelo
    (`7c550394…`) y de los dos HMM antes de usarlos;
  - **Canal congelado sin copias:** `features.build`, `exp_0006_screening.apply_hmm`, la regla
    `REV_Z[k=5, θ=2]`, la media de los modelos y τ = 0,57;
  - **Estados por minuto:**

    | Estado | Condición |
    |---|---|
    | ACEPTADA | Evento base (\|z5\| ≥ 2 con datos válidos) y p ≥ 0,57 |
    | RECHAZADA | Evento base y p < 0,57 |
    | DATOS_INSUFICIENTES | \|z5\| ≥ 2 sin las 305 velas consecutivas o sin datos de BTC |
    | SIN_EVENTO | Ningún evento |

- **`experiments/m010_c25_fidelity.py`:**
  - prueba de fidelidad y estado prospectivo (`--prospective-only` para la actualización diaria);
  - resultados en `experiments/results/M010_c25_fidelity.json` y `M010_c25_prospective.json`.
- **`tests/test_c25_m010.py`:** rechazo por hash, identidad con `exp_0007.direction`, invariancia de
  prefijo y DATOS_INSUFICIENTES con un hueco.
- **Panel M009:**
  - el evento base de C25 se sigue registrando ANTES del vencimiento;
  - cada uno muestra después la decisión T+1 del meta-modelo;
  - nueva tabla C25 con base, p, estado, «operada» y resultado.

## 2. Fidelidad (resultado)

| Prueba | Resultado |
|---|---|
| Decisiones frente al canal original, 632.160 minutos (2023-12 … 2025-02) | **Idénticas** |
| Resultado publicado de EXP-0006 en VALIDATION 2024 | **2.415 evaluables, 1.400 W, 1.012 L, 3 empates: idéntico** |
| Invariancia de prefijo (historial desde 2023-12-01 cortado en t) | 6/6 idénticas, \|Δp\| = 0 |
| Historial ≥ 31 días (44.640 min) frente al canal completo | 30/30 idénticas, \|Δp\| = 0 |
| Historial ≤ 14 días | 27/30; \|Δp\| hasta 0,028 |
| C25 operadas desde el congelamiento frente al libro de M009 | Coinciden |

**Requisito de historial:** la variable de régimen `causal_daily_percentile` usa los 30 días UTC
completos previos. Cualquier evaluación fiel necesita ≥ 31 días de velas de 1 min de ETH y BTC.
El HMM no limita.

**Prospectiva** (2026-12-06, desde el congelamiento): 66 eventos base, de los que 8 se aceptaron
(4 operadas, sin solapes) y 58 se rechazaron. No hubo datos insuficientes.

## 3. Bloqueo exacto de la ejecución en vivo dentro del Artifact
- **Origen del modelo:** el meta-modelo se entrenó con datos de Binance Vision.
- **Lo que dice `config/licenses.yaml` para `binance_vision`:**
  - `permitted_uses: [METHODOLOGY, HISTORICAL_RESEARCH]`;
  - `prohibited_uses: [LIVE_EXECUTION, SIGNAL_DISTRIBUTION, COMMERCIAL_DISTRIBUTION, MODEL_DISTRIBUTION]`;
  - §4.3 prohíbe alojar obras derivadas;
  - DEC-039 exige re-derivar con la API oficial antes de cualquier uso operativo.
- **Por qué cada salida queda bloqueada:**
  - **Artifact:** exportar los árboles al panel aloja el modelo en un servidor de terceros
    (MODEL_DISTRIBUTION y §4.3) y lo usa en vivo (PAPER_TRADING no está permitido).
  - **GitHub:** publicarlo sería distribución.
- **Qué no se hizo:** no se sustituyó el modelo por ninguna aproximación ni se reentrenó (el encargo
  prohíbe modelos nuevos).
- **Alternativa funcional de solo lectura (entregada):**
  1. el panel registra el evento base antes del vencimiento (C13 sigue igual);
  2. al día siguiente, el evaluador aplica el modelo congelado en local a las velas publicadas;
  3. la decisión es función solo de datos ≤ t: invariancia de prefijo demostrada, y datos idénticos
     a los que vio el panel.
  - Por eso queda determinada antes del resultado, aunque se calcule T+1.
  - Su limitación: no está disponible para operar en DEMO en tiempo real.
- **Qué lo desbloquearía:** un análisis legal que autorice usar el modelo en vivo, o un modelo
  re-derivado con la API oficial. Esto último sería un modelo nuevo con su propio prerregistro, fuera
  de M010.1.

## 4. Sin cambios
- C13, C20 y sus reglas.
- El protocolo de EXP-0006 §6 y el addendum de M009.
- El libro `M009_binary_ledger.jsonl`: solo se lee.

**Sin operaciones reales, transferencias ni gastos.**

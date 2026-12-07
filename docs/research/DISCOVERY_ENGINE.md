# ORACLE DISCOVERY ENGINE — v1 (M009, línea C)

**Objetivo:** convertir el historial de ORACLE en un sistema que encuentre ventajas reproducibles y,
sobre todo, que detecte pronto las falsas.

**Principio:** todo lo ya inspeccionado es material de descubrimiento. La evidencia confirmatoria
solo sale de datos nuevos, que hoy son los prospectivos.

## 1. Registro maestro (C1) — estado real de ORACLE

| Programa | Qué se probó | Veredicto | Tipo de fallo |
|---|---|---|---|
| SR-01 (EXP-0004) | Reversión 300/900 s en binarias | REFUTED 6/6 | Ventaja real pero menor que el coste del pago |
| EXP-0005→0007 | 738 celdas de reglas y modelos, binarias de 5-15 min | 3 CONFIRMADAS en 2025 (C13, C20, C25) con pago hipotético | Plataforma real desconocida; C20 con sesgo PUT |
| EXP-0008 | Tendencia, ruptura y reversión en futuros | Sin estrategia | Costes de futuros mayores que la ventaja |
| M006 (EXP-0009→0013) | 14 familias más LightGBM (BTC, ETH) | Sin confirmar; H-023 falla el holdout 2026 | La selección no se sostiene |
| M007 | 14 familias y 126 variantes multiactivo | C; XS_CARRY no confirmada (p 0,16) | Riesgo de precio relativo |
| M008 | Carry cubierto spot-perpetuo | C; −0,065 pb/día en 20 activos nuevos | Prima dependiente del régimen y del activo |
| M009 | Reproducción de ETH TREND (paquete del usuario) | PROMETEDORA_NO_CONFIRMADA | Todo dentro de muestra; concentración en ~10 tendencias |

- **Fuentes:**
  - libro de hipótesis `knowledge/hypotheses/registry.jsonl` (cadena de hashes; H-001…H-025);
  - ensayos `experiments/results/EXP-0005_trials.jsonl`;
  - resultados `experiments/results/*.json`;
  - informes `docs/research/*_REPORT.md`.
- **Pendiente:** consolidar todo en una tabla única con variantes, ventanas y fallos de datos y de
  ejecución. Hoy está distribuido.

## 2. Componentes construidos

| Componente | Ruta | Qué hace |
|---|---|---|
| Base forense | `src/oracle/forensics/trades.py` | Esquema unificado, procedencia, bloqueo de variables retrospectivas, filtros frente al azar equiparado (también por estratos) y concentración |
| Motor contrafactual de tendencia | `src/oracle/futures/ethtrend.py` | Reejecución completa con entradas o episodios bloqueados: «¿qué pasa si falta esta operación?» con su trayectoria |
| Monitor secuencial | `src/oracle/binary/sequential.py` | E-valores y secuencias de confianza siempre válidas, para mirar sin inflar el error |
| Libro prospectivo | `src/oracle/binary/ledger.py` | Solo anexión, con cadena de hashes, más el commit en GitHub como marca de tiempo |
| Laboratorio existente | `src/oracle/lab`, `src/oracle/futures/{lab,multi,carry}.py` | Variables causales, CV purgada, walk-forward, PBO, DSR y Holm |

## 3. Métodos (C4-C6): qué se aplicó y qué no
- **Aplicado:**
  - autopsia por reglas transparentes;
  - filtros frente a azar equiparado (frecuencia y bloque);
  - contrafactual por reejecución;
  - sensibilidad uno a uno;
  - descomposición precio frente a funding (H-018, M008).
- **No aplicado todavía, con motivo:**
  - árboles, LightGBM, SHAP, clustering, supervivencia, reglas simbólicas y meta-labeling sobre las
    operaciones de ETH;
  - con 153 operaciones el sobreajuste es casi seguro; se harán cuando haya más operaciones
    (reconstrucciones multiactivo y libro prospectivo).
  - Meta-labeling sí existe en ORACLE (el filtro de C25).
- **Momentos sin operar (C6):** el motor puede generar etiquetas con información futura SOLO como
  objetivo de investigación. `assert_pre_entry` impide usarlas como predictores.
- **Regla de paso a confirmación:** congelar la regla, publicar su prerregistro y evaluarla solo con
  datos nuevos.

## 4. Hipótesis abiertas por este motor
- H-021 … H-025 (H1-H5), PROPUESTAS sin ventaja atribuida, cada una con su equivalente previo.
- Observaciones de M008: largos tras funding muy negativo (H-018/H-031); carry condicionado al
  régimen.

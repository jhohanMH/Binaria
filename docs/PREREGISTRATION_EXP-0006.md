# PRERREGISTRO — EXP-0006 (cribado) y EXP-0007 (confirmación) del programa de descubrimiento

**Estado:** CONGELADO antes de ejecutar el cribado y antes de cargar para análisis ningún dato de 2024, de 2025 ni de la reserva.
**Fecha de congelamiento (UTC):** 2026-12-06T02:09:27Z
**Programa:** `docs/research/RESEARCH_PROGRAM.md`.
**Descubrimiento:** EXP-0005, solo 2022–2023 (`docs/research/EXP-0005_DISCOVERY.md`).
**Commit:** el que introduce este archivo. Su hash y la hora de publicación se anotan después en `docs/PUBLICATION.md`.

## 1. Candidatas congeladas
- **Lista:** `experiments/candidates/EXP-0006_candidates.json`, SHA-256 `5bb574152de6517b14ef03ab11899d8a68edd3103e3353f0523afe3d9e65e86d`. Contiene las especificaciones exactas, la evidencia de selección y la auditoría de las 138 celdas examinadas.
- **Selección mecánica**, igual para todas las celdas y siempre sobre caminos walk-forward fuera de muestra en DEV:
  - (a) límite inferior del IC 95 % de EV(0,80) > 0 con MA0;
  - (b) EV(0,80) > 0 con L1;
  - (c) EV > 0 en ≥ 4 de 6 trimestres;
  - (d) ≥ 1.000 operaciones.
- **Resultado:** **K = 27** candidatas.

| Id | Especificación | Activo | h (s) | n OOF DEV | Acierto OOF | EV(0,80) OOF [IC 95 %] | EV L1 | Trimestres + |
|---|---|---|---|---|---|---|---|---|
| C01 | Regla `REV_Z[k=5,theta=4]` (familia B) | BTCUSDT | 300 | 10756 | 57.38 % | +0.0328 [+0.015, +0.051] | +0.0282 | 5/6 |
| C02 | Regla `REV_VWAP[theta=5]` (familia B) | BTCUSDT | 900 | 18423 | 57.10 % | +0.0277 [+0.014, +0.041] | +0.0257 | 4/6 |
| C03 | Regla `REV_VWAP[theta=5]` (familia B) | ETHUSDT | 900 | 18308 | 56.39 % | +0.0150 [+0.001, +0.028] | +0.0146 | 4/6 |
| C04 | Regla `REV_NOFLOW[theta=2.5,phi=0.05]` (familia M) | BTCUSDT | 300 | 3875 | 57.43 % | +0.0338 [+0.005, +0.060] | +0.0309 | 5/6 |
| C05 | Regla `VOL_SPIKE_REV[nu=1,theta=2.5]` (familia M) | BTCUSDT | 300 | 3778 | 58.45 % | +0.0521 [+0.025, +0.081] | +0.0503 | 5/6 |
| C06 | Regla `VOL_SPIKE_REV[nu=1,theta=1.5]` (familia M) | ETHUSDT | 900 | 5919 | 57.52 % | +0.0353 [+0.013, +0.057] | +0.0322 | 5/6 |
| C07 | Regla `EXHAUST[theta=3,alpha=0.5]` (familia F) | BTCUSDT | 300 | 5240 | 57.54 % | +0.0356 [+0.013, +0.058] | +0.0390 | 4/6 |
| C08 | Regla `QUARTER_REV[theta=1.5]` (familia L) | BTCUSDT | 60 | 9807 | 57.22 % | +0.0295 [+0.012, +0.048] | +0.0326 | 4/6 |
| C09 | Regla `QUARTER_REV[theta=2]` (familia L) | BTCUSDT | 300 | 5648 | 58.50 % | +0.0529 [+0.028, +0.078] | +0.0455 | 6/6 |
| C10 | Regla `QUARTER_REV[theta=2]` (familia L) | BTCUSDT | 900 | 3097 | 58.68 % | +0.0562 [+0.025, +0.086] | +0.0595 | 4/6 |
| C11 | Regla `QUARTER_REV[theta=1.5]` (familia L) | ETHUSDT | 900 | 6093 | 57.47 % | +0.0344 [+0.013, +0.056] | +0.0343 | 4/6 |
| C12 | Regla `HOUR_REV[theta=1]` (familia L) | BTCUSDT | 900 | 3304 | 59.47 % | +0.0703 [+0.042, +0.099] | +0.0757 | 6/6 |
| C13 | Regla `HOUR_REV[theta=2]` (familia L) | ETHUSDT | 900 | 2795 | 58.22 % | +0.0479 [+0.015, +0.081] | +0.0505 | 5/6 |
| C14 | Modelo `GBM` con τ = 0.6 (τ walk-forward [0.56, 0.57, 0.57, 0.6, 0.6, 0.6]) | BTCUSDT | 300 | 11784 | 56.98 % | +0.0255 [+0.011, +0.041] | +0.0237 | 6/6 |
| C15 | Modelo `GBM` con τ = 0.6 (τ walk-forward [0.56, 0.58, 0.6, 0.6, 0.6, 0.6]) | ETHUSDT | 300 | 7298 | 57.73 % | +0.0390 [+0.019, +0.059] | +0.0391 | 6/6 |
| C16 | Modelo `ENS` con τ = 0.6 (τ walk-forward [0.56, 0.55, 0.55, 0.58, 0.6, 0.6]) | BTCUSDT | 300 | 14259 | 56.58 % | +0.0184 [+0.004, +0.033] | +0.0184 | 4/6 |
| C17 | Modelo `ENS` con τ = 0.58 (τ walk-forward [0.56, 0.55, 0.58, 0.58, 0.58, 0.58]) | ETHUSDT | 300 | 10023 | 57.79 % | +0.0400 [+0.021, +0.058] | +0.0411 | 6/6 |
| C18 | Meta-etiquetado de `REV_Z[k=5,theta=2]` con τ = 0.556 | BTCUSDT | 300 | 11128 | 57.09 % | +0.0275 [+0.009, +0.044] | +0.0272 | 6/6 |
| C19 | Meta-etiquetado de `REV_Z[k=15,theta=2]` con τ = 0.57 | BTCUSDT | 300 | 9930 | 56.60 % | +0.0188 [+0.000, +0.036] | +0.0154 | 4/6 |
| C20 | Modelo `GBM` con τ = 0.6 (τ walk-forward [0.56, 0.6, 0.6, 0.6, 0.6, 0.6]) | BTCUSDT | 900 | 5806 | 57.98 % | +0.0436 [+0.022, +0.068] | +0.0375 | 6/6 |
| C21 | Modelo `GBM` con τ = 0.6 (τ walk-forward [0.56, 0.56, 0.6, 0.6, 0.6, 0.6]) | ETHUSDT | 900 | 10308 | 56.95 % | +0.0251 [+0.009, +0.041] | +0.0233 | 5/6 |
| C22 | Modelo `ENS` con τ = 0.6 (τ walk-forward [0.56, 0.58, 0.6, 0.6, 0.6, 0.6]) | BTCUSDT | 900 | 4010 | 58.75 % | +0.0574 [+0.029, +0.086] | +0.0601 | 6/6 |
| C23 | Modelo `ENS` con τ = 0.58 (τ walk-forward [0.56, 0.56, 0.58, 0.58, 0.58, 0.58]) | ETHUSDT | 900 | 10892 | 57.49 % | +0.0348 [+0.019, +0.051] | +0.0355 | 6/6 |
| C24 | Meta-etiquetado de `REV_Z[k=5,theta=2]` con τ = 0.6 | BTCUSDT | 900 | 6880 | 57.12 % | +0.0282 [+0.007, +0.052] | +0.0265 | 4/6 |
| C25 | Meta-etiquetado de `REV_Z[k=5,theta=2]` con τ = 0.57 | ETHUSDT | 900 | 5612 | 57.57 % | +0.0363 [+0.013, +0.059] | +0.0311 | 5/6 |
| C26 | Meta-etiquetado de `REV_Z[k=15,theta=2]` con τ = 0.6 | BTCUSDT | 900 | 5581 | 58.67 % | +0.0560 [+0.031, +0.078] | +0.0554 | 5/6 |
| C27 | Meta-etiquetado de `REV_Z[k=15,theta=2]` con τ = 0.6 | ETHUSDT | 900 | 4297 | 57.99 % | +0.0438 [+0.021, +0.068] | +0.0410 | 5/6 |

- **Direcciones:** las reglas están definidas en `src/oracle/lab/rules.py`. Los modelos operan CALL si p̂ ≥ τ y PUT si p̂ ≤ 1−τ. El meta-etiquetado toma la dirección de la regla base si p̂(acierto) ≥ τ.
- **Parámetros finales de las reglas:** mismo criterio que la selección walk-forward, aplicado a todo DEV.
- **Umbrales τ:** elegidos con el mismo criterio sobre todos los trimestres OOF.

## 2. Artefactos congelados (no publicados)
La licencia de Binance Vision no autoriza distribuir modelos. Se publican la huella SHA-256 de cada archivo local y la huella de predicciones: SHA-256 de las probabilidades calibradas, redondeadas a 1e-9, en 20.000 filas fijas de DEV.

| Artefacto | SHA-256 del archivo | Huella de predicciones |
|---|---|---|
| ENS_300 | `1c233b413017b088e86c8e78776a5bb8558b6070b94c84bf537097e199b0d344` | `650ea0d9af45895e6008a86ed67c5ba2c93ffe9312018645d4c6ee2ac97bb17a` |
| ENS_900 | `f64f2ac929fcbae63267b5872e17ad5ed7733c5e706264cec43caa6426a54709` | `68d120d49a26e0e2a15320c4fe162ecc5422efd87a8a40597a3e260ee67553f8` |
| GBM_300 | `f9985494dfce0aff3e82d52450f8cc6628b6b3a55a050e64a0a52ac73ab48dc3` | `a842e1295518ea4627edee69426a117cd1a1ad0c99b5b277417d62f43121a8ee` |
| GBM_900 | `b01adc3385b427595aa41aeaf93cbcb982382bbf5d05747b7ac454c12d012b49` | `679663fe160e3b99c98e5ab0e7ad3865402de2189d6619899f5573d6128d0571` |
| META_REV_Z[k=15,theta=2]_300 | `ea24003820bced9f336ef79147257a0db86dc4e8bb03c3416bd283268201ea19` | `fd824b675063634f49ed250dee25f6f62e1c3099853adbb5c3fa1245ecfb0ecf` |
| META_REV_Z[k=15,theta=2]_900 | `a44672782283259f8c3e592692bbcd09b1f7cde7921c55fdcdcad288a0a2c02a` | `ac3e939cd37aca5074c8a3e8391f22c5ef78804c0afc76c99fddd4fa55c60068` |
| META_REV_Z[k=5,theta=2]_300 | `6d34cc3082f3096c022e3c1a51e0dc73d68b137a380585486fbde64db9390c1b` | `2b53a9c2c97f05e88ce0f39d2263664461a0cb826ccd5dd5013ced7f39f16546` |
| META_REV_Z[k=5,theta=2]_900 | `7c550394e20c04d2b6b36bcdf88c92054bde59fa2489d06e01a9426cea404258` | `6b909927714edb6d1da9c4401d529ae9321eac0640ccd6594461e262e59201fa` |
| HMM BTCUSDT | `e9894a464f12d311ce592d89a0f4e9f67fd5936d53a4f745128584369c1cb663` | — |
| HMM ETHUSDT | `58d6ea76bd190a66d0b80cc0134e9781a1a556825f92b1a27dc20034a6302b82` | — |

El script de cribado verifica cada SHA-256 antes de usar el artefacto y aborta si no coincide.

## 3. Datos del cribado
- **Velas de 1 min:** construidas desde velas de 1 s; idénticas a las publicadas (AUD-0007/0008). Calentamiento desde 2023-12-01: nada de 2023 se evalúa.
- **VALIDATION:** decisiones en [2024-01-08, 2025-01-01). La semana sandbox no existe en los datos de investigación.
- **ADDITIONAL:** [2025-01-01, 2025-02-19).
- **Contratos:** MA0 (primario), L1 (robustez), sin solapes por candidata. Pagos 0,60 … 0,92. Empates reembolsados (y como pérdida en los informes).

## 4. Criterios del cribado (por candidata)
- **S1:** p unilateral conservador (máximo entre la binomial exacta y el p robusto por días) para H0: acierto ≤ 5/9, **< 0,05** en VALIDATION.
- **S2:** EV(0,80) **> 0** en ADDITIONAL. Si ADDITIONAL tiene < 100 operaciones evaluables, S2 no se aplica.
- **S3:** EV(0,80) **> 0** con L1 en VALIDATION.
- **AVANZA** a confirmación ⇔ S1 ∧ S2 ∧ S3.
- Se informa también el p de Holm sobre K (marca "fuerte"), sin que cambie la decisión.
- **Sin escapatorias:** el cribado es una sola ejecución con el árbol limpio. Nada se reajusta después, y toda variante posterior es una candidata nueva.

## 5. Confirmación (EXP-0007), fijada ahora y vinculante
- **Datos:** ventana protegida `CONFIRMATION_RESERVE_2025` [2025-02-19, 2026-01-01), velas de 1 min **publicadas** por Binance Vision (BTCUSDT, ETHUSDT).
  - Se descargan con autorización nominal auditada (`allow_windows`) solo **después** de publicar los resultados del cribado.
  - Calentamiento con ADDITIONAL; solo se evalúan las decisiones dentro de la reserva.
- **Candidatas:** solo las que AVANCEN, con la especificación y los artefactos congelados aquí.
- **Contrato:** MA0 (no hay velas de 1 s en la reserva).
- **Veredicto por candidata:**
  - **CONFIRMADA** si el p conservador ajustado por Holm sobre las candidatas avanzadas es < 0,05 **y** el límite inferior del IC 95 % de EV(0,80), por bootstrap de días, es > 0;
  - **REFUTADA** si el límite superior del IC de EV(0,80) es < 0;
  - **NO CONCLUYENTE** en cualquier otro caso.
- **Alcance de una confirmación:** muestra ventaja estadística sobre precios de referencia de Binance spot en datos históricos no usados. **No** demuestra rentabilidad en Quotex ni en ninguna plataforma, cuyo pago y precio de liquidación no se conocen; eso exige verificar la plataforma y la prueba prospectiva.

## 6. Prospectiva
- Cada candidata congelada es evaluable de forma prospectiva **desde el instante de congelamiento**, con velas de 1 min publicadas a diario.
- Puntos de control: 2027-03-07 y 2027-06-07, con las reglas de la §5 y α = 0,025 por mirada.

## 7. Declaraciones (transparencia)
- **Multiplicidad del descubrimiento:**
  - 738 celdas únicas evaluadas en DEV (1.348 registros con las reejecuciones), en `experiments/results/EXP-0005_trials.jsonl`;
  - con Holm sobre las 114 celdas walk-forward de reglas, 7 sobreviven a α = 0,05 (todas de BTC).
- **Contaminación parcial de 2024:** se conocen los resultados de SR-01 en 2024, incluido un acierto descriptivo del 59,4 % de ETH a 900 s en la fase M15 (n = 318). Por eso el cribado no es confirmación.
- **Desviación de gobernanza:** los marcos de 2024–2025-02 (`*_SCREENING.parquet`) se construyeron durante el descubrimiento, como preparación de datos y sin ningún análisis; solo se registró la proporción de etiquetas evaluables (`EXP-0005_lab_data_SCREENING.json`). Contradice el §2 del programa y queda registrado en DEC-034.
- **Auditoría adversarial D2:**
  - sin fugas de información futura;
  - correcciones aplicadas antes del congelamiento: valores ausentes como null (en polars NaN ≥ x es verdadero), reselección sin solapes en la unión walk-forward, deciles por rango medio, umbrales τ walk-forward, orden garantizado en el cruce de activos;
  - las partes de reglas, descriptiva y meta se reejecutaron tras las correcciones.
- **Presupuesto de cómputo:** LightGBM con 600 iteraciones y tasa 0,05, submuestras de 600.000/300.000 filas, horizontes de 300 y 900 s. Fijado antes de registrar ningún ensayo de modelos.
- **Velas de 1 min frente a 1 s:** la entrada MA0 es la apertura del minuto siguiente sin límite de antigüedad. L1 sí lo tiene (5 s).

## 8. Hipótesis en el registro
H-017 (programa EXP-0006/0007) queda REGISTRADA en el mismo commit (`knowledge/hypotheses/H-017_DISCOVERY_SET.yaml`).

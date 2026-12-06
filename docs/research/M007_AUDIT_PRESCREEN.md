# M007 — Auditoría estadística adversarial previa al cribado (Agente 7)

**Fecha:** 2026-12-06. **Alcance:**
- `src/oracle/futures/multi.py`, `multi_families.py` y `multi_families_extra.py`;
- `experiments/m007_common.py`, `m007_screen.py`, `m007_confirm.py` y `m007_data.py`;
- `tests/test_multi_engine.py`.

**Método:** lectura línea a línea y comprobaciones reproducibles en `research/m007_audit/`:
- casi todas con datos **sintéticos**;
- `a6` usa datos reales **solo de DEV y solo de ETH/BTC**, sin escribir la caché.

No se abrió ninguna ventana protegida ni se modificó código auditado.

```
cd /home/user/ORACLE
uv run --no-sync python research/m007_audit/a1_lookahead.py        # causalidad de las 10 familias
uv run --no-sync python research/m007_audit/a2_placebo.py          # sesgo del placebo
uv run --no-sync python research/m007_audit/a3_stats.py            # p=0, Holm, PBO, DSR, calibración
uv run --no-sync python research/m007_audit/a4_gaps_band.py        # hueco sandbox, banda, calentamiento
uv run --no-sync python research/m007_audit/a5_funding_gaps_ties.py  # funding ausente y empates
uv run --no-sync python research/m007_audit/a6_real_eth_btc.py     # hechos reales DEV ETH/BTC
uv run --no-sync python research/m007_audit/a7_cache_confirm.py    # cachés, adenda, huellas
```

## Resumen

**Lo que funciona:**
- **No hay mirada al futuro** en ninguna de las 52 combinaciones de parámetros de las 10 familias.
- **El núcleo del motor es correcto:** PnL lineal, funding (signo y liquidaciones), comisiones,
  retiradas y banda.
- **Walk-forward sin fuga.**
- **Holm, PBO y DSR** coinciden con implementaciones independientes.

**Los errores** están en los envoltorios estadísticos, en el tratamiento de datos ausentes y en el
protocolo de congelamiento y confirmación.

**Ningún CRÍTICO materializado** con los datos ya ingeridos (ETH, BTC, LUNA, SAND, MATIC, SOL y
GALA). Hay **8 MAYORES**, a corregir y publicar antes del cribado oficial.

| # | Sev. | Hallazgo | Dónde |
|---|---|---|---|
| H1 | MAYOR | El placebo está sesgado a favor de la estrategia: rota 4,5× más y compara una variante elegida con SEL | `m007_screen.py:198-220, 262` |
| H2 | MAYOR | Un p = 0 se convierte en 1,0 (`p or 1.0`) y la familia más fuerte suspende | `m007_screen.py:179, 235`; `m007_confirm.py:189` |
| H3 | MAYOR (CRÍTICO si hay huecos) | Un funding ausente cuenta como 0: genera señal de carry y PnL ficticios | `multi.py:72, 87-90, 206`; `multi_families.py:58-63` |
| H4 | MAYOR | Los empates exactos de funding se resuelven por orden alfabético: sesgo L/S estático | `multi_families.py:137-138` |
| H5 | MAYOR | Las posiciones atraviesan la semana sandbox excluida: 7 días de PnL caen en un día de entrenamiento y la semana no paga funding | `multi.py:143-158, 211-217` |
| H6 | MAYOR | Las cachés de variantes y del panel no llevan huella de código, costes ni ventana | `m007_screen.py:66-72`; `m007_common.py:83-89` |
| H7 | MAYOR | La confirmación no encuentra las familias de la adenda (KeyError) y falla después de abrir las ventanas | `m007_confirm.py:40, 175`; `multi_families.py:342-346` |
| H8 | MAYOR | Las huellas del congelamiento dejan fuera código que se ejecuta | `m007_confirm.py:58-62` |
| M1-M12 | MENOR | Bruto real > 1×, cambio de variante sin coste, días de calentamiento en el entrenamiento, entradas del DSR, bootstrap algo liberal, etc. | ver abajo |

## Hallazgos MAYORES

### H1 — Placebo sesgado (MAYOR)
**Dónde:** `experiments/m007_screen.py:198-220`, llamado en la línea 262.

**Qué pasa:**
- `placebo()` permuta los pesos entre activos **de forma independiente en cada reequilibrio**:
  - se rompe la persistencia de las posiciones;
  - la banda deja de evitar operaciones;
  - el placebo paga muchas más comisiones que la estrategia.
- Además, `real` es la `freeze_pick`, elegida con datos hasta 2025-01-29 (incluye SELECCIÓN), y se
  evalúa en SELECCIÓN: es un resultado **dentro de muestra**.

**Evidencia** (`a2_placebo.py`): 6 paneles de 30 paseos aleatorios **sin señal**, `M7_XS_MOM`
L = 672, q = 0,2, R = 24, 40 réplicas.

| | Observado | Esperado |
|---|---|---|
| Percentil con costes | 0,68 · 1 · 1 · 1 · 1 · 0,68 (media **0,89**) | ~U(0,1), media 0,5 |
| Percentil sin costes | media 0,53 | 0,5 |
| Rotación por reequilibrio | estrategia 0,334, placebo 1,506 (**×4,5**) | similar |
| Media diaria | placebo −9 a −10 pb/día; estrategia de −8,4 a +4,5 pb/día | similar |

Una estrategia sin ninguna ventaja queda en el percentil 100 en 4 de 6 paneles.

**Corrección:**
- **Que el placebo conserve la rotación de la estrategia**, con una de estas dos opciones:
  - una permutación fija de etiquetas por réplica en toda la ventana;
  - un desplazamiento circular en el tiempo de la matriz de pesos (≥ 30 días).
- **Evaluarlo sobre el OOF del walk-forward** (el resultado de la familia), no sobre la
  `freeze_pick`.
- **Informar** de la rotación de ambos y del percentil bruto, sin costes.

### H2 — `p or 1.0` convierte p = 0 en 1 (MAYOR; en la confirmación es irreversible)
**Dónde:**
- `m007_screen.py:179`: `(s.get("p_mean_le_0") or 1.0) < 0.10`;
- `m007_screen.py:235`: los p de Holm de selección;
- `m007_confirm.py:189`: los p del veredicto.

**Evidencia** (`a3_stats.py` A3.1): una serie con t = 6,4 da p = 0,0. Entonces `(p or 1.0)` vale
1,0, **no pasa DEV** y Holm da 1,0.
- En el bootstrap de 4000 réplicas, p = 0 aparece con t ≳ 3,5.
- En `--confirm` el veredicto sería NO_CONFIRMADA y no se puede repetir.

**Corrección:** usar `p = s.get("p_mean_le_0")` y sustituirlo por 1,0 solo si es `None` o no finito.
Informar p < 1/4000 cuando sea 0.

### H3 — Funding ausente = 0 (MAYOR; CRÍTICO si aparece un hueco real)
**Dónde:**
- `from_panels` inicializa `fund_at` a 0 (`multi.py:72`) y solo rellena las liquidaciones
  existentes;
- `funding_sum` solo enmascara las horas sin vela (`multi_families.py:62`);
- el motor cobra `marks·fund_at` (`multi.py:206`).

Un mes sin archivo de funding, pero con velas, se lee como «funding 0» real. Es el mismo patrón que
el antiguo error de OI = 0.

**Evidencia** (`a5_funding_gaps_ties.py` A5.1), pasando por `build_panel` y `from_panels`. S00 no
tiene funding en marzo:
- `funding_sum(24 h)` vale **0,0** (debería ser NaN); en febrero vale 0,0003.
- `fund_rate` sí es NaN.
- El peso de S00 en `M7_XS_CARRY` pasa de **0,000 en febrero a +0,250 en marzo**: queda largo por
  falta de datos.
- No paga funding: ahorro ficticio de ≈ 0,75 pb/día con un funding real del 0,01 %.

**Datos ingeridos hasta ahora** (metadatos de `M007_inputs.json`; no se cargó ningún panel salvo
ETH/BTC):
- ETH, BTC, GALA, MATIC y SAND tienen el funding completo.
- LUNA: 397 liquidaciones (132,3 d) frente a 3055 velas (127,3 d).
- SOL: 2265 liquidaciones frente a 2190 esperadas.
- **Todavía no hay hueco de funding observado**, pero faltan 23 símbolos.

**Corrección:**
1. Construir en `from_panels` una máscara de liquidaciones esperadas según el calendario del activo
   (00/08/16 o intervalo vigente).
2. En `funding_sum`, devolver NaN si en la ventana faltan liquidaciones esperadas o si la última
   tiene > 9 h, igual que `fund_rate`.
3. En el motor, error o registro si una posición atraviesa una hora de liquidación sin dato de
   funding mientras hay velas.
4. Informe de cobertura (liquidaciones/día frente a velas) por activo antes del cribado.

### H4 — Empates de funding resueltos por orden alfabético (MAYOR)
**Dónde:** `xs_weights` ordena con `argsort(kind="stable")` (`multi_families.py:137-138`). Si el
corte del cuantil cae dentro de un grupo empatado, el lado se decide por el índice del símbolo:
- los primeros, en orden alfabético, quedan en un extremo;
- los últimos, en el otro.

**Evidencia:**
- **A5.2:** con 8 activos empatados a 0,03 %/24 h, los largos son **siempre {S06, S07}**, los
  últimos alfabéticamente, en todas las decisiones de febrero.
- **A6 (DEV real):**
  - el 34,7 % (BTC) y el 31,5 % (ETH) de las liquidaciones son exactamente 0,0100 %;
  - `funding_sum(24 h)` coincide exactamente entre BTC y ETH en el 9,1 % de los días (72 h: 4,1 %;
    168 h: 1,7 %);
  - con 30 activos, los grupos empatados en la frontera serán frecuentes.
- Resultado: una inclinación L/S fija por nombre, ajena a la hipótesis, que persiste en DEV,
  SELECCIÓN y confirmación.

**Corrección:**
- En la frontera, repartir el peso del lado entre todos los empatados, o excluirlos.
- Alternativa: rangos medios.
- Añadir una prueba.

### H5 — Las posiciones atraviesan la semana sandbox excluida (MAYOR)
**Dónde:**
- El modo `exclude` deja 2024-01-01…07 en NaN.
- `_marks` rellena hacia delante (`multi.py:154-157`).
- Los activos sin precio no se negocian y conservan `q` (`multi.py:211-217`).

**Evidencia** (`a4_gaps_band.py` A4.1, hueco sintético idéntico al recorte):
- **PnL diario 2024-01-01…08:** 0, 0, 0, 0, 0, 0, **223,3**, −6,0 pb.
- **Concentración:** toda la semana excluida (≈ 240 pb con los pesos vigentes) cae en 2024-01-07,
  un día de **3,1 σ** (sd diaria 71 pb).
- **Funding** de la semana: 0.
- **Posiciones:** 12 se mantienen durante el hueco, se cierran el 2024-01-08 y se reabren al día
  siguiente.
- **Uso de ese día:** 2024-01-07 es día de **entrenamiento**:
  - en los pliegues SEL 2-5;
  - en la `freeze_pick` (corte 2025-01-30);
  - y entra en la matriz del PBO y en la varianza del DSR.
- **Efecto:** información de una ventana excluida que influye en la selección.

**Corrección:** tratar los huecos comunes o las ventanas protegidas como un apagón:
- cerrar al último cierre previo, o anular el PnL que cruza el hueco;
- reabrir después;
- excluir esos días de `daily()` y del entrenamiento.

Los huecos reales de un solo activo (SAND y SOL: 120 h cada uno en DEV) sí deben arrastrarse como
ahora.

### H6 — Cachés sin huella de código, costes ni ventana (MAYOR, de proceso)
**Dónde:**
- `run_variant` usa como clave `[familia, kw, R, start, end del panel, símbolos]`
  (`m007_screen.py:66`), sin `lo`/`hi`, costes, banda ni código.
- `load_panel` usa `[símbolos, fechas, conjuntos]` (`m007_common.py:83`), sin el código de
  `build_panel`/`from_panels`.

**Evidencia** (A7.1): tras pedir la ventana [03-01, 04-01) con costes 0, devuelve la serie en caché:
- 151 días en lugar de 31;
- comisiones −0,1194 en lugar de 0.

Cualquier corrección de esta auditoría (H3, H4, H5) se ignoraría si ya hubiera caché de pruebas de
los especialistas.

**Estado:** `data/derived/m007/` todavía no existe, así que no hay contaminación.

**Corrección:**
- Incluir en las claves el SHA-256 de `multi.py`, `multi_families*.py`, `lab.py` y
  `m007_common.py`, además de `COSTS`, banda, `lo` y `hi`.
- Borrar las cachés antes de la ejecución oficial y registrar la huella en el JSON de resultados.

### H7 — La confirmación no resuelve las familias de la adenda (MAYOR)
**Dónde:** el cribado usa `families()` (FAMILIES + EXTRA), pero `m007_confirm.py` usa
`multi_families.family()`, que solo busca en FAMILIES + BENCHMARKS (`multi_families.py:342-346`).

**Evidencia** (A7.2):
- `m007_screen.families()` incluye una familia de prueba de la adenda;
- `family('M7_EXTRA_TEST')` da **KeyError**.
- En `confirm()` el fallo llega **después** de la ingesta auditada y de abrir las ventanas
  protegidas.

**Corrección:**
- Resolver las familias con la misma función que el cribado.
- En `--freeze`:
  - validar que la familia se resuelve;
  - hacer una ejecución en seco sobre el panel de SELECCIÓN.
- Mover todas las validaciones antes de la ingesta.

### H8 — Huellas del congelamiento incompletas (MAYOR)
**Dónde:** `CODE` (`m007_confirm.py:58-62`) solo cubre `multi.py`, `multi_families.py` y
`m007_confirm.py`.

**Evidencia** (A7.3): se ejecutan **sin huella**:
- `lab.py`: `build_panel`, `roll_*`, `block_bootstrap_p` y `tstat`;
- `multi_families_extra.py`: las familias de la adenda;
- `m007_common.py`;
- `m007_data.py`.

**Corrección:**
- Añadirlos todos, o comprobar en `--confirm` que `code_version` coincide con
  `freeze_code_version` con el árbol limpio.

## Hallazgos MENORES
- **M1 — Bruto real > 1×** (`multi.py:190, 215-217`; A4.3):
  - El límite se comprueba solo sobre los pesos objetivo.
  - Con la banda, el bruto real tras reequilibrar es 1,001 de media, 1,022 en el p95 y **1,039** de
    máximo (R = 24); con R = 168, 1,020.
  - Un activo sin precio conserva su posición mientras el resto va al objetivo, y puede superar 1×.
  - **Corrección:** reescalar si el bruto real supera 1 e informar del máximo.
- **M2 — Cambio de variante sin coste** (`walk_forward`, `multi.py:456-506`; A4.5):
  - Pasar de XS_MOM L = 72 a L = 672 con q = 1/3 rota 1,30× el capital: **7,8 pb no cobrados**
    por cambio (≤ ~0,07 pb/día en DEV).
  - **Corrección:** cobrar |Δw|·(comisión + deslizamiento) el primer día del pliegue si cambia la
    variante.
- **M3 — Días de calentamiento en el entrenamiento** (`multi.py:474-477`; A4.4):
  - En el pliegue 1 (179 días), `TS_TREND` L = 1344 tiene 57 días con PnL 0 y `XS_REV` L = 24 tiene
    31.
  - El t se reduce en ≈ √(1 − cuota): favorece las ventanas cortas.
  - El primer bloque del CSCV y `all_sr` también contienen esos ceros.
  - **Corrección:** entrenar y construir la matriz del PBO desde el primer día con todas las
    variantes activas.
- **M4 — Entradas del DSR** (`m007_screen.py:131-132, 154-156, 234`):
  - `var_sr` sale de las series completas, de 730 d (en selección, 1127 d y solo de las familias
    que pasaron DEV).
  - El SR evaluado es el OOF: 549 d en DEV y 390 d en selección.
  - Ruido 1/730 frente a 1/549: SR0 ≈ **13 % más bajo**, y el DSR sale algo optimista.
  - `n_trials` no cuenta las variantes exploradas por los especialistas.
  - **Corrección:** misma ventana que el OOF, todas las familias y todas las pruebas registradas.
- **M5 — Bootstrap de bloques algo liberal** (`lab.py:351-364`; A3.5 y A3.6):
  - Bajo H0, con datos iid: P(p < 0,10) = 0,110 y P(p < 0,05) = 0,060.
  - Con AR(1) φ = 0,3: 0,122 y 0,072 (400 simulaciones).
  - Criterio DEV completo: 0,103.
  - **Corrección:** informar también de un t HAC (Newey-West).
- **M6 — Familias con ventanas de 720 h planas tras el hueco** (A4.2):
  - `TS_TREND`, `XS_RESREV` y `XS_LOWVOL` (H = 720) quedan **24 días sin posiciones** desde el
    2024-01-08.
  - El pliegue 1 de SELECCIÓN queda en parte vacío. El sesgo va en contra de esas familias.
- **M7 — Correlación de la alternativa:** `m007_screen.py:276` usa |ρ| < 0,3 y el prerregistro dice
  ρ < 0,3. Es más estricto: documentarlo en la adenda.
- **M8 — Calentamiento de la confirmación:** `WARM = 2024-11-01` (`m007_confirm.py:52`), mientras el
  prerregistro dice 2024-12. La elección del código es mejor (ventana de 2160 h completa); hay que
  documentarla antes de congelar.
- **M9 — Universo distinto entre selección y confirmación:**
  - La selección usa BTC y ETH como activos y como factor de mercado (`market_r1` y la referencia).
  - La confirmación no: unos 25 activos y cuantiles distintos.
  - **Corrección:** informar de una sensibilidad de la selección con `exclude=("BTCUSDT","ETHUSDT")`,
    sin que cuente como criterio.
- **M10 — Cambios de intervalo de funding:**
  - SOL tiene 2265 liquidaciones en DEV, frente a 2190 con 8 h: probablemente tramos de 4 h.
  - `fund_rate` es la tasa por intervalo, así que el z de `M7_FUND_TS` mezcla tasas de 8 h y de
    4 h.
  - **Corrección:** normalizar a equivalente de 8 h. `funding_sum` está bien.
- **M11 — Duplicados resueltos al azar:** `unique(subset=[col])` sin `keep`, en `m007_common._load`
  y en `load_confirmation_panel`, se queda una fila cualquiera si los conjuntos se solapan con
  valores distintos.
  - **Corrección:** `keep="last"` y comprobar que coinciden.
- **M12 — LUNA y huecos reales:**
  - LUNA tiene 3055 velas y 132 días de funding, con huecos o final previo.
  - Su colapso solo afecta al entrenamiento del pliegue 1, al PBO y a `all_sr`, pero precios de
    ~1e-4 con PnL lineal pueden dominar el t.
  - **Corrección:** revisar el último cierre y añadir un filtro de precio y volumen mínimos.
  - SAND y SOL: 120 h sin vela cada uno. Las posiciones se arrastran con la última marca, que es lo
    correcto para un hueco real.

## Verificado como correcto
1. **Causalidad** (A1): las 52 combinaciones de parámetros de las 10 familias dan pesos idénticos
   en las decisiones ≤ corte aunque se altere todo lo posterior:
   - precios, volúmenes, prima y `fund_rate`;
   - las liquidaciones de las aperturas > corte;
   - la retirada de un activo.

   Además, `funding_sum(d)` **excluye** la liquidación de la apertura d+1 e incluye la de d.
2. **Ejecución:** decisión al cierre de d y ejecución en `o[d+1]`. El PnL es lineal,
   `q·(o[x] − o[e])`.
3. **Funding:** se pagan las liquidaciones de las aperturas e+1 … x. Los largos pagan con tasa > 0
   y los cortos cobran. Se valora a la marca de la apertura.
4. **Comisiones:** comisión y deslizamiento sobre el nocional negociado en `o[e]`; nada en las
   posiciones que la banda mantiene ni en los activos sin precio.
5. **Retiradas:** cierre al último cierre con comisión. Las rutas vectorial y de bucle coinciden
   (pruebas existentes: 11/11 pasan).
6. **Stops:** relleno al peor entre la apertura y el stop, con 3 pb. El cribado no los usa.
7. **Cuantiles transversales:** q·N por lado, sin solapamiento con N ≥ 6, 0,5 de bruto por lado y
   neutrales en dólares sobre el objetivo. Los signos de las 10 familias coinciden con su
   mecanismo.
8. **Agregación diaria:** cada vela se asigna al día UTC de su apertura y las comisiones a la vela
   de ejecución. El último día de entrenamiento usa precios hasta las 00:00 del día siguiente, que
   sigue dentro del embargo de 2 días.
9. **Walk-forward:**
   - sin fuga;
   - con 12 variantes de ruido, la tasa de falsos «pasa DEV» es 0,103 (A3.6);
   - pliegues DEV: 6 trimestres desde 2022-07-01;
   - pliegues SEL: [2024-01-08, 2024-04-01) … [2025-01-01, 2025-02-01).
10. **Estadística** frente a implementaciones independientes (A3):
    - Holm idéntico en 200 casos;
    - PBO CSCV idéntico (0,7714 con ruido y 0,0000 con señal), con el convenio de rango y logit de
      Bailey et al.;
    - DSR idéntico (0,054279);
    - `_phi_inv` con error < 1e-8 frente a scipy.
11. **Selección:**
    - solo evalúa las familias que pasaron DEV;
    - su panel termina el 2025-02-01, así que no toca la confirmación (≥ 2025-02-19);
    - el modo `exclude` recorta por `ts_open`/`ts`;
    - la ingesta es por meses completos (el día 28 de `end` no recorta).
12. **Datos reales de DEV para ETH y BTC** (A6):
    - 0 horas sin vela;
    - 2190 liquidaciones;
    - marcas de tiempo exactamente en la hora.
13. **Universo:** fijado con datos de 2021-12 e incluye retirados (LUNA): sin sesgo de
    supervivencia.

## Orden recomendado antes de ejecutar `--phase dev`
1. **Correcciones triviales:** H2, H6, H7 y H8.
2. **Correcciones de fondo:**
   - H3, con un informe de cobertura del funding de los 30 símbolos;
   - H4;
   - H5, que afecta a la fase de selección;
   - el rediseño del placebo (H1).
3. **Pruebas:** añadir una prueba por corrección a `tests/test_multi_engine.py`.
4. **Publicación:** publicar las correcciones antes del cribado y borrar `data/derived/m007/`.

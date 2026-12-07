# Prerregistro M008 — Carry cubierto spot–perpetuo

**Publicado el 2026-12-07, antes de calcular ningún resultado de estas familias y antes de abrir
ningún dato de confirmación.** Hipótesis formal: **H-020** en `knowledge/hypotheses/registry.jsonl`.

## 1. Pregunta y mecanismo
- **Pregunta:** ¿una cobertura LARGO spot + CORTO perpetuo del mismo activo deja un rendimiento
  neto positivo después de comisiones, deslizamiento y funding real? ¿Y elegir cuándo y en qué
  activos cubrirse (por funding o por prima) mejora a la cobertura pasiva?
- **Operación económica:**
  - se compra el activo en spot sin apalancamiento y se vende la misma cantidad en el perpetuo a
    1×, con margen aislado;
  - el precio se compensa y se cobra el funding que pagan los largos apalancados cuando el
    perpetuo cotiza por encima del índice.
- **No es arbitraje libre de riesgo.** Sus riesgos:
  - funding negativo, en el que pagan los cortos;
  - base (perpetuo − spot) desfavorable al cerrar;
  - liquidación del corto a 1× si el precio sube cerca de +90-99 % sin reponer margen;
  - retirada del perpetuo o del par spot;
  - riesgo del exchange (las dos patas están en Binance).
- **Por qué no repite M007:**
  - M7_XS_CARRY era una cartera de perpetuos largos y cortos entre activos distintos, con riesgo
    de precio relativo;
  - aquí cada cobertura es neutral al precio de su propio activo.
  - H-018 y M7_XS_CARRY siguen como observaciones independientes y no se mezclan con esta prueba.
- **Grado de libertad que se declara:** el mecanismo se eligió sabiendo que el funding fue en
  conjunto positivo en 2025-2026 para los activos de M007 (M7_XS_CARRY: +3,45 pb/día, p 0,16).
  - Por eso la confirmación es **fuera de activo** (activos nuevos), no fuera de tiempo: comparte
    periodo con M007.
  - La prueba realmente independiente es la prospectiva, desde el 2026-12-06.

## 2. Datos
- **Desarrollo (`U_dev`):** el universo M007 sin `1000SHIBUSDT`, que no tiene par spot 1:1. Son
  29 activos.
  - Perpetuos: velas de 1 h, funding y prima ya ingeridos en M007.
  - Spot: velas de 1 h, archivos mensuales de Binance Vision, 2022-01 … 2025-01
    (`experiments/m008_data.py`, registro `experiments/results/M008_inputs.json`).
  - **Regla de integridad:** un mes que no supera la verificación se ingiere aparte y se EXCLUYE,
    sin repararlo. Caso conocido: LUNAUSDT 2022-05 (colapso de Terra). El perpetuo LUNA se retiró
    ese mes y el símbolo spot pasó a otro token.
- **Confirmación (`U_new`):** 20 activos definidos por regla en `experiments/m008_universe.py`
  (`experiments/results/M008_universe.json`).
  - Perpetuo con datos en 2023-12 y 2024-12, y par spot USDT con datos en 2024-12.
  - Fuera de M007, sin BTC ni ETH, sin estables, índices ni contratos 1000×.
  - Los 20 de mayor volumen del perpetuo en 2024-12, un dato anterior a la confirmación.
  - Lista: SUI, HBAR, WLD, AAVE, TRX, XLM, UNI, ENS, ORDI, APT, BCH, TIA, ETC, ARB, ZEN, ALGO, FET,
    AGLD, RSR y XVG (todos USDT).
  - **Nunca abiertos en ventanas protegidas:** 0 accesos en `logs/holdout_access.jsonl`,
    comprobado el 2026-12-07.
  - Lo único consultado de ellos son filtros del exchange (tick, paso, mínimos). Ningún precio ni
    funding de 2025-2026.
- **Licencias:** Binance Vision solo para investigación (DEC-039). Para operar se re-deriva con la
  API oficial mediante el conector MCP de solo lectura.

## 3. Familias y variantes (31 en total; `src/oracle/futures/carry.py`)
- **Reglas comunes:**
  - decisión cada 8 h;
  - **elegible** = precio spot y perpetuo en la vela, funding conocido, ≥ 30 días cotizando y
    |perpetuo/spot − 1| ≤ 5 %;
  - cada cobertura activa pesa +0,5/K en spot y −0,5/K en el perpetuo, así que el bruto es ≤ 1
    (efectivo del spot + margen del perpetuo a 1×);
  - máquina de estados por par: entra si la puntuación ≥ umbral y sigue mientras sea ≥ umbral/2;
    se eligen como mucho las K de mayor puntuación.
- **M8_HEDGED_CARRY** (18 variantes):
  - puntuación = funding liquidado de las últimas H horas, anualizado;
  - H ∈ {24, 72, 168}, umbral ∈ {0,10; 0,20; 0,35} anual, K ∈ {3, 6}.
- **M8_PREMIUM_CONV** (12 variantes):
  - puntuación = media de la prima perpetuo/índice de las últimas Hp horas;
  - Hp ∈ {8, 24}, umbral ∈ {0,0005; 0,001; 0,002}, K ∈ {3, 6}.
- **M8_ALWAYS_HEDGED** (1 variante): todas las coberturas elegibles a la vez, con pesos iguales.
  Es la versión pasiva y compite como una familia más, sin selección.

## 4. Costes y motor (`src/oracle/futures/multi.py`)
- **Comisión por pata:** spot 0,10 % (taker VIP 0, sin descuento BNB) y perpetuo 0,05 %.
- **Deslizamiento por orden:** máx(1 pb, ½ tick / precio).
  - Ticks del exchange: `M007_production_specs.json`, `M008_spot_specs.json` y
    `M008_unew_spot_specs.json`.
  - Si se desconoce el tick, 1 pb.
- **Funding real** en cada liquidación, solo en la pata del perpetuo.
- **Huecos y retiradas:** se cierra al último cierre. Banda de reequilibrio del 25 % y bruto ≤ 1.

## 5. Desarrollo (`uv run --no-sync python experiments/m008_screen.py --phase dev`)
- **Panel:** 2022-01-01 … 2025-02-01.
- **Walk-forward por familia:**
  - 11 pliegues trimestrales 2022-07 … 2025-01;
  - entrenamiento creciente con al menos 90 días y 2 días de embargo;
  - la variante se elige por el mayor t de entrenamiento;
  - se cobra cada cambio de variante.
- **Métricas:**
  - media fuera de muestra en pb/día, t y p por bootstrap de bloques de 7 días;
  - pliegues positivos;
  - PBO (CSCV) en las familias con varias variantes;
  - Deflated Sharpe con 31 ensayos.
- **Elegible:** media > 0, PBO ≤ 0,5 (o una sola variante) y ≥ 6 de 11 pliegues positivos.
- **Pasa:** elegible y p ajustado por **Holm** < 0,05 entre las elegibles.
- **Principal:** la de mayor t entre las que pasan.
  - Si ninguna pasa, la elegible de mayor t es la «mejor candidata», cuyo máximo posible es
    PROMETEDORA.
  - Si ninguna es elegible, no se confirma nada y `U_new` queda intacto para otra prueba.
- **Alternativa:** ninguna dentro de esta prueba, porque las tres familias comparten mecanismo e
  instrumento. Una alternativa independiente tendría que venir de otro mecanismo con su propio
  prerregistro.
- **Placebo (solo si la elegida selecciona pares):** 50 repeticiones.
  - Cada par recibe la puntuación de otro par, con un mapa fijo por repetición, y conserva su
    propia elegibilidad y la misma máquina de estados.
  - Solo se permuta entre pares con datos en ≥ 90 % de las horas fuera de muestra, para no cambiar
    la exposición.
- **Diagnósticos descriptivos (no deciden nada):**
  - diferencia diaria frente a M8_ALWAYS_HEDGED en los mismos días;
  - sensibilidad de la variante a congelar a comisiones ×1,5 y ×2;
  - subida máxima del perpetuo durante cada cobertura (riesgo de liquidación del corto a 1×) y
    número de tramos por encima de +50 % y de +80 %;
  - descomposición en precio, funding y comisiones;
  - huella SHA-256 de todos los conjuntos de datos usados.

## 6. Congelamiento (`--phase freeze`)
- **Variante congelada:** la de mayor t de entrenamiento con todo lo anterior a 2025-01-30, es
  decir, la que el walk-forward elegiría al final.
- **Archivo:** `config/strategies/m008_frozen.json`, con:
  - el universo de confirmación y la ventana;
  - los costes;
  - el SHA-256 del código ejecutado, del resultado de desarrollo y de sus datos.
- **Se publica en GitHub antes de descargar ningún dato de confirmación.**

## 7. Confirmación única (`--phase confirm`)
- **Ingesta auditada de `U_new`:**
  - perpetuos (velas, funding, prima) y spot, 2024-11 … 2026-11;
  - en modo `allow_only` con las ventanas CONFIRMATION_RESERVE_2025 y HISTORICAL_BLIND_HOLDOUT y
    el motivo registrado.
- **Simulación:**
  - decisiones del 2025-02-19 al 2026-12-01;
  - el calentamiento desde 2024-11-01 solo sirve para la puntuación y la antigüedad.
- **Veredicto:** **CONFIRMADA** si la media diaria neta > 0 y p < 0,05 (un único contraste).
- **Se informa aparte:**
  - 2025, 2026-H1 y 2026-H2;
  - la cobertura pasiva sobre `U_new` y la diferencia frente a ella;
  - comisiones ×1,5 y ×2;
  - la subida máxima de la pata corta;
  - la huella de los datos.
- **No se tocan** la exclusión 2026-12-01…06 ni el periodo prospectivo desde el 2026-12-06.
- El guion se niega a ejecutarse si el código cambió desde el congelamiento o si la confirmación ya
  existe.

## 8. Consecuencias fijadas de antemano (encargo §XIV)
- **A, CANDIDATA CON VENTAJA VALIDADA:** CONFIRMADA y la familia pasó Holm en desarrollo.
  - Se entregan parámetros y capital, y se pasa a un piloto controlado en paper/DEMO.
  - El dinero real sigue deshabilitado por código y depende solo del usuario.
- **B, CANDIDATA PROMETEDORA:** CONFIRMADA siendo «mejor candidata», o elegible sin confirmar con
  media > 0. Queda implementada en paper trading.
- **C, SIN VENTAJA DEMOSTRADA:** NO CONFIRMADA, o nada elegible.
  - Se presenta el hallazgo de mayor potencial y el trabajo prospectivo necesario.
- **Capital:** solo se calcula «recomendado» para una estrategia en A o B. Nunca se recomienda un
  depósito sin evidencia suficiente.
- **Prohibido** ajustar nada después de ver la confirmación. Cualquier idea posterior es una
  hipótesis nueva para el periodo prospectivo.

# Prerregistro — EXP-0009 (Misión 006): descubrimiento de estrategias de FUTUROS en DEV

**Escrito y publicado antes de ejecutar el cribado.** Fecha: 2026-12-06. El código que lo implementa
(`src/oracle/futures/lab.py`, `hypotheses.py`, `ml.py`, `experiments/exp_0009_dev_screen.py`) se
publica en el mismo commit; su SHA-256 queda en `experiments/results/EXP-0009_dev_screen.json`.

## 1. Gobernanza de datos (verificada en `config/settings.yaml` y `logs/holdout_access.jsonl`)

| Tramo | Uso en la Misión 006 | Estado |
|---|---|---|
| DEV 2022-01-01 … 2023-12-31 | **Descubrimiento** (este experimento) | Ya usado en EXP-0005 y EXP-0008 para OTRAS familias |
| 2024-01-08 … 2025-02-18 | **Selección** (EXP-0010) | Visto en EXP-0006 y EXP-0008 (de forma descriptiva) |
| Reserva 2025 (2025-02-19 … 2025-12-31) | **Selección** (EXP-0010), con acceso auditado | Abierta en EXP-0007/0008: **no** vale como confirmación |
| Holdout 2026-01-01 … 2026-12-01 | **Confirmación única** de la estrategia CONGELADA y publicada | Intacto. Se informa por separado 2026-H1 (posible conocimiento previo del investigador) y 2026-H2 |
| Semana sandbox 2024-W01, exclusión 2026-12-01…06 | No se usan | Protegidos |

## 2. Datos y costes
- **Datos:** perpetuos ETHUSDT (principal) y BTCUSDT de Binance Vision.
  - **Velas de 1 h**, con volumen tomador comprador, número de operaciones y funding liquidado.
  - **Prima** perpetuo/índice de 1 h.
  - **Posicionamiento** cada 5 min: OI, ratios largo/corto global y de grandes operadores. Se usa
    con 5 min de retraso.
  - **Activo de contexto:** BTC para ETH y ETH para BTC.
- **Costes:**
  - comisión taker de 5 pb por lado (tarifa real de la cuenta, verificada por la API de producción);
  - deslizamiento de 1 pb por lado y de 3 pb en stops;
  - funding real liquidado durante la tenencia (al decidir solo se usa un funding liquidado ≥ 60 s antes).
- **Ejecución simulada:**
  - decisión al cierre de la vela y entrada en la apertura siguiente;
  - salida al cierre de la vela i + h;
  - sin solape de operaciones; huecos de datos dentro de la tenencia → no se opera.

## 3. Hipótesis (familias, rejillas y horizontes FIJOS)
H-018 FUNDING_CROWD, H-019 PREMIUM_REV, H-020 OI_PRICE, H-021 LIQ_CASCADE, H-022 TAKER_FLOW,
H-023 EFFICIENT_TREND, H-024 SQUEEZE, H-025 SEASONAL_HOUR, H-026 FUNDING_SETTLE, H-027 LEAD_LAG,
H-028 VARIANCE_RATIO: definiciones, mecanismos y rejillas en `src/oracle/futures/hypotheses.py`
(290 variantes). Además:
- **H-029 GBM:** LightGBM con 27 variables causales, h ∈ {8, 24}, umbral τ ∈ {0,55; 0,60; 0,65}
  elegido en una validación interna temporal (`src/oracle/futures/ml.py`).
- **Referencia:** siempre largo (h = 24).

## 4. Protocolo de descubrimiento (DEV)
- **Pliegues:** trimestrales de 2022-07 a 2023-12 (6), con entrenamiento expansivo desde 2022-01-01
  y embargo de 2 días.
- **Elección dentro de la familia, en cada pliegue:** la variante con mayor t de la media neta por
  operación entre las operaciones que terminan antes del pliegue menos el embargo (mínimo 20). Se
  aplica al pliegue. El resultado de la familia es su concatenación fuera de muestra (OOF), **no** el
  del mejor parámetro a posteriori.
- **Pasa el cribado DEV** una familia × activo que cumpla todo lo siguiente:
  1. al menos 30 operaciones OOF;
  2. media neta OOF > 0 y total neto OOF > 0;
  3. p < 0,10 (unilateral, bootstrap de bloques de 7 días sobre el PnL diario OOF);
  4. al menos 4 de 6 pliegues positivos.

  El cribado es deliberadamente permisivo: la multiplicidad se controla en la selección y en la
  confirmación.

## 5. Etapas siguientes (fijadas ahora)
- **Selección (EXP-0010, 2024-01-08 … 2025-12-31):** las familias que pasen siguen el mismo
  walk-forward con 8 pliegues trimestrales (entrenamiento expansivo desde 2022-01).
  - **Pasa** si: media neta OOF > 0; p de Holm < 0,05 sobre las familias × activo que avanzaron;
    ≥ 5 de 8 trimestres positivos; ≥ 40 operaciones.
  - **Principal:** la de mayor Sharpe diario OOF entre las que pasen, con preferencia por ETHUSDT.
  - **Alternativa:** solo si también pasa y la correlación de su PnL diario con la principal es < 0,3.
- **Congelamiento:** variante final = la que la regla de elección escoge con los datos anteriores a
  2026-01-01. Se publican reglas, parámetros y huellas antes de abrir el holdout.
- **Confirmación (holdout 2026):** una sola evaluación de la estrategia congelada.
  - **CONFIRMADA** si la media neta por operación es > 0 y p < 0,05 (unilateral, bootstrap del PnL
    diario).
  - Se informan aparte 2026-H1 y 2026-H2.
- **Si nada pasa:** no se declara ganadora. Se entrega la mejor candidata implementada, con el
  motivo exacto por el que no alcanza los criterios.

## 6. Adenda (2026-12-06, publicada ANTES de ejecutar el cribado)
Antes de ver resultado alguno se añaden tres familias, motivadas por la revisión de literatura del
agente A: la tendencia diaria y semanal es el mecanismo con más evidencia tras costes, y el efecto
de 24 h tras un funding muy negativo está documentado en BTCUSDT.
- **H-030 DAILY_TSMOM:** decisión diaria con el rendimiento de L ∈ {14, 28, 56} días y filtro
  z0 ∈ {0; 0,5}; h ∈ {24, 72, 168} h.
- **H-031 FUNDING_NEG:** largo si el funding está en el percentil ≤ {5, 10, 20} % de 180 días;
  h ∈ {24, 48}.
- **H-032 DAILY_DONCHIAN:** ruptura de N ∈ {20, 55} días; h ∈ {72, 168}.

Las reglas de cribado, selección y confirmación no cambian.

**Motivo adicional (derechos de datos):** los términos de Binance Vision (§2.4 y §4.2) rigen
también los modelos e indicadores derivados de sus datos y prohíben usarlos para operar en vivo.
Una estrategia que vaya a operarse deberá re-derivarse con datos de la API oficial (o de un
proveedor con licencia). Con barras diarias, esa re-derivación es barata.

## 7. Correcciones de la auditoría adversarial (agente D), ANTES de ejecutar el cribado
La auditoría independiente del código encontró, sin datos reales, sesgos que se corrigen antes de
ver ningún resultado:
1. **PnL lineal del contrato USDT-M:** `lado·(salida/entrada − 1)`. El rendimiento logarítmico
   inflaba los cortos y castigaba los largos en unos x²/2, creciendo con la tenencia.
2. **Funding en la salida:** también se cobra la liquidación en el instante de salida por horizonte
   (el motor cierra después de ella). La del instante de entrada no se cobra.
3. **Solapes entre pliegues:** se descartan las operaciones que empiezan antes de que termine la
   anterior conservada.
4. **Huecos y antigüedad:** la eficiencia y el ratio de varianzas no rellenan huecos. Un funding
   con más de 9 h o un posicionamiento con más de 1 h de antigüedad cuentan como ausentes.
5. **H-029:** se predice con el mismo modelo sobre el que se ajustaron τ y la calibración. Usa 28
   variables.
6. **H-029 no es elegible como principal:** un modelo ajustado con datos de Vision no puede
   operarse (DEC-039) y EXP-0011 solo evalúa reglas. Se criba como evidencia.
7. **Alternativa:** se aplica la regla correlación < 0,3 del §5 y también se congela.
8. **Stop de protección:**
   - la estrategia congelada lleva un stop de k × ATR24, con k el menor de {4, 6, 8, 10, 15} con el
     que salta en ≤ 5 % de las operaciones de DEV de la variante congelada;
   - EXP-0011 evalúa la estrategia CON ese stop, que es la misma que opera el motor;
   - la robustez informa su efecto en selección;
   - el motor se niega a arrancar si la familia necesita insumos o historia que no tiene.
9. **EXP-0011:** valida el archivo congelado antes de abrir el holdout, fija los costes y exige que
   coincida con lo congelado por EXP-0010.
10. **Datos:** desde 2024-03-04 las filas diarias de `metrics` llegan desordenadas, sin duplicados.
    Se ordenan por marca de tiempo (DEC-040).

## 8. Corrección de datos tras la primera ejecución del cribado de ETH (registrada)
La primera ejecución del cribado de ETH (`8b0e44e`…`bd4116a`) se guarda íntegra en
`experiments/results/EXP-0009_dev_screen_run1_oi_zero_bug.json`.
- **Qué falló:** el origen publica tramos con OI = 0 (cortes del proveedor: 143 filas en DEV, 18
  días en 2022-2025). Con ellos, `ln(OI_t/OI_{t-k})` vale ±∞, lo que rompía H-020 (casi sin señales)
  y podía crear «caídas de OI» falsas en H-021 y en las variables de OI del modelo H-029.
- **Corrección:** un OI o una ratio ≤ 0 cuenta como ausente, sin rellenar (hay prueba).
- **Ejecución corregida:** se repite el cribado de ETH con todas las familias. Las que no usan OI
  deben reproducir exactamente sus cifras, lo que sirve además de control de determinismo.
- **Regla:** cada familia se juzga con la ejecución corregida. Para H-020, H-021 y H-029 de ETH se
  informan las dos.
- **H-032:** sus 0 operaciones no son un error. Solo hubo 9 días con señal en DEV, por debajo del
  mínimo de 20 operaciones de entrenamiento: la familia no es evaluable con este protocolo.

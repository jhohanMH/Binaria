# Prerregistro — Misión 007: descubrimiento multiactivo de carteras en perpetuos USDⓈ-M

**Publicado el 2026-12-06, antes de descargar los datos de rendimiento del universo y antes de
evaluar ninguna estrategia multiactivo.** Las familias definitivas se fijan en una adenda (§6),
publicada antes del cribado oficial.

## 1. Qué cambia respecto a M006
- **Lo que no funcionó (no se repite):** las reglas de un solo activo en ETH y BTC fallaron fuera
  de muestra:
  - SR-01 (H-016);
  - H-018 en selección;
  - H-023 en el holdout ETH 2026, que queda usado.
- **Muestra:** M007 amplía a un **universo de 30 perpetuos** sin sesgo de supervivencia, que
  multiplica la muestra.
- **Estrategias:** **carteras** transversales y de serie temporal, muchas neutrales al mercado,
  reequilibradas cada 8, 24, 72 o 168 h.
- **Contraste:** el cribado se hace a nivel de familia, agregando todos los activos, lo que da
  mucha más potencia que el contraste de un solo activo.

## 2. Universo (regla fijada antes de ver rendimientos: `experiments/m007_universe.py`)
1. **Candidatos:** todos los perpetuos USDT de Binance Vision, incluidos los ya retirados.
   - Sin bases estables: USDC, BUSD, TUSD, USDP, DAI, FDUSD, USDE, PYUSD, EUR, GBP.
   - Sin índices: BTCDOMUSDT, DEFIUSDT.
2. **Antigüedad y calidad:** deben tener el archivo de velas de 1 h de **2021-12** (cotizaban antes
   de DEV), con ≥ 700 de 744 velas.
3. **Liquidez:** los **30 de mayor volumen en USDT de 2021-12**.
   - Solo se leen datos anteriores a la muestra: ningún rendimiento posterior a 2021.
- **Retiradas:** un activo retirado sigue en el backtest hasta su último dato y la posición se cierra
  a su último cierre.
- **Diferenciales y profundidad:** no hay historia de libro para 2021, así que no entran en la
  regla. Se miden en vivo con el conector y solo condicionan la operativa (§8), no la investigación.

## 3. Ventanas
| Tramo | Fechas | Uso |
|---|---|---|
| DEV | 2022-01-01 … 2023-12-31 | descubrir; walk-forward interno |
| SELECCIÓN | 2024-01-08 … 2025-01-31 | primera prueba fuera de muestra; la semana sandbox 2024-W01 queda excluida |
| CONFIRMACIÓN | 2025-02-19 … 2026-12-01 | prueba única de lo congelado, **solo con el universo sin BTC ni ETH** |

- **Verificación de la confirmación** (`logs/holdout_access.jsonl`, 292 accesos registrados): las
  ventanas protegidas CONFIRMATION_RESERVE_2025 e HISTORICAL_BLIND_HOLDOUT solo se abrieron para
  BTC y ETH (spot y perpetuo).
  - Para los demás activos, ningún proceso de ORACLE ha leído 2025-02-19 … 2026-12-01.
  - BTC y ETH quedan fuera del panel de confirmación, ni como activos ni como variables.
- **Calentamiento:** usa datos de 2024-12 a 2025-02-18 (sin ventana protegida).
- **Sub-tramos informados:**
  - 2025-02-19 … 2025-12-31;
  - 2026-01 … 2026-06;
  - 2026-07 … 2026-11, posterior al corte de conocimiento del modelo.
- **Advertencia:** el investigador conoce la caída de ETH de 2026 (M006). Las estrategias neutrales
  al mercado son menos sensibles a ese conocimiento que las direccionales.

## 4. Motor y costes (`src/oracle/futures/multi.py`, con pruebas)
- **Ejecución:** decisión al cierre de la vela y ejecución a mercado en la apertura siguiente.
- **PnL:** lineal USDT-M con cantidades constantes entre reequilibrios. Capital fijo, sin
  reinversión.
- **Costes:**
  - comisión taker 0,05 % por lado y deslizamiento 0,01 % por lado; stops 0,03 %;
  - funding real liquidado: se pagan las liquidaciones posteriores a la apertura de entrada y hasta
    la de salida, inclusive.
- **Exposición:** bruta ≤ 1×; el motor rechaza más.
- **Banda de no negociación** del 25 % del peso, para evitar microajustes.
- **Retiradas:** cierre al último precio.

## 5. Protocolo estadístico
- **Cribado en DEV, por familia:**
  - pliegues trimestrales desde 2022-07 (6 pliegues);
  - entrenamiento creciente desde 2022-01-01, con 2 días de embargo y ≥ 90 días de entrenamiento;
  - la variante se elige por el mayor t del PnL diario de entrenamiento;
  - el resultado es el PnL diario fuera de muestra concatenado.
  - **Pasa** si: media > 0, p < 0,10 (bootstrap de bloques de 7 días) y ≥ 4 de 6 pliegues
    positivos.
- **Selección:** el walk-forward sigue en 2024-01-08 … 2025-01-31, con entrenamiento creciente
  desde 2022.
  - Solo para las familias que pasan el cribado.
  - **Pasa** si:
    - media > 0;
    - p de Holm < 0,05 entre esas familias;
    - **PBO ≤ 0,5** (CSCV sobre las variantes de la familia en DEV + SELECCIÓN).
  - Se informan también el Deflated Sharpe, el beta frente al mercado del universo y el placebo.
- **Si ninguna pasa la selección:** la mejor candidata es la familia que pasó el cribado con mayor
  t de selección y media > 0. Se congela y confirma igualmente, pero el resultado máximo posible es
  «PROMETEDORA».
- **Principal y alternativa:**
  - como mucho dos familias, y la alternativa solo si la correlación del PnL diario de selección
    con la principal es < 0,3;
  - Holm sobre las congeladas en la confirmación.
- **Congelamiento:** la variante que elige la regla del walk-forward con todo lo anterior a
  2025-01-31, menos el embargo. Se publica antes de descargar la confirmación.
- **Confirmación única:** **CONFIRMADA** si la media diaria neta es > 0 y p < 0,05 (Holm si son dos
  estrategias). Se informa la referencia «largo en todo el universo» sobre los mismos activos.

## 6. Familias
- **Lista inicial** (`src/oracle/futures/multi_families.py`, 10 familias y 102 variantes):
  - momentum transversal;
  - reversión transversal;
  - carry de funding;
  - prima perpetuo/índice;
  - tendencia diversificada;
  - baja volatilidad;
  - reversión residual;
  - presión tomadora;
  - choque de volumen;
  - H-018 generalizada.
- **Ampliación:** los especialistas (literatura, funding, aprendizaje automático, relaciones entre
  activos, microestructura) pueden proponer familias explorando solo DEV.
- **Adenda:** la lista definitiva, con todas sus variantes, se publica en una adenda antes del
  cribado oficial. Toda variante probada queda registrada.

## 7. Resultado posible (encargo M007 §14)
- **A, VALIDADA:** confirmada y viable con el capital calculado.
- **B, PROMETEDORA:** evidencia favorable sin confirmación significativa. Se deja en paper trading.
- **C, SIN VENTAJA:** se elige la de mayor potencial para observación, sin presentarla como
  ganadora.
- **En ningún caso** se habilita dinero real desde la investigación: hace falta la prueba en
  Demo/paper y la decisión explícita del usuario.

## 8. Capital (obligatorio)
- **Base:** filtros de producción de cada activo (conector, solo lectura).
- **Regla de riesgo:** 1 % de riesgo objetivo y 1,5 % de techo hasta el stop por posición, a 1×.
- **Abstención:** si la orden mínima obliga a superar el techo, el sistema se abstiene.
- **Capitales evaluados:** 50, 100, 150, 200, 250, 300, 500, 750 y 1000 USDT.
- **Cifras que se calculan:** capital mínimo técnico, mínimo por riesgo, recomendado y el de mejor
  relación coste/riesgo.
- **Prohibido:** martingala y apalancamiento para compensar.

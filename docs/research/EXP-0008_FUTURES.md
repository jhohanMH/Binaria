# EXP-0008 — Futuros perpetuos USDⓈ-M: selección de estrategia y validación económica

**Fecha:** 2026-12-06 · **Estado:** cerrado · **Resultado:** ninguna estrategia con expectativa neta
positiva demostrada → decisión de lanzamiento **NOT READY** (`docs/LAUNCH_DECISION.md`).

## 0. Pregunta, datos y costes

**Pregunta.** ¿Puede alguna estrategia operarse con beneficio neto en Binance USDⓈ-M (ETHUSDT y, como
secundario, BTCUSDT) con 50 USDT? El resultado de un futuro es variable: hay que pagar comisiones,
funding y deslizamiento. Se estudian dos fuentes de estrategia:
- las señales binarias confirmadas (C13, C20, C25 y C12 como referencia);
- familias nativas de futuros: tendencia, ruptura y reversión.

**Datos (Binance Vision, licencia CC BY-NC-SA, uso de investigación).** Velas de 1 h y funding de
perpetuos, de 2022-01 a 2025-12:
- ETHUSDT: velas `real_bars.ETHUSDT_PERP.8612c003f012099a` (35.064 filas), funding
  `real_funding.ETHUSDT_PERP.4bcd323066bc53e2` (4.383 filas);
- BTCUSDT: velas `real_bars.BTCUSDT_PERP.fdcc0f042780cd12`, funding
  `real_funding.BTCUSDT_PERP.3b277cf052d57c88`.

Ingesta en `experiments/exp_0008_build_inputs.py`, con acceso auditado a la reserva 2025 y el motivo
registrado. El descubrimiento solo usa DEV (2022-01-01 … 2023-12-31). El holdout 2026 no se tocó.

**Modelo de costes** (`src/oracle/futures/backtest.py`, 6 pruebas):
- comisión taker de 5 pb por lado (tarifa de referencia VIP 0);
- deslizamiento de 1 pb en órdenes a mercado y 3 pb en stops;
- funding histórico real, aplicado a quien tiene posición en el instante de liquidación.

**Reglas comunes:**
- la decisión se toma al cierre de la vela y se ejecuta en la apertura de la siguiente;
- stop de 3 × ATR relativo de 24 h desde la entrada;
- tras un stop no se reentra hasta que cambie la señal.

**Unidades.** «Total» es la suma de los rendimientos netos por operación sobre el nocional (1 = 100 %
del nocional). Con 50 USDT y un nocional de unos 20 USDT, el efecto sobre el capital es del orden de
0,4 veces esa cifra.

## 1. Las señales binarias confirmadas, operadas como futuros

Se aplica cada señal tal como quedó congelada, abriendo a mercado y cerrando a los 15 min. Son las
mismas variables y modelos de EXP-0005/6/7: los artefactos se cargan con verificación SHA-256 y no se
ajusta nada (`experiments/exp_0008_binary_signals_as_futures.py`). Los precios son velas spot de
1 min, como aproximación al perpetuo.

| Señal | Periodo | n | Acierto | Media bruta (pb) | Mediana | p10 / p90 | Neta a 10 pb | Neta a 7 pb |
|---|---|---|---|---|---|---|---|---|
| C12 | DEV | 3.304 | 59,4 % | +0,91 | +3,02 | −23,8 / +24,1 | −9,09 | −6,09 |
| C12 | 2024 | 2.204 | 58,4 % | +0,98 | +4,68 | −32,4 / +31,5 | −9,02 | −6,02 |
| C12 | 2025R | 1.940 | 56,1 % | +0,60 | +2,32 | −24,6 / +24,6 | −9,40 | −6,40 |
| C13 | DEV | 633 | 60,5 % | +0,62 | +4,35 | −39,9 / +34,2 | −9,38 | −6,38 |
| C13 | 2024 | 361 | 60,9 % | −2,78 | +7,56 | −47,8 / +44,0 | −12,78 | −9,78 |
| C13 | 2025R | 271 | 62,7 % | +5,98 | +9,36 | −48,0 / +60,2 | −4,02 | −1,02 |
| C20 | DEV | 430 | 65,3 % | +3,71 | +4,38 | −14,0 / +22,3 | −6,29 | −3,29 |
| C20 | 2024 | 493 | 62,7 % | +2,74 | +4,83 | −26,1 / +30,2 | −7,26 | −4,26 |
| C20 | 2025R | 481 | 60,9 % | +2,67 | +3,18 | −20,1 / +24,2 | −7,33 | −4,33 |
| C25 | DEV | 3.482 | 61,3 % | +2,78 | +4,01 | −25,7 / +33,4 | −7,22 | −4,22 |
| C25 | 2024 | 2.415 | 58,0 % | +2,07 | +5,30 | −41,1 / +41,6 | −7,93 | −4,93 |
| C25 | 2025R | 2.380 | 57,8 % | +2,76 | +5,67 | −44,3 / +47,5 | −7,24 | −4,24 |

**Lectura.** El acierto (56–65 %) es real, pero el movimiento firmado medio es de 0,6–6 pb, menor
que el coste de ida y vuelta: 10 pb taker/taker o 7 pb maker/taker, sin contar el deslizamiento. Una
binaria paga por acertar la dirección; un futuro paga por la magnitud. **La ventaja confirmada no
sobrevive a los costes de un futuro en ningún periodo.**

**Entrada maker** (`experiments/exp_0008_maker_entry_check.py`): orden límite al cierre de la señal,
que solo cuenta como ejecutada si el precio cruza el límite en al menos 1 tick. Coste: maker 2 pb +
taker 5 pb + 1 pb de deslizamiento de salida = 8 pb.

| Señal | Periodo | Ejecutadas | Bruta si ejecutada (pb) | Neta (pb) | Bruta de las NO ejecutadas |
|---|---|---|---|---|---|
| C20 | DEV / 2024 / 2025R | 76 % / 73 % / 67 % | +3,18 / +2,86 / +1,78 | −4,82 / −5,14 / −6,22 | +5,44 / +2,40 / +4,53 |
| C25 | DEV / 2024 / 2025R | 88 % / 86 % / 86 % | +2,09 / +0,83 / +1,79 | −5,91 / −7,17 / −6,21 | +7,60 / +9,98 / +8,89 |

Las órdenes que no se ejecutan son justo las que más habrían ganado (**selección adversa**): la
entrada maker no rescata la señal.

## 2. Estrategias nativas de futuros: descubrimiento en DEV con walk-forward

`experiments/exp_0008_futures_discovery.py`; resultado en `experiments/results/EXP-0008_discovery.json`.
- **Familias y rejillas** (20 configuraciones, fijadas antes de ejecutar):
  - **TSMOM:** rendimiento de L h ∈ {24, 72, 168}, decisión cada H h ∈ {4, 24}, umbral z0 ∈ {0, 0,5} σ√L;
  - **DONCHIAN:** ruptura de N h ∈ {24, 48, 96, 168} con salida a N/2;
  - **RANGE_REV:** reversión de rango, θ ∈ {0,05, 0,10}, H ∈ {1, 4}.
- **Walk-forward:** pliegues trimestrales de 2022T3 a 2023T4 con embargo de 1 día. En cada pliegue se
  elige la configuración de mayor Sharpe en el entrenamiento y se evalúa fuera de muestra (OOF).
- **Regla de candidata** (fijada antes de ejecutar): Sharpe OOF ≥ 0,5, total OOF > 0 y al menos 4 de 6
  trimestres positivos.

| Familia | ETH: total OOF | ETH: Sharpe OOF | ETH: máx. DD | BTC: total OOF | BTC: Sharpe OOF | BTC: máx. DD | ¿Candidata? |
|---|---|---|---|---|---|---|---|
| TSMOM | −0,135 | −0,17 | 0,82 | −0,063 | −0,11 | 0,59 | No |
| DONCHIAN | −0,490 | −0,91 | 0,51 | −0,217 | −0,50 | 0,40 | No |
| RANGE_REV | −1,076 | −3,31 | 1,11 | −0,757 | −3,29 | 0,76 | No |

**Ninguna candidata.** Las mejores configuraciones dentro de la muestra, como referencia (sesgadas
por la selección):

| Configuración | Total DEV | Sharpe | Operaciones | Acierto | Media neta | Mediana neta |
|---|---|---|---|---|---|---|
| ETH TSMOM[L=72, H=24, z0=0] | +0,822 | 0,68 | 205 | 29 % | +40 pb | −157 pb |
| BTC TSMOM[L=72, H=24, z0=0,5] | +0,617 | 0,83 | 157 | 34 % | +39 pb | −90 pb |

Es el perfil típico de una estrategia de tendencia: muchas pérdidas pequeñas y pocas ganancias grandes.
Elegir la mejor configuración a posteriori no se sostiene fuera de muestra: el walk-forward de la
familia TSMOM es negativo en los dos activos.

## 3. Datos no usados para la selección

`experiments/exp_0008_descriptive_recent.py`; resultado en
`experiments/results/EXP-0008_descriptive_recent.json`.
- **Configuración evaluada:** la mejor de DEV dentro de la muestra para cada activo. Se evalúa de forma
  descriptiva, porque no cumplió la regla de candidata.
- **Periodos:**
  - 2024-01-08 … 2024-12-31 (se excluye la semana sandbox);
  - 2025-01-01 … 2025-02-18, con acceso `exclude`.
- **IC 95 %:** de la media diaria, con bootstrap de bloques de 7 días.

| Activo · periodo | Total | Sharpe | Máx. DD | Operaciones | Media/op | IC 95 % media diaria |
|---|---|---|---|---|---|---|
| ETH · 2024 | +0,207 | 0,37 | 0,76 | 103 | +21 pb | [−0,0022, +0,0040] (incluye 0) |
| ETH · 2025 ene–feb | −0,313 | −4,56 | 0,41 | 19 | −168 pb | [−0,0132, −0,0006] |
| BTC · 2024 | −0,190 | −0,50 | 0,59 | 87 | −22 pb | [−0,0024, +0,0016] |
| BTC · 2025 ene–feb | −0,096 | −3,17 | 0,12 | 11 | −87 pb | [−0,0043, −0,0006] |

**Lectura.** El único tramo positivo (ETH 2024) tiene un IC que incluye cero, y el tramo siguiente es
claramente negativo. No hay una expectativa neta positiva demostrada.

**Datos no usados:**
- **Reserva 2025 posterior al 18-02 para futuros:** no se evaluó. El intento de leerla junto con la
  semana sandbox fue denegado por el control de acceso del entorno, y no se buscó otra vía.
- **Holdout 2026:** requiere autorización expresa del usuario.

Ninguno de los dos cambiaría la decisión. Con la regla fijada, un resultado positivo en un solo
periodo no compensa un walk-forward negativo. Cualquier estrategia nueva debe descubrirse en DEV y
confirmarse en datos posteriores a su congelamiento.

## 4. Capital de 50 USDT

`experiments/exp_0008_capital_analysis.py` → `experiments/results/EXP-0008_capital_50usdt.json`.
- **Filtros:** los de Binance Futures Testnet a 2026-12-06:
  - ETHUSDT: tick 0,01, paso 0,001 y nocional mínimo 20 USDT;
  - BTCUSDT: tick 0,10, paso 0,0001 y nocional mínimo 50 USDT.
  Los de producción no se pudieron leer desde el entorno de desarrollo (HTTP 451): el motor los lee al
  arrancar.
- **Reglas:** 1×, riesgo objetivo del 1 %, máximo 1,5 % y nocional ≤ 50 % del capital.

| Símbolo | Precio | Stop 2,0 % | Stop 2,7 % | Stop 3,1 % | Stop 3,5 % | Stop 4,0 % | Capital para el 1 % exacto (stop 2,7–3,5 %) |
|---|---|---|---|---|---|---|---|
| ETHUSDT | 1.400 | 0,017 ETH, 1,00 % | 0,015, 1,18 % | 0,015, 1,34 % | **se abstiene** (1,51 %) | se abstiene | 59–76 USDT |
| ETHUSDT | 2.500 | 0,010, 1,05 % | 0,008, 1,12 % | 0,008, 1,28 % | 0,008, 1,44 % | **se abstiene** | 56–72 USDT |
| ETHUSDT | 4.000 | 0,006, 1,01 % | 0,005, 1,12 % | 0,005, 1,28 % | 0,005, 1,44 % | **se abstiene** | 56–72 USDT |
| BTCUSDT | 45.000–90.000 | **incompatible** | incompatible | incompatible | incompatible | incompatible | 151–194 USDT |

**Conclusiones sobre el capital:**
- **ETHUSDT es compatible con 50 USDT.** El mínimo de 20 USDT fija el tamaño, así que el riesgo real es
  del 1,0–1,5 %, no del 1 % exacto, y el motor se abstiene cuando el stop supera ~3,5 %. Para respetar
  el 1 % exacto con los stops habituales (2,7–3,5 %) harían falta 56–76 USDT, y unos 100–110 USDT con
  stops del 5 %.
- **BTCUSDT es incompatible.** El mínimo de 50 USDT equivale al 100 % del capital, está prohibido usar
  todo el capital en una posición y el riesgo sería del 2,3–4,4 %. Para el 1 % harían falta ≥ 108 USDT
  con stops del 1,5 %, y 151–194 USDT con los stops habituales.
- **Lo que no se usa:** 1× siempre, sin martingala y sin apalancamiento para compensar. El motor fija 1×
  y margen aislado al arrancar.

## 5. Parámetros de Binance: qué está verificado y qué no

| Parámetro | Valor usado | Fuente / estado |
|---|---|---|
| Filtros (tick, paso, mínimos, PERCENT_PRICE) | Testnet 2026-12-06 | ✅ verificado en testnet con el conector oficial. Producción: el motor la lee al arrancar (HTTP 451 desde el entorno de desarrollo) |
| Comisiones | 0,05 % taker / 0,02 % maker (referencia VIP 0) | ⚠️ referencia, no verificada contra la tabla oficial vigente. El motor lee la tarifa real con `GET /fapi/v1/commissionRate`. Con descuento BNB, la comisión se paga en BNB y el motor la informa aparte |
| Funding | Histórico real (Binance Vision) | ✅ histórico. En real: historial de ingresos `FUNDING_FEE`. El intervalo (normalmente 8 h) puede cambiar: verificar en la app |
| Precio de disparo del stop | Precio de marca (`MARK_PRICE`) con `priceProtect` | ✅ conforme a la documentación de órdenes algorítmicas (`/fapi/v1/algoOrder`, obligatorio desde 2025-12-09) |
| Deslizamiento | 1 pb a mercado, 3 pb en stops (supuesto) | ⚠️ supuesto. El motor mide el real (`slippage_bps` en el diario) |
| Elegibilidad regional | — | ⚠️ La API respondió 451 («restricted location», cláusula «b. Eligibility») desde el entorno de desarrollo. El usuario debe confirmar que su país y su cuenta pueden operar futuros |

## 6. Reproducibilidad
Todos los scripts de EXP-0008 se reejecutaron y sus resultados coinciden con los publicados:
- **descubrimiento y evaluación reciente:** sobre el commit limpio `2db5a27`, cifras idénticas;
- **señales binarias como futuros y entrada maker:** dos veces, JSON idénticos byte a byte.

Los artefactos congelados de EXP-0006/0007 se cargan con verificación SHA-256.

## 7. Conclusión

- Las tres señales confirmadas para binarias **no tienen ventaja neta como futuros**.
- Las familias nativas de tendencia, ruptura y reversión **no superan el walk-forward**.
- La mejor configuración a posteriori es **inestable** en datos posteriores.

No hay una estrategia de futuros con expectativa neta positiva demostrada. La infraestructura de
ejecución existe y está probada; la estrategia no. Decisión: **NOT READY**.

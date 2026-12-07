# M008 — Auditoría crítica de M007 y mapa de limitaciones de datos

**Fecha:** 2026-12-07.

**Alcance:** lo que M007 pudo y no pudo ver, y si alguna limitación podría estar ocultando una
ventaja. No repite la auditoría de procedimiento (`M007_AUDIT_FINAL.md`), que no halló fallos
críticos ni mayores.

## 1. Lo que M007 estableció (no se re-litiga)
- **Cribado:** 14 familias y 126 variantes en 30 perpetuos, 2022-2025, sin sesgo de supervivencia.
- **Ninguna familia pasó Holm.** M7_XS_PREMIUM pasó DEV y falló en selección (PBO 0,60).
- **M7_XS_CARRY:**
  - mejor candidata de la ronda 2;
  - confirmación única: +3,45 pb/día, p = 0,162, **NO CONFIRMADA**;
  - deterioro en 2026-H2.
- **Capital de aquella cesta:** mínimo técnico ~281 USDT y 500 recomendados si algún día se
  validara.
- **Conclusión:** **C**. M7_XS_CARRY es una observación, no una estrategia ganadora, y M008 no la
  convierte en recomendación.

## 2. Las nueve limitaciones del encargo (§4.1)

| # | Limitación | Qué tenía M007 | ¿Pudo ocultar ventaja? | Qué hace M008 |
|---|---|---|---|---|
| 1 | Sin OI multiactivo histórico | OI y ratios de 5 min solo de BTC y ETH (ingeridos en M006) | **Sí, en parte.** Las familias de desapalancamiento (OI ↓ con precio extremo) y de congestión no se pudieron probar entre activos | Vision publica `metrics` de UM para todos los símbolos desde 2020-09, gratis y solo para investigar. No es falta de datos: es coste de ingesta (~1.100 archivos diarios por activo). Queda como línea siguiente, con prerregistro propio. La API oficial solo da 30 días de OI, así que una regla con OI largo no se puede re-derivar para operar sin pagar (Tardis, CoinAPI) |
| 2 | Sin libro después de 2024-03 | bookTicker (L1) de Vision termina el 2024-03-30; bookDepth (±1-5 %) sigue hasta hoy | **Poco probable a 1 h.** El estudio de microestructura dio ≤ 2,5 pb de ventaja frente a 10-12 pb de coste (`M007_MICROSTRUCTURE.md`) | No se reintenta. Sin L1 no se puede seleccionar ni confirmar una regla de libro. Operarla exigiría WebSocket en vivo y latencia que el usuario (solo Android) no tiene |
| 3 | Liquidaciones incompletas | Vision UM no publica liquidaciones; la API solo da el WS `forceOrder` (≤ 1 por segundo y símbolo) | **Sí, para reglas de cascada.** No hay histórico gratuito y legítimo | No se compran datos. Solo hay aproximaciones con velas y OI (H-021 en M006) |
| 4 | Volumen y resolución | Velas de 1 h; volumen tomador por vela | Moderado. A menos de 1 h los costes taker dominan (punto 2) | Se mantiene 1 h. El carry cubierto decide cada 8 h, coincidiendo con el funding |
| 5 | Especialistas de funding y ML interrumpidos | La línea ML entró como familia (M7_ML_RANK); el análisis de funding y posicionamiento quedó a medias | **Sí, para el funding.** Ninguna familia de M007 se cubría con spot; todas tenían riesgo de precio | M008 lo retoma: carry **cubierto** (H-020, prerregistrado) y descomposición de H-018 en precio y funding |
| 6 | Cobertura incompleta de series | Prima con huecos; funding de 4 h y 1 h en algunos activos | Bajo. El motor usa las liquidaciones reales | Igual. Los meses que no superan la integridad se excluyen sin repararlos (LUNA 2022-05) |
| 7 | Selección de activos | Universo M007 = top 30 por volumen de 2021-12: grandes de 2021, con 5 retirados después | **Sí.** Los listados de 2023-2024 (SUI, ARB, TIA, WLD, ORDI…) no estaban | `U_new`: 20 activos fuera de M007, elegidos por el volumen de 2024-12 |
| 8 | Costes de rotación | Taker 5 pb más deslizamiento máx(1 pb, ½ tick), cobrado en cada reequilibrio y cambio de variante | **Sí, en las familias de alta rotación**, que salían negativas por costes. No se modeló la ejecución maker (más barata pero incierta) | El carry cubierto rota poco (máquina de estados con histéresis). Se informa la sensibilidad a comisiones ×1,5 y ×2 |
| 9 | Histórico frente a vivo | Vision es solo para investigar; operar exige re-derivar con la API (DEC-039) | Riesgo de que la señal en vivo difiera (marcas de tiempo, revisiones) | La API oficial sirve velas, funding y prima de deslistados (probado con SRMUSDT; falta confirmarlo con más símbolos). El panel lee la API por el MCP de solo lectura |

## 3. Hallazgos críticos adicionales
1. **El riesgo que mataba a M7_XS_CARRY no era el funding sino el precio relativo.**
   - La cesta larga/corta entre activos cobraba funding, pero quedaba expuesta a que los activos con
     funding alto subieran más que los de funding bajo.
   - Ninguna de las 126 variantes aislaba el funding con una cobertura en el mismo activo. Es el
     hueco que cubre H-020.
2. **H-018 nunca fue una estrategia de funding.**
   - Por operación de 24 h, el funding aportó +1,4 a +4,6 pb, frente a 12 pb de costes y ±20-80 pb
     de precio (`M008_H018_decomposition.json`).
   - En SEL, su elección del momento no superó a la exposición al azar del mismo lado (percentiles
     0,57 y 0,59). Las pérdidas vinieron de los **cortos** en un mercado alcista (ETH −74 pb,
     BTC −78 pb por operación).
   - Los **largos** tras funding muy negativo fueron positivos en DEV y en SEL. Coincide con H-031
     de M006 (BTC: DEV +49,8 pb, p 0,045; SEL +12,0 pb, p 0,33), que tampoco se confirmó.
   - Es una observación sobre datos ya usados. No se convierte en estrategia: solo podría
     comprobarse en el periodo prospectivo.
3. **La confirmación de M008 comparte periodo con la de M007.** Se sabe que en 2025-2026 el funding
   fue en conjunto positivo. Por eso la confirmación de M008 es fuera de activo, no fuera de tiempo
   (declarado en el prerregistro).
4. **Universo envejecido.** M007 eligió por volumen de 2021-12. Para 2025-2026 cinco de los 30 ya no
   existían o estaban en liquidación, y la cesta perdía amplitud.

## 4. Mecanismos que no se pudieron investigar por falta de datos (y coste de cerrarlos)

| Mecanismo | Dato que falta | Vía legítima | Coste |
|---|---|---|---|
| Cascadas de liquidación | Liquidaciones históricas de UM | Tardis (Perpetuals Solo) o CoinGlass | 700 $/mes o 29 $/mes (este último solo diario y uso personal) |
| OFI, microprecio, reposición del libro tras 2024-03 | L1 y L2 incrementales | Tardis; OKX L2 gratis desde 2023-03, pero otro exchange | 700 $/mes. OKX: 0 $, solo como contexto |
| OI y posicionamiento entre activos | Ninguno: está en Vision | Ingesta de `metrics` (5 min) de ~50 activos | 0 $; ~55.000 archivos diarios |
| Funding entre exchanges con Bybit | Funding de Bybit (API bloqueada aquí) | CoinGlass o Tardis | 29 $/mes en adelante. Además, el usuario necesitaría otra cuenta |
| Volatilidad implícita y convexidad | Opciones de altcoins (no hay); BTC y ETH en Deribit | API pública de Deribit | 0 $, pero solo BTC y ETH, ya usados en 2025-2026 |
| Base de futuros trimestrales de Binance | Velas de los trimestrales (sí están en Vision) | Vision `futures/um` (trimestrales) | 0 $; no ingerido. Candidato natural tras H-020 |

**No se contrata nada.** El encargo prohíbe gastos y ninguna de esas vías tiene hoy un valor de
información que lo justifique antes de saber si el carry cubierto funciona.

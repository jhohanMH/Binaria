# Protocolo M009 — Auditoría y reproducción independiente del linaje ETH TREND

**Publicado el 2026-12-07, antes de abrir ningún dato de ETH ni de BTC posterior a 2025-02-18 para
esta auditoría.**

## 1. Alcance
- **Reproducción independiente** de las referencias congeladas tal como se entregaron, con datos
  autorizados y el motor propio de ORACLE:
  - **v8** y **v8.1**: reglas fijas;
  - **v8.3**: operativa;
  - **selector anual**: según su documentación.
- **Spot frente a Futures:**
  - Spot con cotizaciones spot reales de ETHUSDT;
  - Futures con funding, comisiones, deslizamiento, granularidad intravela y cantidades mínimas.
- **Qué NO es:**
  - no es una confirmación: los datos 2022-2026 de ETH y BTC ya están usados (DEC-041) o los usó
    el propio autor del paquete;
  - todo resultado es material de descubrimiento o de auditoría.
- **Sin selección nueva:** no se eligen parámetros. Cualquier modificación (H1-H5) es una hipótesis
  de descubrimiento y solo podrá confirmarse con datos prospectivos.

## 2. Datos y ventanas
- **Origen:** Binance Vision (solo investigación, DEC-039).
- **Series:** velas de 1 h del perpetuo, funding, prima y velas spot de 1 h de ETHUSDT y BTCUSDT,
  2022-01 … 2026-11.
- **Ventanas que se abren** en modo `allow`/`allow_only`, con motivo y auditoría:
  - CONFIRMATION_RESERVE_2025 y HISTORICAL_BLIND_HOLDOUT;
  - solo para ETH y BTC, ya usadas.
- **No se toca** la prospectiva desde el 2026-12-06 para esta auditoría.

## 3. Medidas fijadas de antemano
- Rentabilidad neta, caída máxima intravela, Sharpe, número de operaciones y exposición.
- **Concentración:** reejecución completa sin las k mejores operaciones, NO resta de beneficios.
- **Sensibilidad:** EMA, ATR, bandas, temporalidad y volatilidad objetivo, sobre la rejilla del
  propio paquete.
- **Referencias:**
  - comprar y mantener ETH;
  - tendencia de BTC;
  - EMA simple;
  - referencia equiparada por riesgo.
- **Costes:**
  - comisión taker 0,05 % (perpetuo) o 0,10 % (spot);
  - deslizamiento de 1 pb, más una prueba con costes ×2;
  - funding real en cada liquidación.
- **Viabilidad con 50 y 100 USDT:** filtros de producción, paso, mínimo nocional y redondeo.
- **Software (v8.3):**
  - prueba estática y con simuladores de que no hay escrituras en Binance en modo simulado ni en
    las pruebas;
  - manejo de reinicios, órdenes duplicadas, respuestas inciertas, stops y permisos.
- **No se ejecuta:** `INSTALAR.sh`, ni la prueba de compraventa real, ni nada con claves.

## 4. Separación
- v8, v8.1 y v8.3 quedan como referencias congeladas y nunca se modifican.
- Las mejoras se registran aparte (`knowledge/hypotheses`, H-021 …) y no alteran la v8.3 operativa.

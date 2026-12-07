# ETH TREND — auditoría y reproducción independiente (M009, línea B)

**Fecha:** 2026-12-07.

**Protocolo:** `PROTOCOL_M009_ETH_TREND_AUDIT.md`, publicado antes de abrir datos (283af8f).

**Fuentes:**
- linaje e inventario: `ETH_TREND_LINEAGE.md` y `experiments/results/M009_eth_inventory.json`;
- reproducción: `experiments/m009_eth_audit.py` → `experiments/results/M009_eth_trend_audit.json`;
- motor propio: `src/oracle/futures/ethtrend.py`, con pruebas en `tests/test_ethtrend_m009.py`.

**Veredicto:**
- **Cálculo:** los números de v8 y v8.1 se reproducen con datos propios y un motor independiente.
- **Ventaja:** sigue sin demostrar fuera de muestra. Todo lo medido está dentro de la ventana con la
  que el autor eligió los parámetros, y los datos 2025-2026 de ETH y BTC ya estaban usados.
- **Riesgo:** por operación excede la regla de capital de ORACLE.
- **Software operativo (v8.3):** no es seguro de ejecutar en simulación. No hay modo de solo lectura
  global.

## Reproducción (perpetuo ETHUSDT 2020-02-01 → 2026-11-01)

| Versión | CAGR | Sharpe | Caída intravela | Operaciones | Reportado |
|---|---|---|---|---|---|
| v8 | 47,3 % | 1,38 | 23,1 % | 156 | 46,6 %, 1,476, 23,1 %, 153 |
| v8.1 = v8.3 (k = 1) | 48,1 % | 1,41 | 23,6 % | 115 | 48,2 %, 1,541, 22,4 %, 106 |
| v8.3 k = 1,25 | 61,1 % | 1,41 | 28,2 % | 115 | sin evidencia en el paquete |
| v8.1 con costes ×2 | 45,9 % | 1,35 | 23,8 % | 115 | — |

- **Datos y costes:**
  - Binance Vision (solo investigación): velas de 1 h del perpetuo agregadas a 8 h;
  - funding real en cada liquidación;
  - comisión 0,05 % y deslizamiento 2 pb por lado;
  - stop evaluado hora a hora (igual resultado que con el mínimo de 8 h);
  - la semana sandbox 2024-W01 queda excluida.
- **Diferencias pequeñas en Sharpe y número de operaciones:** vienen de la semilla de los
  indicadores, del hueco de la semana sandbox y de que nuestros datos son otros (los del autor no
  están en los paquetes).

## Las 15 preguntas del encargo

1. **Procedencia y licencia:**
   - el autor usó Binance Vision (solo investigación) y, en v8.1, FRED, Fear & Greed, IPC y
     noticias, cuyas licencias no declara;
   - los datos del autor no se incluyen;
   - la reproducción usa solo Binance Vision.
2. **Selección:**
   - v8 es el diseño de mayor Sharpe entre 96, en la MISMA ventana 2020-02 → 2026-10 que se reporta;
   - v8.1 se eligió tras ver la taxonomía de las perdedoras, con bloques dentro de esa ventana, y A3
     se adoptó por decisión del usuario.
3. **Sesgos:**
   - selección dentro de muestra;
   - PBO 0,067 y DSR 0,9855 con N = 96, que no incluye los ensayos previos;
   - el walk-forward del autor encadena rendimientos precalculados y en 2024-2025 opera sin stop
     (confirmado, afirmación c).
4. **Funding:** v8 lo incluye, con el precio de apertura de 8 h. La simulación de v8.3 (100 → 293,58)
   **no incluye funding ni deslizamiento**. Aquí el funding cuesta 111,6 USDT por cada 100 iniciales
   en v8, ≈ 9 % del neto.
5. **Costes:** con costes dobles la CAGR baja de 48,1 % a 45,9 %. La rotación es baja: 115-156
   operaciones en 6,75 años.
6. **Neto y caída:** v8 47,3 % anual con caída intravela de 23,1 %.
7. **Concentración** (reejecución completa, NO resta):

   | Episodios perdidos | CAGR | Sharpe | Caída |
   |---|---|---|---|
   | 1 | 42,8 % | 1,32 | 23,1 % |
   | 3 | 31,7 % | 1,04 | 23,1 % |
   | 5 | 26,2 % | 0,91 | 23,9 % |
   | 10 | 12,2 % | 0,50 | 43,5 % |

   - Si solo se pierde la vela de entrada, la tendencia se recoge una vela después y casi nada
     cambia (10 → 45,4 %).
   - Por resta, las 10 mejores suman 1.350 frente a 1.268 de neto (el resto, −82).
   - Conclusión: el resultado depende de capturar ~10 grandes tendencias en 6,75 años, el perfil
     clásico de seguimiento de tendencia.
8. **Sensibilidad** (alrededor de v8.1):
   - sin precipicios entre EMA 75 y 105 (41-48 %) ni con banda entre 0 y 0,5 ATR (47-49 %);
   - EMA 60 da 40 % y EMA 120, 30 %;
   - el stop de 2 ATR da el Sharpe más alto (1,53) con menos CAGR;
   - la volatilidad objetivo escala rendimiento y caída como se espera;
   - la temporalidad (4 h, 12 h, 1 d) queda **pendiente**: el motor fija 8 h.
9. **Referencias:**

   | Referencia | Ventana | CAGR | Sharpe | Caída |
   |---|---|---|---|---|
   | Comprar y mantener ETH | 2020-2026 | 45,2 % | — | 81 % |
   | EMA90 simple a 1× | 2020-2026 | 56,7 % | 0,80 | 47 % |
   | Tendencia de BTC con las reglas de v8 | 2020-2026 | 25,7 % | 0,99 | — |
   | Comprar y mantener ETH spot | 2022-2026 | −9,8 % | — | — |
   | v8.1 en spot | 2022-2026 | 30,2 % | — | — |

   v8 mejora sobre todo la caída, a igual rendimiento.
10. **Margen cruzado o aislado:**
    - v8.3 configura 3× con margen cruzado y multiactivos: una liquidación consumiría toda la
      cartera de futuros;
    - con exposición ≤ 1,25× y el stop en el exchange el riesgo es bajo, pero un hueco o una caída
      del exchange afecta a todo el saldo;
    - recomendación: margen aislado a 1-2×.
11. **50 y 100 USDT** (nocional mínimo 20 USDT, paso 0,001 ETH):
    - 114 de 115 operaciones son viables con 50 USDT, y todas con 100;
    - pero el **riesgo hasta el stop tiene mediana 5,3 %** (6,6 % con k = 1,25) y el **100 %** de
      las operaciones supera el techo de ORACLE del 1,5 %;
    - con la regla de ORACLE el tamaño bajaría a ≈ 28 % del previsto.
12. **Fidelidad simulación–ejecución:**
    - las 107 operaciones de v8.3 salen del motor del autor configurado como TradingView, sin funding;
    - el agente verificó 25/25 (2024-2025) y la réplica 45/45;
    - 2026 queda sin verificar;
    - nuestro motor da 115 operaciones para v8.1, frente a 106.
13. **Exposición sin protección:**
    - el stop es STOP_MARKET `reduceOnly` en el exchange, así que protege aunque el bot caiga;
    - si el stop inicial falla, vende;
    - sin velas pone un stop de protección.
    - Riesgos: dos instancias pueden comprar dos veces; `workingType = CONTRACT_PRICE` y
      `priceProtect = false`.
14. **Reinicios, duplicados, respuestas inciertas y permisos:** ver `ETH_TREND_LINEAGE.md` §8.5.
    - El estado se reconstruye desde velas y cuenta.
    - Usa ids de cliente deterministas, consulta la orden ante respuestas inciertas y avisa de los
      errores de permiso.
    - La revisión entregada (rev5) no está auditada; la auditoría incluida cubre la rev3 y la rev4.
15. **Cero escrituras en Binance:** **NO garantizado.**
    - `eth81.py` no tiene modo de solo lectura global;
    - en «modo prueba», con posición abierta, vende y mueve stops reales;
    - `configurar` y `modo real` cambian la cuenta;
    - `p4_casos.py` publica en ntfy.sh.
    - ORACLE no ejecutó nada de eso. La reproducción usa solo el motor propio, sin red.

## Decisiones
- **Referencias congeladas:** v8, v8.1 y v8.3 quedan como están, en `knowledge/eth_lineage/` y en
  las especificaciones de `ethtrend.py`.
- **Estado de ETH TREND:** **PROMETEDORA_NO_CONFIRMADA**.
  - Cálculo reproducido, ventaja solo dentro de muestra.
  - Su prueba válida es la prospectiva: desde el 2026-12-06, en papel.
- **Mejoras H1-H5:** se registran como hipótesis de descubrimiento (H-021 … H-025). Ninguna altera la
  v8.3 operativa.
- **No usar `eth81.py`** con claves mientras no tenga un modo global de solo lectura probado y una
  revisión auditada. Este proyecto no lo ejecutará.

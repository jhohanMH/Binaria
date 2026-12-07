# M008 — Capital y ejecución del carry cubierto spot-perpetuo

Fuentes: `experiments/results/M008_spot_specs.json` (spot exchangeInfo, solo lectura), `M007_production_specs.json` (perps). Estrategia: largo spot (sin apalancamiento) + corto perpetuo USDⓈ-M 1× aislado, misma cantidad, mientras el funding es alto.

## 1. Filtros spot (49 pares, todos TRADING, todos con perp)
- minNotional spot: 5 USDT en 45 pares; 1 USDT en DOGE, SHIB, PEPE, TRUMP. (El spot nunca es la restricción.)
- minNotional perp: 5 en 43 de estos pares, 20 en ETH, LTC, LINK, ETC, BCH; 50 en BTC (qty mínima 0.001 BTC ≈ 46 USDT al mark).
- Restricción efectiva por pata = max(spot, perp): 5 (43 pares), 20 (5), 50 (1). Mapeo spot→perp: PEPE→1000PEPEUSDT, SHIB→1000SHIBUSDT (cantidades no equivalentes 1:1; hay que convertir ×1000 y respetar stepSize de ambos).
- Cantidad igual en ambas patas: redondear al mayor de los dos stepSize.

## 2. Comisiones (VIP0)
- Spot: maker 0.10 % / taker 0.10 %; con BNB 25 % de descuento: 0.075 %/0.075 %. https://www.binance.com/en/fee/schedule
- Perp USDⓈ-M VIP0: maker 0.02 % / taker 0.05 % (verificado en M007 con commissionRate; con BNB 10 % menos). https://www.binance.com/en/fee/futureFee

## 3. Capital por cobertura de nocional N por pata
Capital = N (spot) + N/L (margen perp, L=1 → N) + buffer. Con buffer 10 % del total: **≈ 2.2·N**.
(El margen aislado 1× ya es el colchón máximo; el buffer cubre comisiones, redondeos y recarga de margen si sube el precio.)

## 4. Coste de ida y vuelta
- Spot 2×0.10 % = 20 bps; perp 2×0.05 % = 10 bps → 30 bps de comisiones.
- Deslizamiento (4 ejecuciones a mercado): 2–5 bps cada una en majors, mayor en altcoins finas → 8–20 bps. 
- **Total ≈ 40–50 bps** (≈ 25–35 bps con BNB y órdenes maker en perp). El funding acumulado neto debe superar esto antes de salir: p. ej. a 1 bp/8h hacen falta ≳ 40 periodos (~13 días).

## 5. Liquidación del corto perp a 1× aislado
Para corto aislado en modo unidireccional (ignorando fees/ funding): margen de pared WB = N/L; liquidación cuando WB + PnL ≤ MM, es decir
`LiqPrice = Entry·(1 + 1/L) / (1 + MMR)`  (corto; MMR = tasa de margen de mantenimiento del tramo, 0.4 %–5 % según nocional; la fórmula oficial resta además maintenance amount del tramo: LP = (WB + cumB − TMM + UPNL − Q·Entry·sgn... ) / (Q·(MMR − sgn)) ).
A L=1 y MMR≈0.5 %: Liq ≈ Entry·2/1.005 ≈ **+99 % sobre la entrada** (MMR 5 %: +90 %). Es decir, el precio debe casi duplicarse. Docs: https://www.binance.com/en/support/faq/how-to-calculate-liquidation-price-of-usd%E2%93%A2-m-futures-contracts-b3c689c1f50a44cabb3a84e663b81d93 y https://www.binance.com/en/support/faq/leverage-and-margin-of-usd%E2%93%A2-m-futures-360033162192
Riesgo residual: subidas >90 % en altcoins pequeñas son posibles en horas (squeezes); mitigar con alerta a +50 % y recarga/cierre.

## 6. Coberturas posibles (buffer 10 %, N por pata = C/(2.2·K))
| Capital | N/cobertura K=2 | K=3 | K=4 | K=6 | Máx. coberturas con minNotional 5 (N=6) | con 20 | con 50 |
|---|---|---|---|---|---|---|---|
| 50 | 11.4 | 7.6 | 5.7 | 3.8 | 3 | 1 | 0 |
| 100 | 22.7 | 15.2 | 11.4 | 7.6 | 7 | 2 | 0 |
| 150 | 34.1 | 22.7 | 17.0 | 11.4 | 11 | 3 | 1 |
| 200 | 45.5 | 30.3 | 22.7 | 15.2 | 15 | 4 | 1 |
| 300 | 68.2 | 45.5 | 34.1 | 22.7 | 22 | 6 | 2 |
| 500 | 113.6 | 75.8 | 56.8 | 37.9 | 37 | 11 | 4 |
| 1000 | 227.3 | 151.5 | 113.6 | 75.8 | 75 | 22 | 9 |

Nota: la columna «6» usa N=6 USDT (5 + margen de redondeo); filas con N<5 son inviables (K demasiado grande para el capital). Para BTC se requiere N≥~93 (qty mínima), ETH/LTC/LINK/ETC/BCH N≥20.

## 7. Naturaleza del riesgo
La cobertura delta-neutra elimina el riesgo de precio direccional. Los riesgos que quedan son: **basis** (spot-perp, mark vs. last al entrar/salir), **funding** (puede volverse negativo o reducirse antes de cubrir los ~40–50 bps), ejecución no simultánea (pierna abierta), liquidación del corto por squeeze, límites de retiro/operativos, y riesgo de contraparte. No es riesgo de precio.

# ETH TREND: linaje e inventario forense (M009, línea B)

- **Fecha:** 2026-12-07.
- **Autor:** agente de inventario del linaje ETH (solo lectura).
- **Rutas:** relativas a `/home/user/m009_pkgs/` salvo que se indique otra cosa. Las citas son `archivo:líneas`.
- **Inventario completo** (112 archivos con SHA-256 y tamaño, reglas, métricas, veredictos):
  `experiments/results/M009_eth_inventory.json`.
- **Seguridad:**
  - no se colocó ninguna orden ni se usó el conector de Binance;
  - no se ejecutaron `INSTALAR.sh`, `prueba-orden` ni código con claves;
  - los originales no se tocaron;
  - el único código ejecutado fue en copias del scratch, con `python3 -I` dentro de `unshare -n` (sin red).

## 0. Resumen

- El linaje es coherente en el código: v6.1 (breakout 1D) → diagnóstico de ejecución de TradingView → v8 (tendencia 8 h con filtro BTC) → autopsia → v8.1 (banda ±0,5 ATR) → v8.3 (bot directo en Binance).
- Las ocho afirmaciones de auditoría (a–h) quedan **CONFIRMADAS** con evidencia en los archivos.
- Las métricas de v8 y v8.1 son **dentro de muestra**:
  - el diseño se eligió en la misma ventana 2020-02 → 2026-10 que se reporta;
  - el protocolo admite que esa ventana ya se había mirado.
- El walk-forward (CAGR 25,4 %, Sharpe 0,93) mide el proceso de selección, no el diseño final: en 2024 y 2025 corre la variante sin stop.
- **Ninguna métrica de rendimiento es reproducible con lo entregado:** faltan los datos del autor (parquet), `common.py` y varios guiones. Sí se pudieron recalcular las afirmaciones g y h desde el CSV por operación.
- Sí se verificó, con datos independientes (AUD-0006), la paridad de la huella operativa en 2024-2025: 25 de 25 operaciones idénticas.
- `eth81.py` **escribe en Binance producción**: órdenes, stops, cancelaciones, apalancamiento 3×, margen cruzado, modo de posición y multiactivos.
  - No tiene testnet ni bandera global de simulación.
  - El modo «prueba» sigue vendiendo y moviendo stops reales si hay posición.
  - El secreto de la API se guarda en texto plano.
- Incompatibilidades con la gobernanza de ORACLE:
  - el riesgo hasta el stop tiene mediana del 5,4 % del capital (techo de ORACLE: 1,5 %);
  - `k = 1,25` permite exposición de 1,25× y no tiene validación;
  - el código tiene rutas de escritura a dinero real.

## 1. Inventario

| Paquete | Archivos | Bytes | SHA-256 del zip (M009_STATE) | Zip verificado |
|---|---|---|---|---|
| ETH_GRID_v61_ajustes_en_codigo | 20 | 100.107 | 9a7d6b7d…f22222 | No: el zip no está en disco |
| ETH_TREND_v8_entrega | 18 | 277.503 | 263f5633…942bf3 | No: el zip no está en disco |
| ETH_TREND_v8_1_autopsia | 29 | 242.107 | f5eefc37…0cf97c | No: el zip no está en disco |
| ETH_TREND_v8_3_binance_directo | 32 | 505.732 | 7b778c5d…e0965e | No: el zip no está en disco |
| BTC_ETH_perpetuo_2022-2025 | 13 | 45.109.972 | 744c4156…a0eea6 | Sí (ver nota) |

**Nota sobre BTC_ETH_perpetuo:**
- El zip de `data/raw/real_market/user_upload/BTC_ETH_PERP_BUNDLE/csv_bundle/` coincide con el hash.
- Sus 13 miembros coinciden byte a byte con lo extraído.
- M009_STATE lo llama «AUD-5», pero la evidencia es **AUD-0006** (`audits/README.md:10`).

**Coherencia interna comprobada:**
- El *heredoc* de `INSTALAR.sh` es idéntico byte a byte a `eth81.py`.
- `pruebas/eth81_rev3.py` y `eth81_rev4.py` coinciden con los hashes que cita `HALLAZGOS_A.md`.
- Los hashes de ambos protocolos coinciden con sus sellos.

**Archivos clave:**

| Archivo | SHA-256 |
|---|---|
| `ETH_TREND_v8_entrega/entrega_v8/protocolo/PROTOCOLO_DISENO_V8.md` | 092efc959a0f54988870f8273ead5077c7512bd11129adadf7c5d5731487b347 |
| `ETH_TREND_v8_1_autopsia/resultados/PROTOCOLO_MEJORAS_V8.md` | 8ffc33ed88bffa8dad915746e7af74d654268def047b01ef2ca86cc38d0be65b |
| `ETH_TREND_v8_entrega/entrega_v8/src/eng8.py` | a72d6160bb1b0febf1b7f3d66dce05ca30dfbab0d8b022ec735bf69519cf9fa5 |
| `ETH_TREND_v8_1_autopsia/codigo/eng9.py` | 31af435b60390e43259b966d2bdcc3ec945dbc061e0aed2f7ea4373ff2edc2ad |
| `ETH_TREND_v8_3_binance_directo/entrega_v8_3/eth81.py` | 8630fecc9200c94645831cd8592b129fdc4925210531a85ba9c1358701e67595 |
| `ETH_TREND_v8_3_binance_directo/entrega_v8_3/INSTALAR.sh` | e2c384e7c61f8e4708413b79b5e9208aedfecb76bfd213a473265040910fb3de |
| `ETH_TREND_v8_1_autopsia/resultados/operaciones_v8_eth_diagnostico.csv` | 958078d930ef7fd464a1acb7adc6d8a97525d27d3c47309eed127eb0bef30795 |

## 2. Linaje

| Etapa | Dónde | Qué aporta | Fecha declarada (no verificable) |
|---|---|---|---|
| v6.1 | `ETH_GRID_v61_.../entrega_v61/` | Breakout largo en 1D: Pine A (ajustes de la captura) y Pine B (como está escrito + C3) | mtime 2026-11-28 02:30 |
| Diagnóstico de ejecución | mismo paquete: `src/tv_emulator*.py`, `LEEME.md:14-35` | El +12.113 USDT de la captura es efecto de recalcular tras el llenado con la vela final; en «vivo» pierde | mismo |
| v8 | `ETH_TREND_v8_entrega/entrega_v8/` | Protocolo sellado, 96 diseños, walk-forward, PBO, DSR y Pine | sello 2026-11-28T03:44:40Z |
| Autopsia | `ETH_TREND_v8_1_autopsia/codigo/32-38`, `resultados/` | 153 operaciones con variables, taxonomía y candidatos A, B, C y D | sello 2026-11-29T01:48:28Z |
| v8.1 | `ETH_TREND_v8_1_autopsia/ETH_TREND_v8_1.pine` | v8 + banda A3 de ±0,5 ATR (por decisión del usuario) | mtime 2026-11-29 |
| v8.3 | `ETH_TREND_v8_3_binance_directo/` | Bot `eth81.py`, receta, pruebas p1-p5 y auditoría adversarial con réplica | mtime 2026-12-02 |

Vínculos de código entre etapas:
- `23_final_v8.py:53` usa la máscara C3 de la salida de v6.1;
- `eng9` reproduce a `eng8` (`31_validar_eng9.py`);
- `eth81.simular` reproduce a `eng9` (`p1_paridad.py`).

## 3. Reglas y parámetros por versión

| Parámetro | v6.1 | v8 | v8.1 | v8.3 |
|---|---|---|---|---|
| Temporalidad | 1D en la captura (el original dice 480 min) | 8 h | 8 h | 8 h |
| EMA / ATR | 45 / 13 | 90 velas (30 d) / 14 | 90 / 14 | 90 / 14 |
| Entrada | Rango previo ≥ 1,5 % del cierre y cierre > EMA45 | Cierre > EMA y BTC > su EMA90 | Cierre > EMA + 0,5 ATR y BTC > EMA | Igual que v8.1 |
| Salida | TP +5 ATR, SL −0,5 ATR o cierre < EMA | Señal apagada o stop | Cierre < EMA − 0,5 ATR, BTC ≤ EMA o stop | Igual que v8.1 |
| Filtro BTC | No (C3 opcional con EMA45) | Sí | Sí | Sí (EMA90 desde 2023-01-01) |
| Stop | Fijo, 0,5 ATR | *Trailing* 3 ATR bajo el mayor cierre; inicial = cierre de señal − 3 ATR | Igual | Igual, como STOP_MARKET reduceOnly en Binance |
| Tamaño | 50 % (25 % si la caída < −15 %; para si < −25 %) | min(1; 0,40/vol) | Igual | Igual × k |
| Exposición máxima | 50 % | 100 % | 100 % | 100 % × k: hasta 125 % |
| k | — | — | — | 1,0 o 1,25 («experimental») |
| Apalancamiento | — | No (≤ 1×) | No | 3× de cuenta, margen cruzado |
| Spot o perpetuo | Perpetuo en TradingView, sin funding | Perpetuo con funding; spot solo como aproximación | Perpetuo | Perpetuo ETHUSDT |
| Costes del modelo | 0,04 por contrato (A) o 0,04 % (B), 1 tick | 0,05 % + 2 pb + funding | Igual | Los reales del exchange |

Notas comunes:
- Tras un stop, v8, v8.1 y v8.3 no reentran hasta que la señal base se apague al menos un cierre.
- La volatilidad es la desviación poblacional de 90 log-rendimientos de 8 h multiplicada por √1095.
- Decisión al cierre y orden a mercado en la apertura siguiente.

**Citas:**
- **v6.1:**
  - `ETH_GRID_v61_.../entrega_v61/ETH_GRID_v61_A_ajustes_captura_en_codigo.pine:32,36-48,55-75,81-94,132-139,149-177`;
  - `LEEME.md:3`.
- **v8:**
  - `entrega_v8/LEEME.md:7-11`;
  - `protocolo/PROTOCOLO_DISENO_V8.md:7-41`;
  - `src/eng8.py:36-48,92-103,242-278`;
  - `ETH_TREND_v8.pine:32-58,96-139`.
- **v8.1:**
  - `codigo/eng9.py:55-58`;
  - `ETH_TREND_v8_1.pine:40-41,75-90,142-160`.
- **v8.3:**
  - `entrega_v8_3/eth81.py:23-31,306-351,592-596,702-734,773-784`;
  - la regla de spot en v8 está en `PROTOCOLO_DISENO_V8.md:67-69` y `src/23_final_v8.py:79-83`.

## 4. Datos por versión

| Versión | Fuente | Periodo | ¿Incluidos? | Procedencia y licencia |
|---|---|---|---|---|
| v6.1 | Parquet de Binance ETHUSDT perpetuo (1d, 1h, 1m) y BTC spot 2019 (zip) | Hasta 2026-11-11 | No | Origen del parquet sin documentar; licencia no declarada. `13_v61_...py:22-36,101-105` |
| v8 | Parquet de ETH (1d, 8h y funding); BTC spot 2019 + BTC perpetuo; 8 perpetuos de data.binance.vision con CHECKSUM | Evaluación 2020-02-01 → 2026-10-31 | No | Binance Vision, solo investigación (DEC-039). `data8.py:52-91`, `20_download_multi.sh:20-24`, `PROTOCOLO_DISENO_V8.md:21-24` |
| v8.1 | Lo de v8 + ETH 1m, métricas 5m, prima 1h, FRED, Fear & Greed, FOMC, IPC (ALFRED), registro de eventos y noticias | 2020-02-01 → 2026-11-01 | No | Licencias de terceros no declaradas (p. ej., SP500 en FRED y noticias). `data9.py:1-90` |
| v8.3 | En vivo: `/fapi/v1/klines` desde 2023-01-01. Pruebas: parquet del autor + `live_update` hasta 2026-11-30 | 2023 → 2026-11-30 | No | `eth81.py:23,219-235`, `p2_simulacion.py:21-33` |
| Datos BTC_ETH | data.binance.vision mensual USD-M (BTC y ETH: 15m a 1d + funding) | 2022-01-01 → 2025-12-31 | Sí | Verificado en AUD-0006: 15m y funding idénticos a Binance. `LEEME.txt:4-6` |

El paquete BTC_ETH no cubre 2020-2021 ni 2026, ni los otros 8 perpetuos. Con él solo se reproduce una parte de la ventana de v8.

## 5. Historia de selección

### v6.1
- Los parámetros (umbral 1,5; EMA 45; TP 5; SL 0,5; ATR 13) son los de la captura del usuario.
- No hay rejilla documentada.
- Se probaron 7 interruptores (C1, C2, C3, X24, M1, M2, control de caída) sobre toda la historia y desde 2023: `datos/C_...csv`.

### v8
- **Familia:** 96 diseños.
- **Selección:** mayor Sharpe en 2020-02-01 → 2026-10-31 y puertas G1-G4 (`PROTOCOLO_DISENO_V8.md:43-50`; `22_eval_v8.py:38-44,112-141`).
- **Ventana:** la misma que se reporta. El diseño 8h|H30|btc1|stop1|vol|long fue el primero por Sharpe y pasó todas las puertas (`06_rejilla_eth_con_puertas.csv:2`).
- **Walk-forward anclado 2022-2026:** elige cada año con datos anteriores (`22_eval_v8.py:47-64`).
- **PBO y DSR:** PBO 0,067 y DSR 0,9855 con N = 96. N no incluye los ensayos previos que el protocolo admite (`PROTOCOLO_DISENO_V8.md:71-75`).
- **Sensibilidades posteriores a la selección:** dial de riesgo, horizonte × stop y ATR × volatilidad (`08_final_v8.json`).

### v8.1
- Lista cerrada de candidatos, sellada después de ver la taxonomía de las 100 perdedoras (`PROTOCOLO_MEJORAS_V8.md:5-7`).
- Bloques: exploración (≤ 2022), validación (2023-2024) y test (2025-2026). Los tres están dentro de la ventana con la que se eligió v8, así que el «test» no es fuera de muestra.
- Ningún candidato quedó CONFIRMADO. A3 se adoptó por decisión del usuario (`DESVIACIONES_MEJORAS.md:58-64`).
- La banda de 0,25 ATR tuvo más Sharpe (1,559) que la de 0,5 (análisis posterior, `35_posthoc.json`). Se mantuvo 0,5 por estar prerregistrada.

### v8.3
- No hay selección nueva.
- La huella de 45 operaciones sale del motor en configuración TradingView, sin funding, con datos hasta 2026-11-30 (`eth81.py:39-59`).
- `k = 1,25` no tiene ninguna evidencia en los paquetes.

### Implicación para ORACLE
- Los datos 2025-2026 de ETH y BTC ya están abiertos, y el holdout 2026 está usado (DEC-041).
- Ninguna cifra de estos paquetes puede servir de confirmación.

## 6. Métricas reportadas

| Versión | Métrica | Valor | Fuente |
|---|---|---|---|
| v6.1 | Captura en el probador (1D, 4 ticks) | 843 ops, +12.113,41 USDT, PF 1,387 | `entrega_v61/datos/A_resolucion_x_informacion.csv:2` |
| v6.1 | «Vivo», 1 minuto | 1.702 ops, −147,31; se detiene el 2020-02-03 | `.../A_resolucion_x_informacion.csv:11` |
| v6.1 | B: C3 sin control de caída | 170 ops, +2.314,64, caída 31,09 %; con funding +1.236,28 | `datos/E_variantes_codigo_b.csv:5`; `datos/D_...csv:13` |
| v8 | CAGR, Sharpe, caída intravela, operaciones | 46,6 %; 1,476; −23,1 %; 153 | `08_final_v8.json:3-19`; `07_resumen_validacion.json:80-95` |
| v8 | Neto, comisiones, funding, exposición media | +12.206,52; 615,39; 1.125,18; 0,207 | `08_final_v8.json:4-17,30` |
| v8 | Walk-forward 2022-2026 | +198,7 %, CAGR 25,4 %, Sharpe 0,933, caída −23,6 % | `07_resumen_validacion.json:2-7` |
| v8 | PBO, DSR, IC 95 % del Sharpe | 0,067; 0,9855; 0,81–2,106 | `07_resumen_validacion.json:45-71` |
| v8 | TradingView (sin funding) | 155 ops, 55 ganadoras, +14.599,94, PF 2,841 | `08_final_v8.json:186-189` |
| v8 | Aproximación a spot (0,10 %, sin funding) | CAGR 50,59 %, Sharpe 1,567, caída −23,8 % | `08_final_v8.json:150-166` |
| v8.1 | CAGR, Sharpe, caída, operaciones | 48,21 %; 1,541; −22,4 %; 106 (56 perdedoras / 50 ganadoras) | `33_detalle_por_activo.json:222-234`; `38_posthoc_btc_banda.json:14-25` |
| v8.1 | TradingView | 106 ops, 52 ganadoras, +16.270,88, PF 3,41 | `37_tradingview_bandas.json:28-40` |
| v8.3 | Operaciones históricas (configuración TradingView) | 107, idénticas al motor | `entrega_v8_3/pruebas/p1_resultado.json:2-9`; `replica/README.md:46` |
| v8.3 | Operaciones 2024-01 → 2026-11 (huella) | 45 (20 por stop, 25 por tendencia) | `eth81.py:41-59` |
| v8.3 | Simulación del bot: 100 USDT → | 293,58 (limpio y reinicios); 292,09 (fallas severas); 292,08 (caos) | `p2_limpio_rev5.out:28`; `p2_caos_fuerte_rev5.out:48`; `p2_caos_rev5.out:32` |
| v8.3 | Chequeos funcionales | 67/67 OK | `p4_resultado.json` (`p4_casos.py:473-475`) |

Supuestos de la simulación del bot (`p2_simulacion.py:7-8,53,79-104`; `p3_comparar.py:20-24`):
- comisión 0,05 %;
- **sin funding ni deslizamiento**;
- el stop se llena en min(disparo, apertura del minuto), un supuesto optimista;
- periodo 2024-01-01 → 2026-11-11.

## 7. Afirmaciones de auditoría (a–h)

| # | Afirmación | Veredicto | Evidencia |
|---|---|---|---|
| a | El SHA-256 del protocolo coincide con su sello, pero no hay prueba independiente de la fecha | **CONFIRMADA** | Ver detalle (a) abajo |
| b | La banda de histéresis no pasó todos los criterios (PROMETEDORA_NO_CONFIRMADA) | **CONFIRMADA** | Ver detalle (b) abajo |
| c | El walk-forward encadena rendimientos precalculados de variantes distintas y en 2024-2025 corre sin stop | **CONFIRMADA** | Ver detalle (c) abajo |
| d | El funding usa la apertura de la vela de 8 h como precio de referencia | **CONFIRMADA** | Ver detalle (d) abajo |
| e | La prueba independiente de 32 diseños al céntimo excluye los stops | **CONFIRMADA** | Ver detalle (e) abajo |
| f | La comparación v8 frente a v8.1 usa solapamiento temporal | **CONFIRMADA** | Ver detalle (f) abajo |
| g | 40 operaciones a ≤ 0,25 ATR de la EMA: 5 ganadoras, pero +280,45 USDT netos | **CONFIRMADA** | Ver detalle (g) abajo |
| h | Las 10 mejores suman 13.099,72 USDT; el total es 12.206,52 (resto −893,21) | **CONFIRMADA** | Ver detalle (h) abajo |

**(a) Sellos sin fecha verificable**
- Los hashes coinciden:
  - v8: `092efc95…b347` = `protocolo/SELLO_PROTOCOLO_V8.txt:2`;
  - v8.1: `8ffc33ed…be65b` = `resultados/SELLO_PROTOCOLO_MEJORAS.txt:2`.
- La fecha (`sellado_utc`, línea 1 de cada sello) es texto autodeclarado: no hay commit público, sello de tiempo externo ni firma.
- Los mtime del zip también son autodeclarados. En v8, el protocolo tiene el mismo mtime que los resultados (2026-11-28 03:57:55).
- `PROTOCOLO_DISENO_V8.md:3` remite a `DESVIACIONES_V8.md`, que falta.

**(b) Banda no confirmada**
- `33_candidatos_A_B.csv:4`: c1 = True, c2 = False (réplica 5/8; el protocolo pedía 6), c3 = True.
- Reglas: `PROTOCOLO_MEJORAS_V8.md:56-61`; adopción por el usuario: `DESVIACIONES_MEJORAS.md:58-64`.
- La etiqueta literal en los datos es `PROMETEDOR_NO_CONFIRMADO`; el Pine dice «PROMETEDORA» (`ETH_TREND_v8_1.pine:16`).

**(c) Walk-forward por tramos precalculados**
- `22_eval_v8.py:39-40`: los rendimientos salen de las 96 corridas completas.
- `22_eval_v8.py:49-61`: cada año toma un tramo de la columna elegida y los concatena.
- `22_eval_v8.py:55`: el coste de cambiar de diseño es aproximado.
- `02_walk_forward.csv:4-5`: 2024 y 2025 eligen 8h|H30|btc1|**stop0**|vol|long.

**(d) Precio de referencia del funding**
- `src/eng8.py:78-84`: «precio de referencia del funding: apertura de la vela de 8 h».
- Lo suma `eng8.py:127-131`.
- `chk8.py:21-28` usa el mismo `fund_p`, así que no es independiente en el funding.

**(e) La prueba al céntimo no cubre stops**
- `entrega_v8/LEEME.md:34` dice «32 diseños sin stop».
- `src/chk8.py:1-2,8` exige `assert not d.stop`.
- La corrida y el número 32 no son verificables: falta el guion que compara chk8 con eng8.
- El diseño elegido sí lleva stop.

**(f) Solapamiento temporal y doble conteo**
- `36_diagnostico_perdedoras.py:11-20`: una operación v8.1 cuenta si su intervalo de velas se solapa; «misma» exige la misma entrada y salida.
- `a3_neto_en_ventana` suma todas las operaciones v8.1 que se solapan:
  - en las 153 filas suma 14.401,41 USDT, más que el neto total de v8.1 (13.216,20);
  - hay 10 pares consecutivos con el mismo valor;
  - conclusión: hay doble conteo.

**(g) Operaciones cerca de la EMA**
- `35_posthoc.json:96-102`: n = 40, 87,5 % perdedoras, aporte +280,4468.
- `36_diagnostico.json:95-99`: 5 ganadoras en el tramo.
- Recálculo desde el CSV: 40 filas, 5 ganadoras, +280,4466.
- El tramo se rotula «<0,25», pero `pd.cut` es cerrado a la derecha, es decir ≤ 0,25 (`35_posthoc_v8.py:33-35`).
- La banda que «evita» este tramo quita un conjunto con aporte neto positivo.

**(h) Concentración en las 10 mejores**
- `08_final_v8.json:30-33`: `neto_total` 12.206,52 y `sin_mejores_10` −893,21.
- Recálculo desde el CSV: top-10 = 13.099,7235; total 12.206,5181; resto −893,2054.
- Las 10 mejores (el 6,5 % de las operaciones) aportan el 107 % del neto.

## 8. Auditoría de software de v8.3

### 8.1 Identidad
- `entrega_v8_3/eth81.py`:
  - sha256 `8630fecc…7595`;
  - `VERSION = "8.3.0"` (`eth81.py:15`), la misma cadena en todas las revisiones;
  - revisión 5.
- Difiere de `pruebas/eth81_rev4.py` en 55 líneas. Esos cambios arreglan N1, N3, N4, N5, N6, N8 y el 408 de `HALLAZGOS_A.md`.
- `HALLAZGOS_A.md` audita las revisiones 3 y 4, **no la 5**.
- `RECETA.md` e `INSTALAR.sh` también cambiaron después de esa auditoría: sus hashes ya no coinciden con los citados en `HALLAZGOS_A.md:4-6,383`.

### 8.2 Endpoints de Binance

Todos van a producción: `FAPI = https://fapi.binance.com` y `SAPI = https://api.binance.com` (`eth81.py:16-17`).

| Método | Ruta | ¿Escribe? | Línea |
|---|---|---|---|
| GET | /fapi/v1/time, /fapi/v1/klines, /fapi/v1/exchangeInfo, /fapi/v1/ticker/price | no | 178, 223, 479, 548 |
| GET (firmado) | /fapi/v3/positionRisk, /fapi/v1/openAlgoOrders, /fapi/v1/openOrders, /fapi/v1/order | no | 539, 544/608, 547, 563 |
| GET (firmado) | /fapi/v1/userTrades, /fapi/v3/account | no | 759/1050/1136, 770/1043 |
| GET (firmado) | /fapi/v1/positionSide/dual, /fapi/v1/multiAssetsMargin, /fapi/v1/symbolConfig | no | 704-706 |
| GET (firmado) | api.binance.com /sapi/v1/account/apiRestrictions | no | 1023 |
| **POST** | /fapi/v1/order: MARKET BUY y SELL reduceOnly | **sí** | 570-590 (llamadas en 677, 800, 1120, 1159, 1173, 1185-1187) |
| **POST** | /fapi/v1/algoOrder: STOP_MARKET reduceOnly | **sí** | 592-614 |
| **DELETE** | /fapi/v1/algoOrder | **sí** | 616-622 |
| **POST** | /fapi/v1/positionSide/dual (false), /fapi/v1/multiAssetsMargin (false) | **sí** | 712-713, 719 |
| **POST** | /fapi/v1/marginType (CROSSED), /fapi/v1/leverage (3) | **sí** | 714-715, 719 |

El bot no usa transferencias ni retiros.

Otros destinos y efectos fuera de Binance:
- POST a `https://ntfy.sh` con los textos de los avisos: tamaño, precio, capital y pérdida hasta el stop (`eth81.py:447-462`).
- GET a la URL de healthchecks (`eth81.py:464-471`).
- `instalar-servicio` usa sudo: escribe `/etc/systemd/system/eth81.service`, crea `/swapfile` y modifica `/etc/fstab` (`eth81.py:1295-1322`).

### 8.3 Claves
- La API key se pide con `input()` y el secreto con `getpass()` (`eth81.py:948-949`).
- Ambos se guardan **en texto plano** en `~/.eth81/config.json`: permisos 0600, carpeta 0700, escritura atómica (`eth81.py:379-387`).
- El bot los relee en cada ciclo (`eth81.py:841-848`).
- No hay variables de entorno ni llavero.

### 8.4 Modos y salvaguardas (no existe un *dry-run* global)

| Comando o modo | Efecto en Binance |
|---|---|
| `estado` (`forzar_prueba`) y `diagnostico` sin arreglar | Solo lectura (`eth81.py:1246-1249,977-1077`) |
| `modo prueba` (por defecto) | No abre posiciones (`eth81.py:765,787-789`). **Con posición abierta vende y mueve stops reales** (`eth81.py:893-911`). Con la cuenta plana cancela stops viejos `e81*` (`eth81.py:863-865`) |
| `configurar` y `modo real` | Llaman a `diagnostico(arreglar=True)` y **cambian la cuenta**: modo de posición, multiactivos, margen cruzado y 3× (`eth81.py:974,1214,702-724`) |
| `prueba-orden` | Compra y vende ~22 USDT **reales** y pone y cancela stops (`eth81.py:1080-1192`) |
| `cerrar` | Vende a mercado y pasa a pausa (`eth81.py:1226-1243`) |

Otras salvaguardas:
- k solo puede ser 1,0 o 1,25 (`eth81.py:31,374-375`). No hay comando para cambiarlo: hay que editar `config.json`.
- Freno de tamaño anómalo: nocional > 1,3 × k × capital (`eth81.py:780-781`). También se comprueban el nocional mínimo y el margen disponible (`eth81.py:776-784`).
- Bloqueos (`eth81.py:861-889`):
  - con un corto o modo Cobertura se detiene;
  - con órdenes ajenas, otras posiciones u otra instalación no entra.
- `diagnostico` falla si la clave permite retiros, si no tiene restricción de IP o si no tiene Futuros. Avisa si la clave tiene permisos de Spot o transferencias (`eth81.py:1022-1033`).
- Un candado `flock` evita dos procesos en la misma máquina (`eth81.py:412-434`).

### 8.5 Reinicios, duplicados, respuestas inciertas, stops y permisos

- **Reinicios:**
  - en cada ciclo el estado se reconstruye desde las velas (desde 2023-01-01) y desde la cuenta;
  - `estado.json` guarda `sig_operada`, `amt_prev`, el stop y los huecos (`eth81.py:390-409,496-536,803`).
- **Duplicados** (`eth81.py:748-753,759-760,790-797`):
  - id de cliente determinista `e81E<señal>`, consultado con GET /fapi/v1/order;
  - `sig_operada` y `userTrades` de la vela;
  - espera aleatoria de 0 a 12 s y relectura de la cuenta;
  - con dos instancias la doble compra sigue siendo posible (`HALLAZGOS_A.md:439-449`).
- **Respuestas inciertas:**
  - ante un error de red o 5xx/408/−1000/−1001/−1006/−1007, consulta la orden por id 6 veces cada 3 s; si no aparece, lanza `Reintento` (`eth81.py:576-590,801-802`);
  - `escribir()` solo repite ante −1021 y 429/−1003 (`eth81.py:203-216`).
- **Stops** (`eth81.py:634-667,825-837`):
  - pone el nuevo, comprueba que está visible y cancela el viejo;
  - si el stop inicial falla, vende y pasa a pausa;
  - ante −2021 vende;
  - sin velas pone un stop de protección en el último nivel conocido o a −10 %;
  - usa `workingType = CONTRACT_PRICE` y `priceProtect = false`.
- **Permisos:** los errores 401, 451, −1022, −2014 y −2015 generan un aviso «ATENCION» (`eth81.py:133-135,1268-1272`).

### 8.6 Pruebas: ¿sin red y con mocks?

| Archivo | ¿Red? | ¿Claves? | ¿Ejecutable aquí? | Motivo |
|---|---|---|---|---|
| p1_paridad.py | no | no | no | Requiere eng8, eng9, data8 y los parquet del autor; escribe en la carpeta del bot |
| p2_simulacion.py | no (*mock*) | ficticias | no | Requiere datos del autor (8h, 1m, `live_update`) |
| p3_comparar.py | no | no | no | Requiere `p2_<esc>.json`, que no están incluidos |
| **p4_casos.py** | **sí** | ficticias | no | `cmd_configurar` crea un tema de ntfy y `Bot.avisar` publica en `https://ntfy.sh` sin parchear (`p4_casos.py:289-340`). También requiere datos del autor |
| p5_servicio.py | no | ficticias | **sí** | Parchea ciclo, latido, avisos, espera y registro |
| simx.py | no | no | no | Binance simulado; requiere datos del autor |
| eth81_rev1..4.py | sí | sí | no | Revisiones anteriores del bot, no son pruebas |
| INSTALAR.sh | — | — | prohibido | No ejecutado: solo escribe `~/eth81/eth81.py` y comprueba su sha |

### 8.7 Ejecuciones realizadas

Todas en el scratch, sin red (`unshare -n`), con `python3 -I`.

1. **`p5_servicio.py`, copia sin cambios:**
   - latidos `[True, True, False, True, False, True]`;
   - 4 avisos «Error que se repite» y 1 «ATENCION»;
   - **RESULTADO: OK**.
2. **Paridad independiente** con el arnés `harness/parity_csv.py`:
   - datos: CSV de 8 h verificados (AUD-0006), 2023-01-01 → 2025-12-31;
   - `eth81.simular` da **25/25 operaciones idénticas** a la huella en 2024-2025;
   - las 45 operaciones de `trades_replica.csv` desde 2024 coinciden con las 45 de la huella;
   - las 20 operaciones de 2026 quedan sin verificar: no hay datos independientes y es el holdout de ORACLE;
   - solo se compararon marcas de tiempo; no se calcularon rendimientos.
3. **Riesgo hasta el stop**, descriptivo (`harness/riesgo_stop.py`):
   - 22 señales entre 2023-03 y 2024-12, fuera de las ventanas protegidas, con k = 1;
   - riesgo = exposición × 3 ATR / precio: mediana **5,36 %** del capital (rango 3,94–7,22 %);
   - **22 de 22 superan el 1,5 %**;
   - con k = 1,25 se multiplica por 1,25.

Los arneses están en `/tmp/claude-0/s/475129371819/scratchpad/m009_eth/harness/` y sus salidas en `/tmp/claude-0/s/475129371819/scratchpad/m009_eth/`. Ese scratch puede borrarse; los resultados quedan copiados en `experiments/results/M009_eth_inventory.json`, bajo `verificaciones_ejecutadas`.

### 8.8 Choques con la gobernanza de ORACLE
- Las rutas de escritura apuntan a producción (ORACLE solo admite paper, testnet o simulador).
- k = 1,25 permite exposición de 1,25×, por encima del 1× de la regla 5, y no tiene validación.
- El riesgo por operación es de 4 a 7 % del capital, frente al 1–1,5 % de la regla 6.
- El margen cruzado con 3× compromete toda la cuenta de futuros.
- El modelo de costes de v8 usa 2 pb en los stops; ORACLE usa 3 pb.
- El secreto de la API se guarda en texto plano.
- Los avisos (tamaños, capital) van a un servicio público de terceros (ntfy.sh).

## 9. Archivos por operación y copias

### operaciones_v8_eth_diagnostico.csv

`ETH_TREND_v8_1_autopsia/resultados/operaciones_v8_eth_diagnostico.csv`: 153 filas × 26 columnas, generado por `codigo/36_diagnostico_perdedoras.py:21-30` con datos de `32_autopsia_v8.py:51-128`.

**Identificación y resultado:**
- `n_op`: número de la operación, de 1 a 153.
- `senal_utc`: cierre de la vela de señal (UTC), igual a `entrada_utc`, la apertura de la vela de entrada.
- `salida_utc`: salida real. En los stops es el minuto del toque según velas de 1 m (corrección D2).
- `horas`: duración hasta la salida real.
- `why`: motivo de salida; puede ser `stop`, `senal_eth`, `senal_btc` o `senal_ambos`.
- `tipo`: GANADORA, FALLO_INMEDIATO, GIRO_BTC, SHOCK, DESGASTE, LATIGAZO, DEVOLUCION o COSTE (`32_autopsia_v8.py:112-127`).
- `net`: neto en USDT, con comisiones, 2 pb de deslizamiento y funding, sobre un capital compuesto que parte de 1.000.

**Trayectoria (en unidades de R = 3 ATR de la señal):**
- `res_R`: resultado.
- `mfe_R` y `mae_R`: excursión máxima favorable y adversa.

**Variables en la vela de señal (`feat9.py`):**
- `x_dist_ema_atr` = (cierre − EMA90) / ATR14.
- `dist_ema_tramo`: tramo de la distancia, cerrado a la derecha: «<0,25» incluye 0,25.
- `x_btc_dist_ema_atr`: la misma distancia para BTC.
- `x_er_45`: *efficiency ratio* de 45 velas.
- `x_n_cross_45`: cruces de la EMA en 45 velas.
- `x_vol_30d`: volatilidad anualizada.
- `x_fund_last`: último funding.

**Eventos:**
- `fomc_en_op` e `ipc_en_op`: hubo FOMC o IPC dentro de la operación.
- `stop_tras_evento_8h`: el stop llegó en las 8 h siguientes a un comunicado.
- `evento_registro_en_op`: evento del registro dentro de la operación; ese registro no está en el paquete.
- `shock_z`: peor rendimiento de 8 h dentro de la operación, medido en desviaciones.

**Bloque y comparación con v8.1:**
- `bloque`: explora (≤ 2022), valida (2023-2024) o test (2025-2026).
- `a3_estado`: evitada, misma o modificada, según el solapamiento con v8.1.
- `a3_neto_en_ventana`: neto de las operaciones v8.1 que se solapan. Puede contar dos veces la misma (afirmación f).

### Otros archivos del mismo paquete

- **`perdedoras_v8_eth_diagnostico.csv`:**
  - mismas 26 columnas;
  - 100 filas, las de `net` ≤ 0.
- **`top15_perdedoras_contexto.csv`:**
  - 15 filas × 14 columnas: `n_op`, fechas, `horas`, `why`, `tipo`, `net`, `res_R`, `mfe_R`, `x_dist_ema_atr`, `a3_estado`, `contexto` y `fuente` (URL de noticias);
  - ningún guion lo genera;
  - las fuentes externas no se verificaron.
- **`33_candidatos_A_B.csv`:**
  - 25 candidatos (A1-A10 y B1-B15);
  - columnas: Δ del Sharpe total y por bloque, ΔCAGR, Δcaída, Δperdedoras, Δganadoras, réplica, c1, c2, c3, placebo y estado.
- **`34_cribado_exploracion.csv`:**
  - 62 variables (575 operaciones de exploración, 9 activos);
  - columnas: medianas de ganadoras y perdedoras, efecto, p y q de Benjamini-Hochberg.
- **`35_posthoc.json`:**
  - banda de 0,25 a 1,0, efecto por año, distancia a la EMA (ETH y 9 activos), coeficientes del metamodelo y salida antes de FOMC/IPC.
- **`36_diagnostico.json`:**
  - comparación con A3, tipos, eventos, salidas, duraciones y top-15.
- **No existe una lista de operaciones de v8.1 con PnL.** Solo hay:
  - la réplica de v8.3 (`trades_replica.csv`: 107 señales y salidas, sin PnL);
  - la huella (`p1_resultado.json`: 45 operaciones).

### Copias en `knowledge/eth_lineage/`

Son 21 archivos, verificados contra los originales; las sumas están en `knowledge/eth_lineage/SHA256SUMS`.

- **De v8** (resultados agregados):
  - `01_rejilla_eth.csv`, `02_walk_forward.csv`, `05_rejilla_otros_activos.csv` y `06_rejilla_eth_con_puertas.csv`;
  - `07_resumen_validacion.json`, `08_final_v8.json` y `09_variantes_tradingview.csv`.
- **De la autopsia y v8.1** (`resultados/`):
  - por operación: `operaciones_v8_eth_diagnostico.csv`, `perdedoras_v8_eth_diagnostico.csv` y `top15_perdedoras_contexto.csv`;
  - candidatos y cribado: `33_candidatos_A_B.csv`, `33_detalle_por_activo.json`, `34_cribado_exploracion.csv` y `34_patrones_meta.json`;
  - análisis posteriores y resumen: `35_posthoc.json`, `36_diagnostico.json`, `37_tradingview_bandas.json`, `38_posthoc_btc_banda.json` y `autopsia_resumen.json`.
- **Listas por operación con las reglas de v8.1:** `trades_replica.csv` y `p1_resultado.json`.
- **No se copió** ningún CSV de velas OHLC.

## 10. Faltantes y cifras irreproducibles

- **Archivos originales:**
  - zips de v6.1, v8, v8.1 y v8.3;
  - Pine original de v6.1 (solo hay el prefijo de su sha, `497ee72daa157e41`).
- **Código y datos del autor:**
  - `common.py`, que importan `D_funding…`, `F_funding…` y `23_final_v8.py`; sin él no se reproducen las cifras de v6.1 con funding ni las referencias de v8;
  - toda la raíz de datos del autor (`data/bars/*.parquet`, `raw_btc2019`, `raw_multi`, `macro`, `live_update`, `out/`).
- **Faltantes de v8:**
  - `DESVIACIONES_V8.md`;
  - los resultados 03 y 04;
  - los guiones de la prueba de truncado y del cotejo de 32 diseños.
- **Faltantes de la autopsia y v8.1:**
  - `operaciones_v8_todos_los_activos.parquet`, `operaciones_v8_eth.csv` y `_previo_bug_unidades/`;
  - `05_EVENT_LEDGER.csv`.
- **Faltantes de v8.3:**
  - `auditoria_v8_3/datos/*.csv`, `auditor_a/exp/*`, `crosscheck_pandas.py` e `inspect_data.py`;
  - `p2_<esc>.json`;
  - una auditoría de la revisión 5.
- **Cifras que no se pueden reproducir con lo entregado:**
  - todas las métricas de v6.1, v8 y v8.1;
  - el número 32 de la prueba al céntimo;
  - los 67/67 chequeos (p4 necesita datos y además usa la red);
  - el 293,58 de la simulación (p2 necesita datos).

## 11. Preguntas abiertas

1. ¿Hay una prueba externa de la fecha de los sellos (commit, correo, publicación)?
2. ¿De dónde salen y con qué licencia los parquet del autor (ETH 1m/8h/1d y funding)? ¿Y los datos de FRED y las noticias?
3. v8.1 da 106 operaciones (`37_tradingview_bandas.json`, hasta 2026-11-12) y p1 da 107 (datos hasta 2026-11-30).
   - La diferencia probable es la operación del 2026-11-04 16:00 al 2026-11-05 08:00.
   - No se puede verificar sin los datos del autor.
4. ¿Qué evidencia respalda k = 1,25? ¿Se activó alguna vez?
5. ¿Se llegó a operar dinero real con `eth81.py` (`prueba-orden` o modo real)? ¿Con qué revisión?
6. ¿Cómo cambian las métricas de v8.1 con el funding real en 2024-2026? La simulación del bot (293,58) lo omite y modela el stop de forma optimista.
7. El riesgo por operación (mediana del 5,4 %) es incompatible con las reglas de capital de ORACLE. ¿Se reevalúa con un riesgo del 1 %, o la línea B se limita a investigación?

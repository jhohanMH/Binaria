# Base forense de operaciones — v1 (M009, línea C2-C5)

**Código:**
- `src/oracle/forensics/trades.py`, con pruebas en `tests/test_forensics_m009.py`;
- importación y análisis: `experiments/m009_forensics.py` → `experiments/results/M009_forensics.json`.

## 1. Esquema unificado
- **Obligatorias:** experimento, versión, instrumento, lado, instantes de señal, entrada y salida,
  rendimiento bruto y neto, y procedencia.
- **Procedencia:**
  - OBSERVED: del motor del autor;
  - RECONSTRUCTED: motor propio;
  - INFERRED;
  - MISSING.
- **Separación estricta:**
  - `PRE_ENTRY`: conocidas antes de entrar, las únicas utilizables por una regla;
  - `POST_HOC`: MAE, MFE, resultado, duración y eventos durante la operación, solo para diagnóstico.
  - `assert_pre_entry()` rechaza cualquier regla que use una variable retrospectiva.
- **Importadas:**
  - las 153 operaciones de v8 del autor (OBSERVED) con 6 variables previas: distancia a la EMA en
    ATR, distancia de BTC, eficiencia a 45 velas, cruces, volatilidad a 30 días y último funding;
  - las 156 de la reproducción propia (RECONSTRUCTED).
- **Fuera de alcance en v1:**
  - noticias y eventos macro con hora verificable: los paquetes los traen sin licencia declarada;
  - spread y liquidez a nivel de libro.

## 2. Autopsia (153 operaciones de v8; clasificación retrospectiva, NO causal)

| Categoría | n | Neto (USDT) |
|---|---|---|
| Ganadoras | 53 | +19.678 |
| Dirección incorrecta: nunca fue a favor (MFE < 0,25 R) | 51 | −4.361 |
| Giro del filtro BTC (cambio de régimen) | 24 | −1.276 |
| Pérdida ordinaria (ruido dentro del stop) | 17 | −1.653 |
| Devolvió ganancia (MFE ≥ 1 R y acabó perdiendo) | 5 | −144 |
| Movimiento insuficiente para costes | 3 | −37 |

- **Concentración** (afirmación h, confirmada): las 10 mejores suman 13.099,72 frente a 12.206,52 de
  neto; el resto suma −893,21. En la reconstrucción: 1.350 frente a 1.268.
- **Robustez por simulación completa** (`ETH_TREND_AUDIT.md` §7): perder los 10 mejores episodios
  baja la CAGR de 47,3 % a 12,2 %.

## 3. Evaluación de modificaciones frente a filtros aleatorios equiparados
Cada filtro se compara con 3.000 filtros al azar que quitan el MISMO número de operaciones, en total
y dentro de cada bloque temporal (exploración, validación, test).

| Filtro | Quitadas | Perdedoras evitadas | Ganadoras sacrificadas | Neto quitado | Percentil frente al azar (global / por bloque) |
|---|---|---|---|---|---|
| Entradas a ≤ 0,25 ATR de la EMA (afirmación g) | 40 | 35 | 5 | +280 | 0,92 / 0,94 |
| Entradas a ≤ 0,5 ATR (aprox. de la banda v8.1) | 71 | 58 | 13 | +4.078 | 0,74 / 0,80 |
| Volatilidad a 30 días en el tercio alto | 51 | 31 | 20 | +2.648 | 0,71 / 0,54 |
| ≥ 3 cruces de la EMA en 45 velas | 91 | 65 | 26 | +6.939 | 0,56 / 0,60 |

**Lectura:**
- **Ningún filtro mejora el neto:** todos quitan neto positivo, porque cuestan grandes ganadoras.
- **Mejor que el azar:** el de 0,25 ATR supera al azar (percentil 0,92-0,94), porque quitar al azar
  suele llevarse alguna ganadora enorme.
- **Por operación no basta:** esta evaluación ignora la dependencia de trayectoria (reentradas). La
  banda real de v8.1 medida por reejecución completa da +0,8 puntos de CAGR (48,1 % frente a
  47,3 %) con 41 operaciones menos.
- **Estado:** son hipótesis de descubrimiento (H-021…H-025), no mejoras demostradas.

## 4. Pendiente (v2)
- Ampliar la base con las operaciones reconstruidas de M006, M007 y M008 y del libro binario
  prospectivo.
- Variables de contexto con licencia clara: OI y funding de Vision, ya disponibles.
- Árboles, LightGBM con SHAP descriptivo y modelos de supervivencia, cuando haya muestra
  suficiente (153 operaciones no bastan sin sobreajuste).

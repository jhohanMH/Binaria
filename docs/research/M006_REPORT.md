# Misión 006 — Descubrimiento y desarrollo de una estrategia de futuros (informe)

**Fecha:** 2026-12-06 · **Estado:** {{STATUS}}

## 1. Resumen
{{SUMMARY}}

## 2. Capacidades usadas (inspección real)
- **Conector Binance (MCP) del usuario.** Se usó solo para lectura: filtros y comisiones de
  producción, precios y funding en vivo. No se envió ninguna orden, transferencia ni cambio de cuenta.
  Desde el contenedor de desarrollo la API de producción responde 451; el conector funciona porque
  corre en la infraestructura del conector.
- **Agentes especializados:**
  - **A, investigación y derechos de datos:** revisión de literatura y de los términos de datos;
  - **C, futuros y microestructura:** especificaciones de producción;
  - **D, auditor adversarial:** revisión del código ANTES del cribado; encontró 2 sesgos críticos y
    los demás puntos de §4.
  El investigador principal integró, decidió y ejecutó.
- **Cómputo:** Python (polars, numpy, LightGBM, scikit-learn), walk-forward, bootstrap por bloques,
  Holm y pruebas automáticas. No se usó computación exótica: no aportaba valor medible.
- **Interfaz móvil:** artifact de claude.ai con el conector Binance del usuario en solo lectura y una
  base de datos del propio artifact.

## 3. Datos y derechos
- **Fuente de investigación:** Binance Vision (licencia de investigación; `docs/research/M006_DATA_RIGHTS.md`):
  - perpetuos ETHUSDT y BTCUSDT: velas de 1 h con volumen tomador real y funding liquidado;
  - prima perpetuo/índice de 1 h;
  - posicionamiento cada 5 min: OI y ratios largo/corto.
- **No disponible en histórico:** liquidaciones; libro solo desde 2023; mejores precios solo
  2023-05…2024-03. No se simuló flujo de órdenes a partir de OHLC.
- **Defectos del origen tratados:**
  - filas de metrics desordenadas desde 2024-03-04 (DEC-040);
  - tramos con OI = 0, tratados como ausentes (adenda §8).
- **Uso en vivo:** la señal se calcula con datos de la API oficial (conector del usuario), nunca con
  Vision (DEC-039).

## 4. Método (prerregistrado: `docs/research/PREREGISTRATION_EXP-0009.md`)
- **Ventanas:**
  - DEV 2022-2023 para descubrir;
  - 2024-01-08 … 2025-12-31 para seleccionar (la reserva 2025 ya no era limpia);
  - holdout 2026 para UNA confirmación de la estrategia congelada y publicada.
- **Familias:** 14 familias de reglas (318 variantes) y un modelo LightGBM (H-029).
  - Mecanismos: funding y prima, OI y liquidaciones, flujo tomador, tendencia condicionada a
    eficiencia, compresión de volatilidad, estacionalidad horaria y de liquidación, guía BTC→ETH,
    ratio de varianzas, tendencia diaria (H-030 y H-032) y funding negativo extremo (H-031).
  - Las tres últimas se añadieron por la literatura, antes de ejecutar.
- **Costes:** comisión taker 0,05 % por lado (tarifa real de la cuenta), deslizamiento 0,01 % por
  lado (0,03 % en stops) y funding real liquidado.
- **PnL:** lineal del contrato USDT-M.
- **Walk-forward por familia:** la variante se elige solo con operaciones que terminan antes del
  pliegue, con 2 días de embargo. El resultado es el de la familia, no el del mejor parámetro.
- **Multiplicidad:** cribado permisivo (p < 0,10); selección con Holm y α = 0,05; confirmación única
  con α = 0,05.
- **Auditoría adversarial previa:** el agente D halló dos sesgos críticos (PnL logarítmico; funding
  en la salida) y otros menores. Todo se corrigió y publicó antes del cribado (adenda §7).

## 5. Resultados
{{RESULTS}}

## 6. Estrategia
{{STRATEGY}}

## 7. Capital de 50 USDT
- **ETHUSDT** (producción, verificado): nocional mínimo 20 USDT y paso 0,001 ETH.
  - La orden mínima es ≈ 0,015 ETH (≈ 20,8 USDT a 1.390): el 42 % del capital, a 1× y con margen
    aislado.
  - El riesgo hasta el stop depende de la distancia del stop. Con stops muy anchos, el tamaño mínimo
    puede superar el 1,5 % de riesgo y el sistema se abstiene.
- **BTCUSDT:** incompatible. La orden mínima ≈ 88 USDT supera el capital.
- **Objetivo aspiracional (500 USDT):** con 1× y un nocional del 40-50 % del capital, multiplicar
  por diez exigiría rendimientos que ninguna evidencia de esta investigación respalda. No se usa
  apalancamiento para compensar.

## 8. Interfaz móvil
{{DASHBOARD}}

## 9. Limitaciones
{{LIMITS}}

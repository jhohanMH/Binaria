# Decisión de lanzamiento — 2026-12-06

# ⛔ NOT READY

**No se recomienda depositar 50 USDT ni operar con dinero real.** No existe ninguna estrategia con una
expectativa neta positiva demostrada:
- ni las señales binarias confirmadas, operadas como futuros;
- ni las estrategias nativas de futuros.

La infraestructura de ejecución sí está construida y probada. Puede usarse sin dinero real en paper,
testnet o Binance Demo Trading. El modo `live` está **bloqueado por código**: no hay certificado de
preparación, y `oracle-live run --mode live` termina con «BLOQUEADO».

## 0bis. Misión 007 (2026-12-07): sigue NOT READY
- **Búsqueda:** universo multiactivo de 30 perpetuos, 14 familias y 126 variantes, con un protocolo
  prerregistrado de cribado, selección, ronda 2 y confirmación única.
- **Resultado:** **sin ventaja demostrada.** La mejor candidata, el carry de funding transversal,
  no se confirmó (+3,45 pb/día, p 0,16; −10,7 pb/día en 2026-H2).
- **Decisión:** no depositar. Si algún día se validara, haría falta ≈ 500 USDT, no 50.
- **Informe:** `docs/research/M007_REPORT.md`.

## 0. Actualización de la Misión 006 (2026-12-06): sigue NOT READY
- **Búsqueda:** se buscó una estrategia propia de futuros con 14 familias (318 variantes) y un modelo
  LightGBM, con un protocolo prerregistrado de tres tramos (`docs/research/M006_REPORT.md`).
- **Resultado:** ninguna superó la selección 2024-2025. La mejor candidata, H-023 «tendencia
  eficiente» en ETHUSDT, se congeló y se probó una sola vez en 2026: **NO CONFIRMADA**
  (−42,8 pb por operación, p = 0,77; DEC-041).
- **Capital:** con 50 USDT tampoco sería operable con la regla de riesgo: harían falta ≈ 200 USDT.
- **Decisión:** se mantiene **NOT READY**, sin depósito y sin dinero real.
- **Panel móvil:** https://claude.ai/artifact/2HGvoMi6VqqHtGu8XNndVq. Muestra la candidata en
  observación (simulada; EXP-0013) con datos de la API oficial vía el conector del usuario, en solo
  lectura.

## 1. Auditoría y recuperación (estado verificado hoy)

| Elemento | Estado verificado | Evidencia |
|---|---|---|
| Repositorio | `main` publicado en GitHub hasta `1dd1592` (EXP-0007) antes de esta entrega; el resto se publica en esta entrega | `docs/PUBLICATION.md` |
| SR-01 (EXP-0004) | REFUTED 6/6; H-016 RECHAZADA | `experiments/results/EXP-0004.json` |
| C13, C20, C25 (EXP-0005 → 0007) | CONFIRMADAS **como señales binarias** sobre precios de referencia de Binance (Holm 0,0496); prospectiva desde 2026-12-06T02:07Z | `docs/strategies/ORACLE-CONFIRMED-2025.md` |
| Reproducibilidad | Todos los scripts de EXP-0008 se reejecutaron con resultados idénticos (descubrimiento y evaluación reciente sobre el commit limpio `2db5a27`). Los artefactos congelados se cargan con verificación SHA-256 | `experiments/results/EXP-0008_*.json` |
| Pruebas | Suite completa en verde; ruff y mypy (estricto) sin incidencias | `uv run pytest`, `uv run ruff check`, `uv run mypy` |
| Holdout 2026 | Sin tocar | `logs/holdout_access.jsonl` (local) |
| Experimentos anteriores | Ninguno alterado ni repetido | `git log` |

## 2. Ruta de binarias: NO HABILITADA

C13, C20 y C25 tienen ventaja estadística sobre la dirección del precio de Binance a 15 min. Para
convertirla en operaciones hacen falta cuatro cosas, y **ninguna está verificada en una plataforma
legítima**:
1. **Pago real:** el equilibrio es del 55,6 % con un pago de 0,80.
2. **Reglas de liquidación:** precio de referencia y empates.
3. **Latencia.**
4. **Concordancia** del precio de la plataforma con Binance.

Lo que se sabe de Quotex (`docs/FASE_0_VIABILIDAD.md` §A):
- la CNMV (España, 2021) advirtió que no está autorizada;
- no tiene una API oficial verificable;
- su mercado OTC no es verificable;
- el buscador de la CMF (Chile) queda pendiente de consulta por el usuario.

En la UE, ESMA prohibió las binarias para minoristas, y las autoridades nacionales mantienen medidas
permanentes al menos igual de estrictas. **Sin una plataforma legítima verificada, la ruta no se
habilita.**

## 3. Ruta de futuros (Binance USDⓈ-M): infraestructura lista, estrategia no

| Criterio | Estado | Evidencia |
|---|---|---|
| Expectativa neta positiva fuera de muestra | ❌ **No**. Walk-forward negativo en las 3 familias y los 2 activos; la mejor configuración a posteriori es +0,21 en ETH 2024 (IC que incluye 0) y −0,31 en ene–feb 2025 | `docs/research/EXP-0008_FUTURES.md` §2–3 |
| Señales binarias confirmadas como futuros | ❌ **No**. Ventaja bruta de 0,6–6 pb frente a un coste de 7–11 pb; la entrada maker sufre selección adversa | EXP-0008 §1 |
| Robustez | ❌ Inestable entre periodos | EXP-0008 §3 |
| Capital de 50 USDT | ✅ **ETHUSDT** compatible a 1×, con un riesgo real del 1,0–1,5 % (lo fija el mínimo de 20 USDT; se abstiene con stops > ~3,5 %). ❌ **BTCUSDT** incompatible (mínimo de 50 USDT = 100 % del capital; para el 1 % harían falta ≥ 108–194 USDT) | EXP-0008 §4 |
| Conector oficial | ✅ `binance-sdk-derivatives-trading-usds-futures` 19.0.0 (fijado) | `pyproject.toml`, `uv.lock` |
| WebSocket con reconexión, respaldo REST, sincronización horaria | ✅ Probado contra el stream público de testnet (SDK oficial) y con pruebas unitarias | `src/oracle/live/feed.py`, `tests/test_live_components.py` |
| Filtros, precisión, nocional mínimo, cantidad | ✅ Leídos de `exchangeInfo` al arrancar; validados en las pruebas | `filters.py`, `sizing.py` |
| Órdenes idempotentes, stops (orden algorítmica), conciliación, interruptores, reinicio, 1× y margen aislado al arrancar | ✅ 33 pruebas del sistema de ejecución (una requiere red), incluida la reproducción exacta del backtest | `tests/test_live_engine.py`, `tests/test_live_components.py` |
| Ciclo completo y pruebas de fallo | ✅ **En SIMULADOR**: autoprueba superada (20 pasos: rechazos de precisión, mínimo y reduce-only; respuesta perdida sin duplicar; reinicio con restauración del stop; vela duplicada; conciliación del PnL) | `oracle-live selftest --mode paper` |
| Ejecución confirmada en **Binance Demo Trading** | ❌ **No ejecutada**. Desde el entorno de desarrollo la API de Binance responde 451 («restricted location»), y las claves de Demo deben crearse y usarse en el equipo del usuario. No se presenta la simulación como ejecución en Demo | — |
| Panel y manual | ✅ | `oracle-live dashboard`, `docs/LIVE_DEPLOYMENT_GUIDE.md` |
| Puerta de dinero real | ✅ Bloqueada (sin certificado) | `src/oracle/live/gate.py`, prueba `test_cli_live_run_is_blocked` |

## 4. Estrategias
- **Principal:** `FUT-TSMOM-ETH-1H` (`docs/strategies/FUT-TSMOM-ETH-1H.md`), definida por completo y
  **solo para paper, testnet o Demo**. No está habilitada para capital.
- **Alternativa:** ninguna habilitada.
  - La variante BTC es incompatible con 50 USDT y fue negativa en 2024.
  - C13/C20/C25 solo valen como binarias.

## 5. Qué haría falta para cambiar el veredicto
1. **Una estrategia nueva:**
   - descubierta solo en DEV y congelada (hash publicado);
   - confirmada en datos **posteriores a su congelamiento** (prospectiva);
   - con expectativa neta positiva tras comisiones, funding y deslizamiento, e IC 95 % por encima de 0.
2. **La autoprueba en Demo Trading superada** en el equipo del usuario
   (`oracle-live selftest --mode demo`) y **al menos 4 semanas en Demo** sin incidencias del motor.
3. **Verificación en la app de Binance de producción:**
   - comisiones de la cuenta;
   - nocional mínimo de ETHUSDT;
   - intervalo de funding;
   - elegibilidad del país y la cuenta para futuros.
4. **Un certificado** `config/live/READINESS_CERTIFICATE.json` con veredicto `READY_FOR_LIVE_PILOT`,
   emitido con esa evidencia.
5. **Al arrancar en real:** la confirmación explícita del usuario (`ORACLE_LIVE_CONFIRM`).

Mientras tanto, el uso responsable es **Demo o paper** para familiarizarse con el sistema. Nada de este
repositorio es asesoramiento financiero. La ruta de binarias sigue su prueba prospectiva, que no
autoriza dinero real.

## 6. Licencias de datos
- **Investigación:** se hizo con Binance Vision (CC BY-NC-SA), solo para investigación histórica. No se
  publican datos ni modelos entrenados; solo sus huellas.
- **Motor:** no carga datos de Binance Vision. Solo usa datos de la API del propio venue, con sus
  términos de uso.

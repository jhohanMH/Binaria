# Misión 006 — Estado y reanudación (punto de control)

**Actualizado:** 2026-12-06 ~09:20 UTC · **Commit:** ver `git log -1` en `main`.

## Hecho
1. **Capacidades:**
   - Binance MCP del usuario disponible (solo lectura: velas, prima, funding, comisiones, filtros);
   - especificaciones de producción verificadas en `experiments/results/M006_binance_production_specs.json`:
     ETHUSDT con mínimo de 20 USDT y paso 0,001; BTCUSDT con mínimo de 50 USDT y paso 0,001 (orden
     mínima ≈ 88 USDT); comisiones 0,02 % maker y 0,05 % taker.
2. **Derechos de datos:** `docs/research/M006_DATA_RIGHTS.md` (DEC-039). Lo derivado de Vision no se
   opera; se re-deriva con la API oficial.
3. **Datos (EXP-0009 inputs):** prima de 1 h (ETH, BTC) y metrics de ETH (OI y ratios; DEC-040). Los
   metrics de BTC se están descargando (`experiments/exp_0009_build_inputs.py`, se reanuda desde RAW).
4. **Laboratorio:** `src/oracle/futures/lab.py`, `hypotheses.py` (H-018…H-032) y `ml.py` (H-029),
   auditados por el agente D. Correcciones publicadas antes del cribado (adenda §7). H-018 registrada.
5. **Cribado DEV de ETH:** ejecución corregida (adenda §8), en `experiments/results/EXP-0009_dev_screen.json`:
   - **avanza solo H-018 FUNDING_CROWD:** 72 operaciones OOF, +70,8 pb netos, Sharpe 1,28, p 0,0595,
     5 de 6 pliegues; el walk-forward eligió z = 1,5 y h = 24 en los 6 pliegues;
   - el resto no pasa: ML −16/−22 pb; tendencia diaria −11 pb; estacionalidad −15 pb.
6. **Motor de evento** que reproduce el laboratorio, **estado en vivo** desde la API, **panel móvil**
   (`dashboard/m006_mobile.html`, sin publicar todavía) y **scripts de selección, robustez y
   confirmación** (publicados antes de sus resultados).

## Siguiente tarea ejecutable
1. Esperar a que `EXP-0009_inputs.json` tenga `BTCUSDT_PERP|metrics_daily`. Si la descarga se cortó,
   relanzarla con `uv run python experiments/exp_0009_build_inputs.py`.
2. Cribado de BTC con `uv run python experiments/exp_0009_dev_screen.py --assets BTCUSDT_PERP`.
3. Selección con `uv run python experiments/exp_0010_selection.py --descriptive H023_EFFICIENT_TREND H019_PREMIUM_REV`.
   Las familias descriptivas no son elegibles: solo dan contexto.
4. Si hay principal:
   - escribir `config/strategies/m006_frozen.json` con lo que congeló EXP-0010 (familia, params,
     stop_k y texto de la regla);
   - publicar y luego ejecutar `uv run python experiments/exp_0011_confirmation.py` UNA vez;
   - después, `experiments/exp_0010_robustness.py`.
5. **Panel:**
   - refrescar el funding (conector Binance, `futures_usds.getFundingRateHistory`, ≥ 300) y las velas
     de 1 h (≥ 240) a JSON;
   - ejecutar `experiments/m006_update_state.py`;
   - publicar `dashboard/m006_mobile.html` como artifact y declarar `db` y `mcp` (solo
     `futures_usds_klineCandlestickData`);
   - escribir el estado con `db_write` en `state/current`.
6. **Documentos:** informe `docs/research/M006_REPORT.md`, DECISIONS, EXPERIMENT_LOG, PROJECT_STATUS
   y README.

## Reglas que no cambian
- El holdout 2026 se abre una sola vez y solo después de publicar la estrategia congelada.
- Sin dinero real ni órdenes.
- El conector Binance se usa solo para lectura.

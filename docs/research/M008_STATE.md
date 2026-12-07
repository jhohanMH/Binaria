# Misión 008 — Plan y punto de control

**Inicio:** 2026-12-07.

**Estado (2026-12-07 01:45 UTC, punto de control 3):**
- Prerregistro publicado antes de calcular (942039e); H-020 registrada.
- **Desarrollo (04a001d, ejecución única):**
  - pasa **M8_ALWAYS_HEDGED** (cobertura pasiva): +0,81 pb/día fuera de muestra, t 7,0, 9/11 pliegues, Holm < 0,05;
  - las familias con selección no son elegibles: la rotación consume más que el funding cobrado.
- **Congelamiento publicado antes de abrir la confirmación (229b103):** `config/strategies/m008_frozen.json`.
- **Confirmación en curso:**
  - ingesta auditada de los 20 activos en 4 procesos (`m007_data.py` + `m008_data.py`, 2024-11…2026-11, mismo motivo y ventanas);
  - la simulación se ejecuta UNA vez con `uv run --no-sync python experiments/m008_screen.py --phase confirm`, que salta lo ya ingerido;
  - la primera llamada se detuvo durante la ingesta, antes de evaluar nada: la ingesta serie tardaba ~3 h.
- **Hechos, pendientes de publicar:**
  - capital: `experiments/m008_capital.py` → `M008_capital.json`;
  - libro SIMULADO: `experiments/m008_paper.py` → `M008_paper_snapshot.json` y registro `M008_paper_ledger.jsonl`;
  - panel: `dashboard/m008/index.html`, con datos de `experiments/m008_build_dashboard.py`.
- **Siguiente:**
  1. confirmación → publicar `M008_confirmation.json`;
  2. veredicto A/B/C según §8 del prerregistro;
  3. `m008_build_dashboard.py` → republicar el artifact 2HGvoMi6VqqHtGu8XNndVq (añadir `spot_tickerPrice` a la declaración de capacidades);
  4. M008_REPORT.md, DECISIONS, PROJECT_STATUS, README, KNOWN_LIMITATIONS y CLAUDE.md (ruta del panel);
  5. pytest, ruff, mypy y push.

## Decisiones de partida (con evidencia)
- **Ya probado, no se repite:**
  - las 126 variantes de M007;
  - H-018 y M7_XS_CARRY, que siguen como observaciones independientes;
  - el flujo de alta frecuencia: ≤ 2,5 pb frente a 10-12 pb de coste (M007_MICROSTRUCTURE).
- **Conectividad comprobada el 2026-12-07 (curl, sin eludir nada):**
  - Bybit API: bloqueada por geolocalización (403). No se elude.
  - public.bybit.com (archivo histórico): accesible.
  - OKX: API pública de funding accesible (~3 meses); su archivo histórico tiene funding desde
    2022-03 (ver `M008_DATA_SOURCES.md`).
  - Deribit: API pública accesible; casi solo BTC y ETH.
  - Binance: api y fapi bloqueadas (451); se usa el conector MCP de solo lectura.
  - Binance Vision: no publica liquidaciones de UM (404).
- **Línea principal nueva: carry cubierto spot-perpetuo en Binance.**
  - Operación: largo spot + corto perpetuo en el mismo activo, neutral al precio.
  - Mecanismo: cobra el funding que pagan los largos apalancados.
  - Nunca se ha probado en ORACLE: M7_XS_CARRY era una cartera de perpetuos largo/corto entre
    activos, con riesgo relativo de precio.
  - Se puede ejecutar desde la app de Binance y podría caber en 50 USDT, porque spot y perpetuo
    tienen mínimos de ~5 USDT.
- **Línea secundaria:** convergencia de la prima (perpetuo caro frente al índice). Es el mismo
  instrumento cubierto, con otra regla de entrada.
- **Arbitraje entre exchanges:**
  - solo un estudio descriptivo de muestra corta (OKX ~3 meses, Deribit BTC y ETH);
  - exige una segunda cuenta, que el usuario no tiene;
  - no es ejecutable por el usuario.

## Ventanas (resultado del registro de accesos)
- **Usadas:**
  - activos del universo M007 en 2025-02-19 … 2026-12-01;
  - BTC y ETH en 2025-2026.
- **Confirmación M008:** un universo NUEVO de activos fuera de M007, definido por regla antes de
  ver rendimientos, en 2025-02-19 … 2026-12-01, más lo prospectivo.

## Próximo paso
1. Universo nuevo por regla (volumen de 2024-12, sin M007 ni BTC/ETH, con par spot USDT).
2. Prerregistro M008.
3. Ingesta: spot de 1 h (M007 y nuevo) y perpetuos del universo nuevo.

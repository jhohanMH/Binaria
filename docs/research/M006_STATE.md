# Misión 006 — Estado para reanudar (punto de control)

**Actualizado:** 2026-12-06. Rama `main` publicada en GitHub. Ver `docs/research/M006_REPORT.md`.

## Hecho
1. **Datos:**
   - metrics de 5 min (OI y ratios) y prima horaria de ETHUSDT y BTCUSDT, 2022-2025, desde
     Binance Vision (EXP-0009_inputs.json);
   - especificaciones de producción leídas con el conector Binance del usuario, en solo lectura
     (M006_binance_production_specs.json).
2. **Laboratorio** `src/oracle/futures`: 14 familias (318 variantes), LightGBM, walk-forward,
   bootstrap y Holm. La auditoría adversarial se corrigió antes de ejecutar (prerregistro EXP-0009 §7-8).
3. **EXP-0009, cribado DEV 2022-2023:** en ETH solo pasa H-018 (funding extremo); en BTC pasan H-018,
   H-023 y H-031.
4. **EXP-0010, selección 2024-2025 con Holm sobre 4:** ninguna pasa. No hay estrategia principal.
5. **EXP-0012, prerregistrada:**
   - la mejor candidata, H-023 EFFICIENT_TREND en ETHUSDT [L=24, er=0,4, h=48] con stop de
     15 × ATR24, se congeló y publicó (3dc326b) antes de abrir 2026;
   - confirmación única en el holdout 2026-01-01…2026-12-01: **NO CONFIRMADA**, −42,8 pb por
     operación, 98 operaciones, p = 0,77.
6. **Diagnóstico post hoc** (EXP-0012_diagnostics.json): pierde en bruto (−30,7 pb), sobre todo los
   largos (−82 pb). La familia tiene 12 de 18 variantes positivas en 2026, pero la correlación de
   rangos entre selección y 2026 es −0,40: elegir la variante no aportó información.
7. **Robustez** (EXP-0010_robustness.json) y **capital** (M006_capital.json): con 50 USDT el riesgo
   hasta el stop de la orden mínima es ≈ 6 % del capital, y el motor se abstiene en el 100 % de las
   señales. Capital necesario ≈ 200 USDT con el 1,5 % y ≈ 300 USDT con el 1 %.
8. **Panel móvil publicado:** https://claude.ai/artifact/2HGvoMi6VqqHtGu8XNndVq
   - artifact privado; capacidad `mcp` limitada a `futures_usds_klineCandlestickData` del conector
     «Binance MCP»;
   - calcula la regla en el teléfono, con el núcleo JS probado contra Python
     (tests/test_dashboard_core.py);
   - fuente: `dashboard/m006/index.html`; `experiments/m006_build_dashboard.py` incrusta la
     validación.

## Pendiente / siguiente
- **Observación prospectiva** (prerregistro EXP-0013): datos posteriores a 2026-12-07, el único tramo
  limpio que queda para ETH/BTC.
- **Prueba entre activos** de la familia H-023 (propuesta EXP-0014, en el informe §10). Requiere
  prerregistro antes de ejecutar.
- **El holdout 2026 ya está usado:** no sirve para confirmar nada más (DEC-041).

## Reglas vigentes
- No operar con dinero real.
- No usar 2026 para elegir parámetros.
- No hacer force-push.
- No subir datos brutos.
- Atribución en los commits.

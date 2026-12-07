---
name: oracle-update-dashboard
description: Actualizar y republicar el panel móvil de ORACLE (artifact de claude.ai) con la estrategia vigente, conservando la capacidad mcp de solo lectura de velas de Binance.
---
# Actualizar el panel móvil

1. **Edita la fuente:** `dashboard/m007/index.html` (vigente; `dashboard/m006/` es el panel de M006).
   Cartera M007: `experiments/m007_paper.py` (funding y precios del conector, solo lectura) y
   `experiments/m007_build_dashboard.py`.
   - El núcleo de cálculo va en `<script id="core">`, sin DOM.
   - El núcleo debe reproducir la implementación de Python y probarse con Node:
     `tests/test_dashboard_core.py` o equivalente.
2. **Incrusta la validación publicada** con `experiments/m006_build_dashboard.py`, o el script de
   la estrategia vigente.
3. **Prueba antes de publicar:**
   - `uv run --no-sync pytest -q tests/test_dashboard_core.py`;
   - prueba de humo con Playwright y un conector simulado, sin errores de JS.
4. **Publica:** `publish_files` sobre el slug existente `0a5edacd-5953-4af8-b876-ab372a43be70`,
   con `base_version` de `get_artifact`.
   - Capacidades: solo `mcp` con herramientas de lectura de mercado (hoy
     `futures_usds_symbolPriceTicker`), nunca `tool_execute` ni herramientas de órdenes.
   - Si añades una herramienta: declara primero y publica después.
5. **Etiquetas:** HISTÓRICO, SIMULADO, DEMO y REAL. REAL nunca muestra operaciones inexistentes.

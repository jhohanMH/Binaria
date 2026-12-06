---
name: oracle-run-research
description: Ejecutar el flujo reproducible de investigación multiactivo de ORACLE (M007) por etapas reanudables (universo, ingesta, cribado DEV, selección, congelamiento, confirmación, capital), sin repetir descargas ni experimentos ya hechos.
---
# Flujo de investigación M007 (reanudable)

El diseño está en `docs/research/M007_WORKFLOW.md`. Etapas, siempre desde la raíz del repositorio:

1. **Universo:** `uv run --no-sync python experiments/m007_universe.py`. Reutiliza los archivos de
   `data/raw/m007_universe_scan/`.
2. **Ingesta DEV y selección:** `uv run --no-sync python experiments/m007_data.py`. Omite lo que ya
   está en `experiments/results/M007_inputs.json`.
3. **Cribado y selección:** `uv run --no-sync python experiments/m007_screen.py`. Guarda cada
   variante en `experiments/results/m007_cache/` y no la recalcula.
4. **Congelamiento:** `experiments/m007_freeze.py`, después del prerregistro de la adenda.
5. **Confirmación** (una vez, tras publicar lo congelado): primero
   `experiments/m007_data.py --start 2025-02 --end 2026-11 --allow CONFIRMATION_RESERVE_2025,HISTORICAL_BLIND_HOLDOUT --reason "..."`;
   después `experiments/m007_confirm.py`.
6. **Capital:** `experiments/m007_capital.py`. Necesita los filtros de producción en
   `experiments/results/M007_production_specs.json`.

**Antes de cada etapa:** comprueba que el resultado anterior está publicado (`git log`) y que la
etapa no se ha ejecutado ya. Ver la skill `oracle-preregister`.

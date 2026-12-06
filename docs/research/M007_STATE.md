# Misión 007 — Punto de control para reanudar

**Actualizado:** 2026-12-06 (etapa A en curso).

## Hecho
- **Auditoría y capacidades:** `docs/research/M007_CAPABILITIES.md`.
- **Prerregistro publicado** (`25ad42d`): `docs/research/PREREGISTRATION_M007.md`, con universo,
  ventanas, criterios y capital.
- **Motor de carteras y familias:**
  - motor: `src/oracle/futures/multi.py` (11 pruebas);
  - familias: `multi_families.py`, 10 familias y 102 variantes.
- **Scripts:**
  - universo: `experiments/m007_universe.py`;
  - ingesta: `m007_data.py`;
  - carga: `m007_common.py`;
  - cribado y selección: `m007_screen.py`.
- **Configuración de Claude Code:** `CLAUDE.md`, `.claude/` (7 especialistas, 3 skills, reglas y
  hook `guard.py` que bloquea órdenes, cuenta, modo real, secretos y registros inmutables).

## En curso
- **Universo:** escaneo de Vision; resultado en `experiments/results/M007_universe.json`.
- **Especialistas en marcha:**
  - 1, literatura y derechos;
  - 2, microestructura;
  - 6, filtros de producción y capital;
  - 7, auditoría previa al cribado.

## Siguiente
1. **Ingesta del universo:**
   - DEV: `m007_data.py --start 2022-01 --end 2023-12`;
   - SELECCIÓN: `--start 2024-01 --end 2025-01`.
2. **Exploración en DEV** por los especialistas 3, 4 y 5.
3. **Adenda de familias** y cribado `m007_screen.py --phase dev`, publicado.
4. **Selección** (`--phase sel`), congelamiento, confirmación única, capital, panel y auditoría
   final.

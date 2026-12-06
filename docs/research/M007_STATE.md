# Misión 007 — Punto de control para reanudar

**Actualizado:** 2026-12-06 23:45 UTC (etapa C: cribado DEV en ejecución).

## Hecho y publicado
- **Prerregistro** (`25ad42d`) y **adenda** (`7b7fec8`): 14 familias y 126 variantes; criterios,
  ventanas, confirmación y capital.
- **Universo por regla** (`8a899b4`): top 30 por volumen de 2021-12, incluidos los retirados.
- **Ingesta completa DEV + SELECCIÓN:** 165 conjuntos en `M007_inputs.json`. Calidad DEV ≥ 98 %
  (LUNA 17 %, retirada).
- **Motor** `multi.py` con las correcciones de la auditoría (`43bd982`). Familias en
  `multi_families.py` y `multi_families_extra.py`; capital en `capital.py`.
- **Informes de especialistas:**
  - literatura y derechos;
  - microestructura (ninguna familia de alta frecuencia);
  - capital y filtros de producción;
  - auditoría previa.
- **Interrumpidos por el límite de uso:** funding/posicionamiento y ML. El director integró
  M7_ML_RANK.

## En curso / siguiente
1. `experiments/m007_screen.py --phase dev`: resultado en `experiments/results/M007_dev_screen.json`.
   Publicarlo tal cual.
2. `--phase sel`, solo con las familias que pasen DEV. Publicar.
3. `experiments/m007_confirm.py --freeze`, publicar y después `--confirm`, una sola vez. La
   confirmación ingiere 2025-02…2026-11 de los 28 activos sin BTC ni ETH; usar 3 procesos como en
   la ingesta DEV.
4. Capital (`capital.py` con la cartera congelada), panel, manual de Binance App, informe y
   auditoría final.

## Lecciones operativas
- El límite de uso de 5 h se agotó dos veces con 3-4 especialistas en paralelo: como mucho 1-2 a
  la vez.
- La ingesta va en 3 procesos con candado (`M007_inputs.json`), cada uno a ≥ 1 s entre peticiones.

# Misión 007 — Punto de control (cerrada)

**Actualizado:** 2026-12-07. **Resultado: C — SIN VENTAJA DEMOSTRADA**
(`docs/research/M007_REPORT.md`).

## Cadena publicada (en orden)
1. **Protocolo:** prerregistro `25ad42d` → universo `8a899b4` → correcciones de la auditoría
   previa `43bd982` → adenda `7b7fec8`.
2. **Ronda 1:**
   - cribado DEV `0d18a9a`: pasa XS_PREMIUM;
   - selección `24decfd`: falla; nada que congelar.
3. **Ronda 2:**
   - prerregistro `4e580ac`;
   - resultados `M007_r2.json`: mejor candidata XS_CARRY;
   - congelamiento `18e225d`.
4. **Confirmación única** `4032176`: NO CONFIRMADA (+3,45 pb/día, p 0,162).
5. **Cierre:** capital `704deee`; panel `8e98226`; auditoría final `1224cd7`, sin CRÍTICO ni MAYOR.

## Estado vivo
- **Panel:** «ORACLE · panel M007» (https://claude.ai/artifact/2HGvoMi6VqqHtGu8XNndVq).
  - Muestra la cartera SIMULADA del carry.
  - Actualizar cada 72 h: `experiments/m007_paper.py` + `m007_build_dashboard.py`
    (`docs/M007_ANDROID_GUIDE.md`).
- **Registro prospectivo:** `experiments/results/M007_paper_ledger.jsonl`. Re-evaluación a 12 meses.
- **H-019:** EN_INVESTIGACION (observación).

## Ventanas
- **Usadas:** la confirmación 2025-02-19…2026-12-01 de los activos distintos de BTC y ETH (por esta
  prueba) y el holdout ETH/BTC 2026 (M006).
- **Limpio:** solo lo prospectivo, desde 2026-12-07.

# Misión 007 — Flujo de investigación (reproducible y reanudable)

El director (agente principal) orquesta, integra y decide. Los especialistas trabajan en paralelo,
cada uno sobre sus propios archivos. Todo paso que produce evidencia deja un archivo en
`experiments/results/` o `docs/research/` y un commit publicado.

```
            ┌────────────── A. RECONSTRUCCIÓN ──────────────┐
            │ auditoría del repo + inventario de capacidades │ → M007_CAPABILITIES.md
            │ universo por regla (datos 2021-12)             │ → M007_universe.json
            │ prerregistro del protocolo                     │ → PREREGISTRATION_M007.md (publicado)
            └──────────────────────┬─────────────────────────┘
       ┌───────────────┬───────────┼────────────┬───────────────┬──────────────┐
  Esp.1 literatura  Esp.2 micro-  Esp.6 ejecu-  Esp.7 auditor   ingesta (fondo)
  y derechos        estructura    ción/capital  adversarial     m007_data.py
  (web)             (Vision DEV)  (conector)    (código)        (Vision, SHA-256)
       └───────────────┴───────────┬────────────┴───────────────┴──────────────┘
                                   ▼
            B. EXPLORACIÓN (solo DEV): Esp.3 funding/posicionamiento · Esp.4 ML
               · Esp.5 multiactivo → propuestas de familias con rejillas pequeñas
                                   ▼
            Integración por el director → ADENDA del prerregistro (familias finales) → publicada
                                   ▼
            C. CRIBADO DEV oficial (m007_screen.py --phase dev) → publicado
            C. SELECCIÓN (m007_screen.py --phase sel) → Holm · PBO · DSR · placebo → publicado
                                   ▼
            D. CONGELAMIENTO (archivo + huellas) → publicado → CONFIRMACIÓN única
               (activos nunca abiertos en 2025-02-19…2026-12-01) → publicada
                                   ▼
            E/F. PRODUCCIÓN Y CAPITAL: cartera en paper, panel móvil, tablas de capital
                                   ▼
            G. AUDITORÍA FINAL (Esp.7) → conclusión A / B / C
```

## Contradicciones y revisión
- Cada especialista entrega evidencia (archivo y números) y sus límites. Una opinión no es una
  entrega.
- El director contrasta las propuestas: mecanismo, solapamiento con familias ya probadas y coste
  frente a la ventaja esperada. Solo integra lo que puede probarse con los datos disponibles en las
  tres ventanas.
- El auditor revisa el código antes del cribado y el conjunto final antes de publicar conclusiones.
- Un hallazgo CRÍTICO se corrige y se publica antes de ejecutar.

## Reanudación sin repetir trabajo
- **Universo:** los archivos de 2021-12 se guardan en `data/raw/m007_universe_scan/`.
- **Ingesta:** `experiments/results/M007_inputs.json` lista lo ya ingerido. Los RAW se verifican
  por SHA-256 y no se descargan dos veces.
- **Panel:** caché local en `data/derived/m007/`, por huella de símbolos, fechas y conjuntos.
- **Variantes:** el PnL diario de cada una se guarda en `data/derived/m007/variants/`, por huella
  de familia, parámetros, rebalanceo y panel.
- **Estado:** punto de control humano en `docs/research/M007_STATE.md`, actualizado en cada etapa.
- **Procedimiento:** ver la skill `.claude/skills/oracle-run-research/`.

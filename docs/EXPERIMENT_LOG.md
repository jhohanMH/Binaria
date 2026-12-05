# Registro de experimentos

Se registran **todos** los experimentos, incluidos los fallidos. Ningún experimento se borra.
Cada entrada indica: tipo, pregunta, diseño fijado antes de ejecutar, datos, versión de código, resultado y uso del holdout.

---

## EXP-0001 — Fidelidad de etiquetas con velas frente a operaciones
- **Tipo:** calidad de datos / metodología. **No** evalúa ninguna hipótesis predictiva.
- **Script:** `experiments/exp_0001_label_resolution.py` · **Resultado:** `experiments/results/EXP-0001.json`
- **Pregunta:** ¿con qué frecuencia una etiqueta reconstruida con velas de 1 minuto difiere de la reconstruida con operaciones individuales?
- **Diseño:** BTCUSDT (Binance spot), 2024-01-02; decisiones cada 60 s; latencia 1 s; horizontes 60/300/900 s; 2 decimales; regla `LAST_AT_OR_BEFORE`.
- **Datos:** `real_trades.BTCUSDT.a3c8b28bad6f70d9` (exacto), `real_bars.BTCUSDT.a8b84e2188a27755` (aproximado).
- **Holdout:** no se accede (datos de 2024).

| Horizonte | Decisiones | Discrepancias | Tasa | Empates exactos |
|---|---|---|---|---|
| 60 s | 1.438 | 40 | 2,78 % | 4 |
| 300 s | 1.434 | 21 | 1,46 % | 3 |
| 900 s | 1.424 | 14 | 0,98 % | 0 |

- **Conclusión:** las etiquetas con velas no son aptas para validar contratos de 60 s (DEC-008).
- **Limitaciones:** un día, un activo, una fuente. Magnitud orientativa, no estimación general.
- **Versión de código:** la indicada en el JSON de resultados.

---

## EXP-0001-v2 — Descomposición y sensibilidad a referencias de precio (amplía EXP-0001)
- **Estado:** DISEÑO REGISTRADO (2026-12-05, antes de ejecutar). EXP-0001 (v1) y su resultado no se modifican.
- **Script:** `experiments/exp_0001_v2_label_reference_sensitivity.py` (el diseño completo está en su docstring) · **Resultado previsto:** `experiments/results/EXP-0001-v2.json`
- **Datos:** semana 2024-01-01..07 (`METHODOLOGY_SANDBOX_2024W01`), BTCUSDT/ETHUSDT spot, índice, precio de marca y bid/ask del perpetuo (1 día, BTC).
- **Control:** debe reproducir la cifra de v1 (BTCUSDT 2024-01-02, 60 s: 40/1.438).

## EXP-0002 — Potencia estadística formal
- **Estado:** DISEÑO REGISTRADO (2026-12-05, antes de ejecutar).
- **Script:** `experiments/exp_0002_power_analysis.py` · **Resultado previsto:** `experiments/results/EXP-0002.json`
- **Nota de diseño:** la verificación empírica calcula solo retardos SOLAPADOS; los no solapados (información predictiva) se omiten a propósito.

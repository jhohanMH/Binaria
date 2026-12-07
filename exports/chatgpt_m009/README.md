# Paquete de transferencia para ChatGPT — ORACLE M009 (2026-12-07)

**Contenido:** `resumen_m009.json` con resultados AGREGADOS. No incluye secretos, claves ni velas.
Los datos de Binance Vision tienen licencia solo de investigación y no se redistribuyen.

**Documentos clave del repositorio** (github.com/jhohanMH/Binaria):
- `docs/research/M009_REPORT.md`: resumen y bloqueos.
- `docs/research/BINARY_RECOVERY.md`, `PREREGISTRATION_M009_BINARY.md`,
  `BINARY_PLATFORMS_CHILE.md`.
- `docs/research/ETH_TREND_AUDIT.md`, `ETH_TREND_LINEAGE.md`.
- `docs/research/DISCOVERY_ENGINE.md`, `TRADE_FORENSICS.md`.

**Código relevante:**
- `src/oracle/futures/ethtrend.py`: motor independiente.
- `src/oracle/forensics/trades.py`: base forense.
- `src/oracle/binary/`: análisis secuencial y libro.

## Decisiones tomadas
1. **ETH TREND:** PROMETEDORA_NO_CONFIRMADA. v8, v8.1 y v8.3 congeladas. `eth81.py` no se ejecuta,
   porque escribe en Binance sin modo de solo lectura.
2. **C13, C25 y C20:** en prospectiva con su protocolo original, más un monitor siempre válido. Sin
   cambiar reglas.
3. **H1-H5:** propuestas como descubrimiento (H-021…H-025), sin ventaja atribuida.

## Incertidumbres
- **ETH TREND:** su ventaja depende de ~10 grandes tendencias en 6,75 años. Sin ellas, la CAGR baja
  a ~12 %.
- **Riesgo por operación:** el stop implica ~5 % de pérdida por operación, frente a la regla de
  1-1,5 %.
- **C20:** su acierto puede venir en parte del sesgo bajista de 2025 (86 % PUT).

## Preguntas técnicas pendientes (para auditoría cruzada)
1. ¿Hay alguna forma reproducible de recrear la familia de 96 diseños de v8 sin el `common.py` del
   autor?
2. ¿Qué tamaño de muestra prospectiva haría falta para distinguir C25 (57,8 %) del equilibrio
   (55,6 %) con potencia del 80 %?
3. Para la banda adaptativa (H1): ¿qué variable de ruido usar que no sea función de la misma EMA?
4. ¿Debería el stop de 2 ATR (mayor Sharpe en la sensibilidad) tratarse como hipótesis prospectiva
   o es sobreajuste dentro de muestra?

# Gobernanza de datos y experimentos (ORACLE)

1. **Ventanas** (`config/settings.yaml`): sandbox 2024-W01, reserva 2025-02-19…2025-12-31,
   holdout 2026-01-01…2026-12-01, exclusión 2026-12-01…06 y prospectiva desde 2026-12-06. Para
   abrirlas: `ws.datasets.load(..., holdout="allow_only", allow_windows=(...), reason=...)`, después
   de publicar el prerregistro.
2. **Activos ya abiertos en ventanas protegidas:** solo BTC y ETH (verificado en
   `logs/holdout_access.jsonl` el 2026-12-06). Sus datos de 2025-2026 no sirven para confirmar.
3. **Orden obligatorio:** prerregistro publicado → ejecución única → publicación del resultado, sea
   cual sea. Prohibido ajustar parámetros después de ver una confirmación.
4. **Multiplicidad:**
   - el resultado es el de la familia (walk-forward), no el del mejor parámetro;
   - Holm entre familias elegibles;
   - PBO ≤ 0,5;
   - se informa el Deflated Sharpe.
5. **Costes siempre:**
   - 0,05 % de comisión taker por lado y deslizamiento de 1 pb (3 pb en stops);
   - funding real;
   - PnL lineal USDT-M y exposición bruta ≤ 1×.
6. **Capital:** riesgo objetivo del 1 % y techo del 1,5 % hasta el stop. Si el mínimo del exchange
   obliga a superarlo, el sistema se abstiene. Sin martingala y sin apalancamiento para compensar.
7. **Especialistas:** cada uno escribe solo en sus archivos. El director integra los módulos
   compartidos y es el único que hace commit.

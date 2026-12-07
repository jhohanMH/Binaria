# Emuladores TradingView de v6.1 (copias preservadas, no integradas)

- **Origen:** `ETH_GRID_v61_ajustes_en_codigo.zip` (SHA-256 `9a7d6b7d…`), carpeta `entrega_v61/src/`.
- **Formato:** se guardan con extensión `.txt` para que nadie los importe ni los ejecute por
  accidente. Son código de terceros que no se ha revisado como seguro.
- **Uso previsto:** referencia para detectar sesgos de ejecución intravela (orden de máximo y
  mínimo dentro de la vela, llenado de stops).
  - El motor propio de ORACLE (`src/oracle/futures/ethtrend.py`) ya evalúa los stops hora a hora.
  - Integrar estos emuladores exige revisarlos y escribir pruebas de paridad. Queda pendiente
    (M009_REPORT §6).

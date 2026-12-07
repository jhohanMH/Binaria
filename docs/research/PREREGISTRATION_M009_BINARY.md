# Addendum M009 al protocolo prospectivo de C13, C25 y C20

**Publicado el 2026-12-07, antes de cargar ningún dato del periodo prospectivo.** No modifica
`docs/PREREGISTRATION_EXP-0006.md` §6: lo complementa.

## 1. Lo que NO cambia
- **Reglas, modelos y umbrales:** los congelados en `experiments/candidates/EXP-0006_candidates.json`
  (SHA-256 `5bb57415…`). Los artefactos se verifican por hash al cargarse.
  - **C13:** `HOUR_REV[θ=2]` ETHUSDT, 900 s.
  - **C20:** `GBM` BTCUSDT, 900 s, τ = 0,60.
  - **C25:** `META[REV_Z[k=5, θ=2]]` ETHUSDT, 900 s, τ = 0,57.
- **Contrato:** MA0 sobre Binance spot 1 min.
  - Entrada en la apertura del minuto siguiente; liquidación en el cierre del minuto 15.
  - Empates reembolsados; pago de referencia 0,80; acierto de equilibrio 0,5556.
  - Sin solapes.
- **Veredicto oficial:** el de §6, con puntos de control el 2027-03-07 y el 2027-06-07, α = 0,025 por
  mirada y las reglas de §5.

## 2. Lo que se añade
1. **Monitor secuencial siempre válido** (`src/oracle/binary/sequential.py`):
   - por estrategia, el e-valor de la mezcla uniforme sobre (p0, 1) frente a H0: p ≤ p0;
   - umbral 1/α con α = 0,05/3 por estrategia (Bonferroni sobre las tres);
   - se informa la secuencia de confianza de Robbins al mismo α;
   - estados: `VENTAJA_SECUENCIAL` (e ≥ 1/α), `SIN_VENTAJA_SECUENCIAL` (cota superior < p0) y
     `EN_CURSO`.
   - Se puede consultar en cualquier momento sin inflar el error.
   - Es una afirmación distinta del veredicto de §6 y se informarán las dos, nunca la más
     favorable sola.
2. **Datos:**
   - velas de 1 min de Binance spot BTCUSDT y ETHUSDT, archivos diarios de Vision (T+1, solo
     investigación);
   - calentamiento desde el 2026-11-22: ventanas HISTORICAL_BLIND_HOLDOUT, ya usada para BTC y ETH,
     y EXCLUSION_2026_12_01_TO_06;
   - decisiones solo con instante de señal ≥ congelamiento (2026-12-06T02:07:10Z).
   - Carga en modo `allow_only` con motivo y auditoría.
3. **Libro con cadena de hashes** (`experiments/results/M009_binary_ledger.jsonl`):
   - solo anexión; una corrección es un registro nuevo;
   - se publica en GitHub en cada actualización, como marca de tiempo externa.
4. **Fuentes separadas, nunca mezcladas:**
   - `BINANCE_SPOT_MA0`: referencia T+1, calculada después del resultado
     (`registered_before_outcome = false`);
   - `PANEL_LIVE`: predicciones que el panel registra ANTES del resultado (C13 exacta; eventos
     base de C25 cuyo filtro se resuelve T+1 con datos ≤ señal; C20 solo T+1);
   - `DEMO_<plataforma>`: resultados de cuentas demo, introducidos por el usuario, con el precio y
     el pago de la plataforma;
   - `REAL`: deshabilitado.
5. **Divergencias por señal ejecutada en demo:**
   - precio de entrada y salida de la plataforma frente a Binance;
   - resultado distinto;
   - pago ofrecido;
   - retraso entre señal y ejecución;
   - señales no ejecutadas.
   - Una plataforma con precios propios (OTC) se evalúa aparte. Nunca se infiere su resultado
     desde Binance.

## 3. Lo prohibido
- Cambiar reglas, umbrales, modelos o el contrato.
- Volver a seleccionar entre variantes.
- Usar resultados prospectivos para recalibrar.
- Cualquier idea nueva es una hipótesis distinta con su propio prerregistro.

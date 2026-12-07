# Misión 008 — Plan y punto de control

**Inicio:** 2026-12-07.

**Estado (2026-12-07, punto de control 2):**
- Etapa A completa: recuperación, capacidades y fuentes (`M008_DATA_SOURCES.md`).
- Universo nuevo fijado por regla: `experiments/results/M008_universe.json`, 20 activos, 0 accesos
  previos en ventanas protegidas.
- Prerregistro publicado antes de calcular: `PREREGISTRATION_M008.md` (commit 942039e); H-020
  registrada.
- Ingesta spot mensual de 1 h del universo de desarrollo: `M008_inputs.json`. LUNA 2022-05 quedó
  excluido por integridad.
- H-018 descompuesta (descriptivo): `experiments/results/M008_H018_decomposition.json`.
- **Siguiente:** `experiments/m008_screen.py --phase dev` (una sola vez), publicar; después
  `--phase freeze`, publicar; después `--phase confirm`, publicar.

## Decisiones de partida (con evidencia)
- **Ya probado, no se repite:**
  - las 126 variantes de M007;
  - H-018 y M7_XS_CARRY, que siguen como observaciones independientes;
  - el flujo de alta frecuencia: ≤ 2,5 pb frente a 10-12 pb de coste (M007_MICROSTRUCTURE).
- **Conectividad comprobada el 2026-12-07 (curl, sin eludir nada):**
  - Bybit API: bloqueada por geolocalización (403). No se elude.
  - public.bybit.com (archivo histórico): accesible.
  - OKX: API pública de funding accesible (~3 meses); su archivo histórico tiene funding desde
    2022-03 (ver `M008_DATA_SOURCES.md`).
  - Deribit: API pública accesible; casi solo BTC y ETH.
  - Binance: api y fapi bloqueadas (451); se usa el conector MCP de solo lectura.
  - Binance Vision: no publica liquidaciones de UM (404).
- **Línea principal nueva: carry cubierto spot-perpetuo en Binance.**
  - Operación: largo spot + corto perpetuo en el mismo activo, neutral al precio.
  - Mecanismo: cobra el funding que pagan los largos apalancados.
  - Nunca se ha probado en ORACLE: M7_XS_CARRY era una cartera de perpetuos largo/corto entre
    activos, con riesgo relativo de precio.
  - Se puede ejecutar desde la app de Binance y podría caber en 50 USDT, porque spot y perpetuo
    tienen mínimos de ~5 USDT.
- **Línea secundaria:** convergencia de la prima (perpetuo caro frente al índice). Es el mismo
  instrumento cubierto, con otra regla de entrada.
- **Arbitraje entre exchanges:**
  - solo un estudio descriptivo de muestra corta (OKX ~3 meses, Deribit BTC y ETH);
  - exige una segunda cuenta, que el usuario no tiene;
  - no es ejecutable por el usuario.

## Ventanas (resultado del registro de accesos)
- **Usadas:**
  - activos del universo M007 en 2025-02-19 … 2026-12-01;
  - BTC y ETH en 2025-2026.
- **Confirmación M008:** un universo NUEVO de activos fuera de M007, definido por regla antes de
  ver rendimientos, en 2025-02-19 … 2026-12-01, más lo prospectivo.

## Próximo paso
1. Universo nuevo por regla (volumen de 2024-12, sin M007 ni BTC/ETH, con par spot USDT).
2. Prerregistro M008.
3. Ingesta: spot de 1 h (M007 y nuevo) y perpetuos del universo nuevo.

# Adenda del prerregistro M007 — familias definitivas y correcciones previas al cribado

**Publicada el 2026-12-06, antes de ejecutar el cribado oficial en DEV.** Desde aquí no se añade,
quita ni cambia ninguna familia o variante.

## 1. Familias definitivas: 14 familias y 126 variantes
| Familia | Mecanismo | Variantes | Origen |
|---|---|---|---|
| M7_XS_MOM | momentum transversal | 16 | prerregistro |
| M7_XS_REV | reversión transversal a corto plazo | 8 | prerregistro |
| M7_XS_CARRY | carry de funding (largo funding bajo / corto alto) | 18 | prerregistro |
| M7_XS_PREMIUM | prima perpetuo/índice | 12 | prerregistro |
| M7_TS_TREND | tendencia diversificada, 1/vol | 16 | prerregistro |
| M7_XS_LOWVOL | baja volatilidad | 8 | prerregistro |
| M7_XS_RESREV | reversión residual frente al mercado | 8 | prerregistro |
| M7_XS_TAKER | presión tomadora diaria | 8 | prerregistro |
| M7_XS_VOLSHOCK | choque de volumen | 4 | prerregistro |
| M7_FUND_TS | H-018 generalizada (z del funding por 8 h, con suelo) | 4 | prerregistro |
| M7_TS_BREAKOUT_ENS | conjunto de rupturas Donchian, solo largo/plano | 6 | especialista de literatura |
| M7_XS_MOM_VOLMAN | momentum gestionado por volatilidad o dispersión | 6 | especialista de literatura |
| M7_MKT_CARRY_GATE | cesta larga apagada con carry de mercado alto | 8 | especialista de literatura |
| M7_ML_RANK | ranking aprendido (logística / LightGBM), reentrenamiento mensual causal | 4 | director (línea ML) |

Referencia (no candidata): B_MARKET_LONG. El Deflated Sharpe usa 126 ensayos.

## 2. Resultado de los especialistas antes del cribado
- **Microestructura** (`docs/research/M007_MICROSTRUCTURE.md`, datos reales de Vision en DEV):
  - el flujo de alta frecuencia predice (IC 0,21 a 10 s en ETH), pero vale ≤ 2,5 pb frente a
    10-12 pb de coste taker;
  - la ejecución maker sufre selección adversa;
  - no hay bookTicker después del 2024-03-30.
  - **No se añade ninguna familia de alta frecuencia.** Solo se mantiene la presión tomadora diaria.
- **Literatura y derechos** (`M007_LITERATURE.md`, `M007_DATA_RIGHTS_UPDATE.md`):
  - aporta 3 familias;
  - evidencia previa baja para la mayoría.
- **Ejecución y capital** (`src/oracle/futures/capital.py`, `M007_production_specs.json`): da los
  mínimos y ticks de producción.
- **Auditoría adversarial previa** (`M007_AUDIT_PRESCREEN.md`): 8 MAYOR, corregidos antes del
  cribado (commit `43bd982`).
- **Funding/posicionamiento y aprendizaje automático:** los dos especialistas se interrumpieron por
  el límite de uso del usuario.
  - El director integra la línea ML como familia (M7_ML_RANK).
  - La pregunta de si el funding aporta información propia se responde con las familias de funding
    del cribado y con su descomposición económica.

## 3. Cambios de motor y costes (más estrictos; antes de ver resultados)
- **Deslizamiento por orden:** max(1 pb, ½ tick/precio), con los ticks de producción.
- **Huecos de datos y retiradas:** cierre al último cierre, sin arrastrar saltos. Los días sin datos
  no cuentan.
- **Funding:** el funding ausente es dato ausente, nunca 0. Los empates en el corte reparten el
  cupo.
- **Coste de cambio de variante** entre pliegues: una rotación completa.
- **Días sin posición:** los días de calentamiento sin posición no cuentan en el entrenamiento.
- **Placebo:** misma rotación (permutación fija de activos) y mismo walk-forward.
- **Calidad de datos en DEV** (verificada):
  - los 30 activos tienen ≥ 98 % de velas, salvo LUNA (17 %, retirada en mayo de 2022);
  - funding y prima ≥ 97 %.

## 4. Sin cambios
- Ventanas, criterios (DEV: p < 0,10 y ≥ 4/6 pliegues; SELECCIÓN: Holm < 0,05 y PBO ≤ 0,5),
  confirmación única (activos distintos de BTC y ETH, 2025-02-19 … 2026-12-01) y reglas de capital.
- **Sensibilidad informativa:** en las familias que pasen DEV se informa también el resultado sin
  LUNA, sin efecto en la decisión.

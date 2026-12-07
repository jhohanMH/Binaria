# ORACLE BINARY RECOVERY — C13, C25 y C20 (M009, línea A)

**Fecha:** 2026-12-07.

**Estado:** recuperadas íntegras y en prueba prospectiva. **Ninguna ventaja demostrada en una
plataforma real.**

## 1. Reglas y artefactos (congelados en EXP-0006; sin cambios)

| Id | Regla | Activo | Vencimiento | Artefactos |
|---|---|---|---|---|
| C13 | `HOUR_REV[θ=2]`: solo a las HH:00 UTC; CALL si z15 ≤ −2, PUT si z15 ≥ +2 | ETHUSDT | 15 min | Regla pura |
| C20 | `GBM` (LightGBM calibrado con 92 variables causales); CALL si p̂ ≥ 0,60, PUT si p̂ ≤ 0,40 | BTCUSDT | 15 min | `EXP-0006_GBM_900.joblib` |
| C25 | `META[REV_Z[k=5, θ=2]]`: evento z5 ≥ 2 en valor absoluto, filtrado si el meta-modelo da P ≥ 0,57 | ETHUSDT | 15 min | `EXP-0006_META_REV_Z_k5_900.joblib` |

- **Especificación:** `experiments/candidates/EXP-0006_candidates.json`, SHA-256 `5bb57415…`,
  congelada el 2026-12-06T02:07:10Z.
- **Variables:** `src/oracle/lab/features.py`, con σp = desviación de r(t−64)…r(t−5).
- **Integridad (2026-12-07):** los 8 modelos y los 2 HMM coinciden por SHA-256 con la
  especificación. Se verifican de nuevo en cada carga (`load_verified`).
- **Contrato MA0:**
  - entrada en la apertura del minuto siguiente a la señal;
  - liquidación en el cierre del minuto 15;
  - precios de Binance spot redondeados a 0,01; empates reembolsados.

## 2. Resultados históricos y su procedencia

| Id | Confirmación 2025 (no usada para elegir) | Acierto | EV con pago 0,80 [IC 95 %] |
|---|---|---|---|
| C13 | n = 271 | 62,7 % | +0,129 [+0,027, +0,231] |
| C20 | n = 481 | 60,9 % | +0,096 [+0,021, +0,177] |
| C25 | n = 2.380 | 57,8 % | +0,041 [+0,005, +0,078] |

- **Procedencia:**
  - `experiments/results/EXP-0007.json` (confirmación prerregistrada en
    `docs/PREREGISTRATION_EXP-0006.md` §5);
  - informe en `docs/strategies/ORACLE-CONFIRMED-2025.md`.
- **Pago:** 0,80 es una hipótesis. El equilibrio es 55,6 %.
- **Sesgo direccional de C20:**
  - opera PUT el 86 % de las veces;
  - su acierto queda al nivel del p99,9 de un aleatorio con la misma proporción PUT sobre los
    mismos minutos;
  - parte de su ventaja puede venir de la tendencia bajista de 2025.
  - Plan, sin tocar la regla:
    - informar el acierto por lado (CALL y PUT) en el libro prospectivo;
    - compararlo con el control aleatorio de igual proporción;
    - medir la proporción PUT frente a la del periodo.

## 3. Sistema prospectivo instalado (funciona ya)
- **Protocolo:**
  - §6 de EXP-0006 sin cambios: puntos de control 2027-03-07 y 2027-06-07, α = 0,025 por mirada;
  - addendum `PREREGISTRATION_M009_BINARY.md` (411be8e), con:
    - monitor siempre válido: e-valor de mezcla, α = 0,05/3, secuencia de confianza de Robbins;
    - fuentes separadas: referencia Binance T+1, panel en vivo, DEMO y REAL deshabilitado.
- **Colector T+1:**
  - `experiments/m009_binary_prospective.py`;
  - libro con cadena de hashes `experiments/results/M009_binary_ledger.jsonl` y resumen en
    `M009_binary_prospective.json`.
  - Datos hasta el 2026-12-06 (~22 h prospectivas): C13 0 operaciones; C20 3 (2 W, 1 L);
    C25 4 (2 W, 2 L). Las tres «en curso».
- **Panel Android** (https://claude.ai/artifact/5WYjEKCnRZ5fM7wnFAChb3):
  - C13 exacta y eventos base de C25 en vivo, con velas de 1 min del conector (solo lectura);
  - cada señal se guarda ANTES de vencer;
  - registro DEMO por plataforma y tipo de precio (mercado real u OTC);
  - exportación JSON.
  - Prueba de fidelidad: z del panel = Python a 1e-9.
- **Análisis secuencial:** `src/oracle/binary/sequential.py`, con pruebas (simulación bajo H0).

## 4. Plataformas desde Chile (`BINARY_PLATFORMS_CHILE.md`)
- **Ninguna autorizada por la CMF** para binarias ni contratos de evento cripto: la Ley 21.521 exige
  inscripción.
- **Excluidas:**
  - IQ Option, Quotex, Pocket Option, Olymp Trade, Binomo y ExpertOption: cotización propia y
    alertas de reguladores;
  - Deriv: sin binarias cripto y con alerta de la CMF;
  - Crypto.com: solo EE. UU.
- **Solo como sombra de datos públicos, sin dinero y con prerregistro propio (pendiente):**
  - OKX Event Contracts: 15 min, índice OKX, API pública con strike y liquidación;
  - Polymarket: los mercados horarios liquidan con la vela de 1 h de Binance.
- **Regla firme:** nunca se infiere el resultado de una plataforma con precios propios desde
  Binance. Cada fuente se registra aparte.

## 5. Cómo se actualiza
```bash
uv run --no-sync python experiments/m009_binary_prospective.py
```
- Después: `experiments/m009_build_dashboard.py`, republicar el panel y hacer commit del libro.

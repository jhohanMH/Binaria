# Prerregistro — EXP-0012 (Misión 006): confirmación única de la MEJOR CANDIDATA en el holdout 2026

**Escrito y publicado antes de descargar o leer ningún dato de 2026.** Fecha: 2026-12-06.

## 1. Contexto
- **EXP-0010 (selección):** ninguna familia elegible superó el protocolo (Holm sobre 4). Por eso no
  hay estrategia principal confirmada y no se declara ninguna ganadora.
- **Encargo (Misión 006, §11):** entregar la mejor candidata implementada y seguir investigando sin
  empezar de cero.
- **Holdout 2026:** el usuario pidió mantenerlo protegido «hasta que la estrategia y el protocolo
  estén congelados». Este documento congela ambos.

## 2. Elección de la candidata (criterio declarado ANTES del holdout)
- **Criterio:** entre las familias de ETHUSDT (el único activo compatible con 50 USDT) evaluadas en
  la selección, la que tiene media neta positiva **en DEV y en selección**, ambas fuera de muestra
  (walk-forward), y el mayor Sharpe en selección.

| Familia (ETH) | DEV OOF | Selección OOF |
|---|---|---|
| H-018 | +70,8 pb | **−36,3 pb** |
| **H-023 EFFICIENT_TREND** | **+41,7 pb** (4/6 pliegues) | **+57,9 pb** (7/8 pliegues, Sharpe 1,07, p 0,051) |
| H-031 | +20,4 pb | +68,7 pb (Sharpe 0,78, p 0,116) |

- **Candidata elegida: H-023 EFFICIENT_TREND en ETHUSDT.**
- **Advertencias registradas:**
  - en BTC, la misma familia ganó en DEV y perdió en selección (−71 pb);
  - la elección usa datos de selección: es post hoc;
  - el holdout es la evidencia que no está contaminada por ella.

## 3. Estrategia congelada (`config/strategies/m006_frozen.json`, generado por `experiments/exp_0012_freeze.py`)
- **Variante:** la que la regla de elección del prerregistro EXP-0009 (máxima t de la media neta por
  operación) escoge con las operaciones de 2022-01 … 2025-12 que terminan antes de 2026-01-01 menos
  2 días.
- **Stop de protección:** el menor k de {4, 6, 8, 10, 15} con el que salta en ≤ 5 % de las
  operaciones de DEV (misma regla que EXP-0010).
- **Costes:** 0,05 % de comisión y 0,01 % de deslizamiento por lado (0,03 % en stops), más el
  funding real.
- **Ningún parámetro se toca después de este commit.**

## 4. Prueba (`experiments/exp_0011_confirmation.py --reference EXP-0012`)
- **Datos:** velas de 1 h y funding de ETHUSDT, con calentamiento desde 2025-01-01 (reserva ya
  abierta). El holdout [2026-01-01, 2026-12-01) se descarga y lee con acceso auditado, en modo
  `allow_only`.
- **Ejecución:** una sola vez.
- **CONFIRMADA** si la media neta por operación es > 0 y p < 0,05 (unilateral, bootstrap de bloques
  de 7 días del PnL diario). En otro caso, **NO CONFIRMADA**.
- **Información adicional, sin efecto en el veredicto:** 2026-H1 (posible conocimiento previo del
  investigador: corte de conocimiento ~2026-06) y 2026-H2 por separado, y la referencia «siempre
  largo» con el mismo horizonte.

## 5. Consecuencias fijadas de antemano
- **CONFIRMADA:**
  - pasa a «candidata confirmada en datos históricos no vistos»;
  - siguiente paso, prueba prospectiva en Demo/paper (panel) antes de cualquier capital;
  - para operarla, re-derivación con datos de la API oficial (DEC-039).
- **NO CONFIRMADA:**
  - se queda como candidata en observación prospectiva (panel, simulada);
  - la investigación sigue con datos nuevos (prospectivos): no quedan datos históricos limpios.
- **En ningún caso** se habilita dinero real desde esta prueba.

# ORACLE-SR-01 — Resultados de EXP-0004 (generado automáticamente)

Ejecución: 2026-12-05T22:17:48.818856+00:00 · código `05941d1e786f0338e2195dd1e1f2acb71e6f8a83` · configuración 1.0.0.
Generado por `experiments/exp_0004_oracle_sr01.py`; no editar a mano.

## Familia confirmatoria (VALIDATION 2024, latencia 1 s, referencias estrictas, sin solapes, pago 0,80)

| Activo_h | EV | IC 95 % (bootstrap días) | p bruto | p Holm | Veredicto |
|---|---|---|---|---|---|
| BTCUSDT_60 | -0.0888 | [-0.1049, -0.0724] | 1.0000 | 1.0000 | **REFUTED** |
| BTCUSDT_300 (primario) | -0.0650 | [-0.0854, -0.0440] | 1.0000 | 1.0000 | **REFUTED** |
| BTCUSDT_900 | -0.0624 | [-0.0851, -0.0402] | 1.0000 | 1.0000 | **REFUTED** |
| ETHUSDT_60 | -0.1028 | [-0.1182, -0.0880] | 1.0000 | 1.0000 | **REFUTED** |
| ETHUSDT_300 (primario) | -0.0539 | [-0.0731, -0.0336] | 1.0000 | 1.0000 | **REFUTED** |
| ETHUSDT_900 | -0.0324 | [-0.0543, -0.0115] | 0.9985 | 1.0000 | **REFUTED** |

## SR-01 por periodo (latencia 1 s, estricta, sin solapes)

| Activo | h | Periodo | Operaciones | Acierto s/empates | IC Wilson | Empates | EV(0,80) reembolso | EV(0,80) empate=pérdida | Pago de equilibrio |
|---|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 60 | DEVELOPMENT | 36169 | 51.18 % | [50.66 %, 51.69 %] | 333 | -0.0781 | -0.0873 | 0.9540 |
| BTCUSDT | 60 | VALIDATION | 12391 | 50.58 % | [49.69 %, 51.46 %] | 113 | -0.0888 | -0.0979 | 0.9771 |
| BTCUSDT | 60 | ADDITIONAL | 1517 | 50.89 % | [48.37 %, 53.41 %] | 6 | -0.0836 | -0.0875 | 0.9649 |
| BTCUSDT | 60 | ALL | 50077 | 51.02 % | [50.58 %, 51.46 %] | 452 | -0.0809 | -0.0899 | 0.9600 |
| BTCUSDT | 300 | DEVELOPMENT | 20904 | 53.37 % | [52.69 %, 54.05 %] | 23 | -0.0393 | -0.0404 | 0.8737 |
| BTCUSDT | 300 | VALIDATION | 7881 | 51.94 % | [50.84 %, 53.04 %] | 5 | -0.0650 | -0.0656 | 0.9252 |
| BTCUSDT | 300 | ADDITIONAL | 962 | 53.22 % | [50.06 %, 56.36 %] | 0 | -0.0420 | -0.0420 | 0.8789 |
| BTCUSDT | 300 | ALL | 29747 | 52.99 % | [52.42 %, 53.55 %] | 28 | -0.0462 | -0.0471 | 0.8873 |
| BTCUSDT | 900 | DEVELOPMENT | 16005 | 53.15 % | [52.38 %, 53.92 %] | 2 | -0.0432 | -0.0434 | 0.8814 |
| BTCUSDT | 900 | VALIDATION | 6331 | 52.09 % | [50.85 %, 53.32 %] | 5 | -0.0624 | -0.0632 | 0.9199 |
| BTCUSDT | 900 | ADDITIONAL | 773 | 54.59 % | [51.07 %, 58.07 %] | 0 | -0.0173 | -0.0173 | 0.8318 |
| BTCUSDT | 900 | ALL | 23109 | 52.91 % | [52.26 %, 53.55 %] | 7 | -0.0476 | -0.0479 | 0.8900 |
| ETHUSDT | 60 | DEVELOPMENT | 33959 | 51.49 % | [50.96 %, 52.03 %] | 419 | -0.0723 | -0.0846 | 0.9421 |
| ETHUSDT | 60 | VALIDATION | 13087 | 49.81 % | [48.95 %, 50.67 %] | 76 | -0.1028 | -0.1086 | 1.0076 |
| ETHUSDT | 60 | ADDITIONAL | 1793 | 52.46 % | [50.14 %, 54.77 %] | 5 | -0.0555 | -0.0583 | 0.9062 |
| ETHUSDT | 60 | ALL | 48839 | 51.07 % | [50.63 %, 51.52 %] | 500 | -0.0798 | -0.0901 | 0.9579 |
| ETHUSDT | 300 | DEVELOPMENT | 19852 | 52.48 % | [51.78 %, 53.17 %] | 56 | -0.0553 | -0.0581 | 0.9057 |
| ETHUSDT | 300 | VALIDATION | 8315 | 52.55 % | [51.48 %, 53.63 %] | 15 | -0.0539 | -0.0557 | 0.9028 |
| ETHUSDT | 300 | ADDITIONAL | 1129 | 51.15 % | [48.24 %, 54.06 %] | 1 | -0.0792 | -0.0801 | 0.9549 |
| ETHUSDT | 300 | ALL | 29296 | 52.45 % | [51.87 %, 53.02 %] | 72 | -0.0558 | -0.0583 | 0.9067 |
| ETHUSDT | 900 | DEVELOPMENT | 15449 | 53.64 % | [52.85 %, 54.42 %] | 12 | -0.0345 | -0.0353 | 0.8644 |
| ETHUSDT | 900 | VALIDATION | 6673 | 53.76 % | [52.56 %, 54.95 %] | 4 | -0.0324 | -0.0330 | 0.8603 |
| ETHUSDT | 900 | ADDITIONAL | 908 | 53.19 % | [49.94 %, 56.42 %] | 0 | -0.0425 | -0.0425 | 0.8799 |
| ETHUSDT | 900 | ALL | 23030 | 53.65 % | [53.01 %, 54.30 %] | 16 | -0.0342 | -0.0349 | 0.8638 |

## Benchmarks (VALIDATION, misma convención)

| Activo | h | SR-01 acierto | Reversión simple | Momentum 5 min | Aleatorio p2,5–p97,5 |
|---|---|---|---|---|---|
| BTCUSDT | 60 | 50.58 % | 51.51 % | 50.31 % | 49.23 % – 50.97 % |
| BTCUSDT | 300 | 51.94 % | 52.32 % | 49.57 % | 49.05 % – 51.16 % |
| BTCUSDT | 900 | 52.09 % | 52.95 % | 49.23 % | 48.69 % – 51.20 % |
| ETHUSDT | 60 | 49.81 % | 51.45 % | 50.10 % | 49.20 % – 50.97 % |
| ETHUSDT | 300 | 52.55 % | 52.01 % | 49.32 % | 48.93 % – 51.08 % |
| ETHUSDT | 900 | 53.76 % | 52.85 % | 48.48 % | 48.91 % – 51.31 % |

## Desgloses descriptivos (SR-01, VALIDATION, latencia 1 s, estricta, sin solapes)

| Activo | h | Desglose | Categoría | Evaluables | Acierto s/empates | EV(0,80) |
|---|---|---|---|---|---|---|
| BTCUSDT | 60 | by_direction | CALL | 7021 | 50.98 % | -0.0816 |
| BTCUSDT | 60 | by_direction | PUT | 5370 | 50.06 % | -0.0981 |
| BTCUSDT | 60 | by_clock_phase | M15 | 698 | 46.03 % | -0.1702 |
| BTCUSDT | 60 | by_clock_phase | M5 | 1717 | 51.29 % | -0.0763 |
| BTCUSDT | 60 | by_clock_phase | OTHER | 9976 | 50.77 % | -0.0852 |
| BTCUSDT | 60 | by_regime | LOW | 2923 | 51.82 % | -0.0651 |
| BTCUSDT | 60 | by_regime | NORMAL | 7253 | 50.11 % | -0.0978 |
| BTCUSDT | 60 | by_regime | HIGH | 1622 | 49.81 % | -0.1032 |
| BTCUSDT | 60 | by_regime | EXTREME | 593 | 52.45 % | -0.0560 |
| BTCUSDT | 60 | by_regime | UNKNOWN | 0 | — | — |
| BTCUSDT | 300 | by_direction | CALL | 4407 | 52.99 % | -0.0462 |
| BTCUSDT | 300 | by_direction | PUT | 3474 | 50.62 % | -0.0888 |
| BTCUSDT | 300 | by_clock_phase | M15 | 440 | 51.94 % | -0.0650 |
| BTCUSDT | 300 | by_clock_phase | M5 | 1069 | 50.47 % | -0.0915 |
| BTCUSDT | 300 | by_clock_phase | OTHER | 6372 | 52.19 % | -0.0605 |
| BTCUSDT | 300 | by_regime | LOW | 1876 | 51.76 % | -0.0681 |
| BTCUSDT | 300 | by_regime | NORMAL | 4657 | 51.80 % | -0.0675 |
| BTCUSDT | 300 | by_regime | HIGH | 1012 | 51.68 % | -0.0698 |
| BTCUSDT | 300 | by_regime | EXTREME | 336 | 55.65 % | 0.0018 |
| BTCUSDT | 300 | by_regime | UNKNOWN | 0 | — | — |
| BTCUSDT | 900 | by_direction | CALL | 3515 | 51.94 % | -0.0651 |
| BTCUSDT | 900 | by_direction | PUT | 2816 | 52.27 % | -0.0590 |
| BTCUSDT | 900 | by_clock_phase | M15 | 335 | 56.29 % | 0.0131 |
| BTCUSDT | 900 | by_clock_phase | M5 | 863 | 49.94 % | -0.1010 |
| BTCUSDT | 900 | by_clock_phase | OTHER | 5133 | 52.17 % | -0.0608 |
| BTCUSDT | 900 | by_regime | LOW | 1601 | 52.79 % | -0.0497 |
| BTCUSDT | 900 | by_regime | NORMAL | 3728 | 51.35 % | -0.0756 |
| BTCUSDT | 900 | by_regime | HIGH | 756 | 53.57 % | -0.0357 |
| BTCUSDT | 900 | by_regime | EXTREME | 246 | 54.07 % | -0.0268 |
| BTCUSDT | 900 | by_regime | UNKNOWN | 0 | — | — |
| ETHUSDT | 60 | by_direction | CALL | 7485 | 50.02 % | -0.0991 |
| ETHUSDT | 60 | by_direction | PUT | 5602 | 49.53 % | -0.1077 |
| ETHUSDT | 60 | by_clock_phase | M15 | 740 | 46.20 % | -0.1676 |
| ETHUSDT | 60 | by_clock_phase | M5 | 1904 | 48.02 % | -0.1349 |
| ETHUSDT | 60 | by_clock_phase | OTHER | 10443 | 50.39 % | -0.0923 |
| ETHUSDT | 60 | by_regime | LOW | 2967 | 50.10 % | -0.0967 |
| ETHUSDT | 60 | by_regime | NORMAL | 7714 | 49.77 % | -0.1037 |
| ETHUSDT | 60 | by_regime | HIGH | 1748 | 49.74 % | -0.1045 |
| ETHUSDT | 60 | by_regime | EXTREME | 658 | 49.16 % | -0.1149 |
| ETHUSDT | 60 | by_regime | UNKNOWN | 0 | — | — |
| ETHUSDT | 300 | by_direction | CALL | 4698 | 52.55 % | -0.0540 |
| ETHUSDT | 300 | by_direction | PUT | 3617 | 52.56 % | -0.0538 |
| ETHUSDT | 300 | by_clock_phase | M15 | 430 | 52.33 % | -0.0581 |
| ETHUSDT | 300 | by_clock_phase | M5 | 1218 | 52.35 % | -0.0576 |
| ETHUSDT | 300 | by_clock_phase | OTHER | 6667 | 52.61 % | -0.0530 |
| ETHUSDT | 300 | by_regime | LOW | 1954 | 52.77 % | -0.0499 |
| ETHUSDT | 300 | by_regime | NORMAL | 4904 | 52.06 % | -0.0628 |
| ETHUSDT | 300 | by_regime | HIGH | 1080 | 53.38 % | -0.0391 |
| ETHUSDT | 300 | by_regime | EXTREME | 377 | 55.44 % | -0.0021 |
| ETHUSDT | 300 | by_regime | UNKNOWN | 0 | — | — |
| ETHUSDT | 900 | by_direction | CALL | 3730 | 53.78 % | -0.0319 |
| ETHUSDT | 900 | by_direction | PUT | 2943 | 53.72 % | -0.0330 |
| ETHUSDT | 900 | by_clock_phase | M15 | 318 | 59.43 % | 0.0698 |
| ETHUSDT | 900 | by_clock_phase | M5 | 990 | 52.02 % | -0.0636 |
| ETHUSDT | 900 | by_clock_phase | OTHER | 5365 | 53.74 % | -0.0327 |
| ETHUSDT | 900 | by_regime | LOW | 1658 | 53.89 % | -0.0299 |
| ETHUSDT | 900 | by_regime | NORMAL | 3930 | 53.48 % | -0.0374 |
| ETHUSDT | 900 | by_regime | HIGH | 815 | 53.99 % | -0.0282 |
| ETHUSDT | 900 | by_regime | EXTREME | 270 | 56.30 % | 0.0133 |
| ETHUSDT | 900 | by_regime | UNKNOWN | 0 | — | — |

## Sensibilidad a la latencia y a la referencia (SR-01, VALIDATION, EV con pago 0,80)

| Activo | h | lat 0 s | lat 1 s | lat 2 s | lat 5 s | VWAP 5 s |
|---|---|---|---|---|---|---|
| BTCUSDT | 60 | -0.0947 | -0.0888 | -0.0870 | -0.0896 | -0.0857 |
| BTCUSDT | 300 | -0.0627 | -0.0650 | -0.0635 | -0.0619 | -0.0613 |
| BTCUSDT | 900 | -0.0619 | -0.0624 | -0.0593 | -0.0523 | -0.0595 |
| ETHUSDT | 60 | -0.1009 | -0.1028 | -0.1040 | -0.0955 | -0.0920 |
| ETHUSDT | 300 | -0.0616 | -0.0539 | -0.0625 | -0.0616 | -0.0591 |
| ETHUSDT | 900 | -0.0303 | -0.0324 | -0.0362 | -0.0344 | -0.0340 |

## Restricciones

- Precios de referencia de Binance spot (último negociado); no son precios ejecutables ni liquidaciones de Quotex ni de ninguna plataforma.
- Pagos netos: escenarios matemáticos, no condiciones verificadas de ninguna plataforma.
- Semana sandbox 2024-01-01..07 excluida; holdout 2026 y prueba prospectiva no accedidos.

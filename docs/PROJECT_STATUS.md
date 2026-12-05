# Estado del proyecto

**Última actualización:** 2026-12-05

## Fases
| Fase | Estado |
|---|---|
| 0 — Auditoría y viabilidad | ✅ Completada con bloqueos documentados (`FASE_0_VIABILIDAD.md`) |
| 1 — Núcleo de datos | 🟡 Núcleo implementado y probado; falta ingesta del periodo de desarrollo y fuente Forex |
| 2 — Biblioteca y laboratorio | ⏳ 15 hipótesis en PROPUESTA; sin definiciones matemáticas |
| 3–7 | ⏳ No iniciadas |

## Entorno detectado
Contenedor Linux en la nube (Ubuntu 24.04.5, kernel 6.18, x86_64, 4 CPU, 15 GiB RAM). Python 3.11/3.12/3.13 disponibles; se usa 3.12 vía uv 0.11. git 2.43. **No es Windows 11** (DEC-001). Repositorio git local **sin remoto**.

## Hecho en esta sesión
- Investigación de viabilidad con fuentes primarias (CNMV, ASIC, ESMA, Binance, CMF).
- Paquete `oracle` (config, esquemas, calidad, RAW, datasets, holdout, etiquetas, EV, hipótesis, importador, CLI).
- Datos reales (enero de 2024): 7 días de klines de 1 minuto de BTCUSDT y ETHUSDT y 1 día de aggTrades de BTCUSDT (1.735.137 operaciones), todos verificados por SHA-256.
- EXP-0001: discrepancia entre etiquetas con velas y exactas (2,78 % a 60 s).
- Defecto DEF-001 detectado con datos reales y corregido (detector de saltos en ticks).
- 93 pruebas sin red + 1 con red en verde; ruff y mypy estricto sin errores.

## Defectos
| Id | Estado | Descripción |
|---|---|---|
| DEF-001 | Cerrado | `abnormal_jumps` marcaba el 15 % de las operaciones (MAD = 0 con retornos de tick nulos). Sustituido por `outlier_prints` (DEC-012). Afectaba solo al informe de calidad del dataset `real_trades.BTCUSDT.a3c8b28bad6f70d9`, reevaluado por anexión. No invalida ningún otro resultado. |

## Bloqueos
1. **OTC/Quotex:** sin vía legítima de datos contractuales (DEC-010).
2. **Forex:** sin fuente bid/ask verificada.
3. **Persistencia:** el contenedor es efímero y el repositorio no tiene remoto.

## Próximas tareas (por valor)
1. Publicar el repositorio en un remoto (requiere decisión del usuario).
2. Ingerir el periodo de desarrollo cripto (2022–2025, aggTrades + klines 1m, BTCUSDT y ETHUSDT) con informes de calidad.
3. Decidir la referencia de precio robusta del contrato REAL (DEC-007), con un experimento metodológico análogo a EXP-0001.
4. Evaluar términos y formato de Dukascopy, TrueFX y HistData para Forex.
5. Fase 2: definiciones matemáticas parametrizadas de H-001…H-014 y registro antes de evaluar datos.

# Estado del proyecto

**Versión:** 1.6 · **Última actualización:** 2026-12-06 (Misión 006: descubrimiento de futuros sin estrategia confirmada; la mejor candidata H-023 es NO CONFIRMADA en el holdout 2026; panel móvil publicado; sigue **NOT READY**, dinero real bloqueado) · v1.0 en `docs/history/v1.0/PROJECT_STATUS.md`.

## Fases
| Fase | Estado |
|---|---|
| 0 — Viabilidad | ✅ Completada; informe corregido a v1.1 |
| 1 — Núcleo de datos | 🟢 Velas spot de 1 s de BTCUSDT y ETHUSDT 2022-01-01 … 2025-02-18 ingeridas (38 meses por activo, SHA-256). Falta una fuente Forex; después de 2025-02-18 hay que reconstruir desde aggTrades |
| 2 — Biblioteca y laboratorio | 🟡 Especificación en curso: módulo `features/` con pruebas de no anticipación (132 pruebas en verde) y borrador `knowledge/hypotheses/drafts/SPEC_DRAFT_v0.md` (no registrado). Evaluación con datos: no autorizada |
| SR-01 (Mission 001) | 🔴 **Estrategia RECHAZADA** con la regla prerregistrada (EXP-0004): REFUTED en 6/6 celdas con pago 0,80. Hay reversión real pero pequeña (acierto de 51,2–54,6 % a 300/900 s según periodo), muy por debajo del 55,6 % de equilibrio. El motor, las pruebas y el prerregistro quedan como infraestructura reutilizable |
| Programa de descubrimiento (EXP-0005 → 0007) | 🟢 **3 estrategias con ventaja CONFIRMADA** en datos históricos independientes (2025-02-19 … 2025-12-31), con reglas prerregistradas: C13 (reversión horaria ETH, 15 min, 62,7 %), C20 (LightGBM BTC, 15 min, 60,9 %), C25 (reversión de 5 min con meta-modelo ETH, 15 min, 57,8 %). Referencia Binance spot; pendiente la prueba prospectiva y verificar el pago y la liquidación de la plataforma. `docs/strategies/ORACLE-CONFIRMED-2025.md` |
| Futuros USDⓈ-M (EXP-0008) | 🔴 **Sin estrategia rentable**. Las señales binarias confirmadas no cubren los costes de un futuro (0,6–6 pb brutos frente a 7–11 pb de coste) y las familias de tendencia, ruptura y reversión son negativas en el walk-forward. `docs/research/EXP-0008_FUTURES.md` |
| Misión 009 — ingeniería inversa (binarias, ETH TREND, forense) | 🟡 C13/C25/C20 en **prospectiva** (libro con cadena de hashes, panel M009). ETH TREND reproducido: **PROMETEDORA_NO_CONFIRMADA** (dentro de muestra). Motor forense v1 (`docs/research/M009_REPORT.md`) |
| Misión 008 — carry cubierto spot–perpetuo (H-020) | 🔴 **Sin ventaja demostrada (C)**. DEV: solo la cobertura pasiva pasa Holm (+0,81 pb/día). Confirmación única en 20 activos nuevos: −0,065 pb/día, p 0,768 → **NO CONFIRMADA**. Observación prospectiva simulada; panel M008 (`docs/research/M008_REPORT.md`) |
| Misión 007 — multiactivo (30 perpetuos, 14 familias) | 🔴 **Sin ventaja demostrada (C)**. DEV: XS_PREMIUM → falla en selección. Ronda 2: mejor candidata XS_CARRY → confirmación única **NO CONFIRMADA** (+3,45 pb/día, p 0,16). En observación prospectiva simulada. Capital, si se validara: ≈ 281 USDT mínimo y ≈ 500 recomendado. `docs/research/M007_REPORT.md` |
| Misión 006 — futuros propios (EXP-0009 → 0013) | 🔴 **Sin estrategia confirmada**. 14 familias y LightGBM. Cribado DEV: 4 pasan; selección 2024-2025: ninguna. Mejor candidata H-023 ETHUSDT congelada (`3dc326b`) → holdout 2026 **NO CONFIRMADA** (−42,8 pb, p = 0,77). Con 50 USDT no es operable (≈ 200 USDT necesarios). Observación prospectiva EXP-0013 hasta 2027-12-08. Panel móvil: https://claude.ai/artifact/2HGvoMi6VqqHtGu8XNndVq. `docs/research/M006_REPORT.md` |
| Motor de ejecución (`oracle-live`) | 🟢 Construido y probado: conector oficial, WebSocket con reconexión y respaldo REST, filtros, órdenes idempotentes, stops algorítmicos, conciliación, interruptores, panel y autoprueba. ⚠️ Ejecución en Demo Trading pendiente del usuario (451 desde el entorno de desarrollo) |
| **Decisión de lanzamiento** | ⛔ **NOT READY** (`docs/LAUNCH_DECISION.md`): no depositar ni operar con dinero real; `live` bloqueado por código |
| 3–7 | 🟡 Modelos en marcha (laboratorio `src/oracle/lab`); validación prospectiva programada; dinero real NO autorizado |

## Mission 001 — ORACLE-SR-01 (2026-12-05)
| Elemento | Estado | Evidencia |
|---|---|---|
| Diseño de la estrategia | ✅ Hecho | `docs/strategies/ORACLE-SR-01.md`, `config/strategies/oracle_sr01.yaml` v1.0.0 |
| Implementación | ✅ Hecho | `src/oracle/strategies/`, `src/oracle/simulation/`, `src/oracle/features/regime.py` |
| Pruebas automáticas | ✅ 179 pasan; ruff y mypy strict sin incidencias | `tests/test_oracle_sr01.py`, `tests/test_exp_0004_pipeline.py`, `tests/test_sr01_audit_regressions.py` |
| Auditoría adversarial previa | ✅ Sin errores críticos; 7 hallazgos corregidos | `docs/strategies/ORACLE-SR-01_AUDIT.md` |
| Prerregistro | ✅ Publicado antes de ejecutar (GitHub 22:10:41Z, `31db72d`) | `docs/PREREGISTRATION_ORACLE_SR01.md`, `docs/PUBLICATION.md` |
| Prueba histórica | ✅ Ejecutada: **REFUTED 6/6**; H-016 RECHAZADA | `experiments/results/EXP-0004.json`, `docs/strategies/ORACLE-SR-01_RESULTS.md` |
| Prueba prospectiva | ⏳ No ejecutada; empieza el 2026-12-06 con puntos de control 2027-03-06 y 2027-06-06 | `docs/strategies/ORACLE-SR-01_VALIDATION.md` §6 |
| Aprendizaje automático | 📝 Solo diseño | `docs/strategies/EXP-0005_ML_DESIGN.md` |

## Matriz de la auditoría

| # | Problema | Resultado | Evidencia | Estado |
|---|---|---|---|---|
| 1 | ¿Cuándo se registró el holdout? | `settings.yaml` escrito a las 13:06:58 UTC, antes de cualquier descarga; primer commit a las 13:27:45 | AUD-0001, registro de sesión | ✅ Verificado (solo localmente) |
| 2 | ¿Accedió algún proceso a datos del holdout? | 0 de 31 llamadas de red con fechas ≥ 2026; RAW y datasets sin filas de 2026; 0 accesos registrados | `AUD-0001_session_network_access.json` | ✅ Sin accesos |
| 3 | Holdout presentado como prueba final | Reetiquetado como HISTORICAL_BLIND_HOLDOUT (mismas fechas); nueva PROSPECTIVE_TEST desde 2026-12-06 y EXCLUSION 1–6 dic | DEC-014, `config/settings.yaml` | ✅ Corregido |
| 4 | DEF-002: la ingesta podía leer el holdout y mostrar precios en el informe de calidad | Guarda en la ingesta, autorización nominal, informes sellados | DEC-015, pruebas | ✅ Corregido (crítico, latente) |
| 5 | DEF-003/004/005: autorización genérica, sin ventana prospectiva, sandbox reutilizable | Ventanas múltiples con propósito y numeración de accesos | `storage/holdout.py` v2, pruebas | ✅ Corregido |
| 6 | Preregistro sin anclaje externo | **Publicado en GitHub** (hora del servidor 2026-12-05T19:21:52Z; hashes verificados). Etiquetas no publicadas (403 del proxy) | `docs/PUBLICATION.md`, DEC-025 | ✅ Anclado (⚠️ etiquetas y protección de rama pendientes del titular) |
| 7 | Conocimiento previo del investigador (ene–jun 2026) | No evitable; informe separado por tramos | AUD-0001 §5 | ⚠️ Mitigado |
| 8 | EXP-0001: interpretación de la discrepancia | Representación = 0 %; la causa es la latencia (4,1 %) y la regla (1,4 %); la v1 subestimaba la magnitud semanal | EXP-0001-v2 | ✅ Corregido (C2, DEC-024) |
| 9 | ¿Discrepancia = sesgo de acierto? | No para estrategias no informativas (≤ 0,6 pp; cota cumplida); riesgo de amplificación con señales informativas | EXP-0001-v2 | ✅ Cuantificado |
| 10 | Sensibilidad a referencias de precio | 1,6–9,6 % de resultados distintos a 60 s; 0,4–2,1 % a 900 s | EXP-0001-v2 | ✅ Cuantificado → puerta DEC-024 |
| 11 | Latencia no medida | 1 s cambia el 4,1 % de los resultados a 60 s | EXP-0001-v2 | ⚠️ **Abierto** (medir antes de la Fase 6; barrido obligatorio) |
| 12 | "10.080 velas" | 10.080 **por activo** (BTC y ETH): 20.160 en total | AUD-0003 | ✅ Aclarado |
| 13 | Integridad de las series | 14/14 completas, sin duplicados ni huecos; hashes y re-derivación correctos; 249/249 sumas re-verificadas hoy; velas = operaciones | AUD-0003 | ✅ Verificado |
| 14 | Filtro de atípicos (267.927 → 47) | Detecta errores ≥ 10 pb sin falsos positivos inyectados, pero marca barridos reales cortos (40× en el desplome); la caracterización de la v1 era incorrecta | AUD-0004 | ✅ Corregido (DEC-022: nunca excluye datos) |
| 15 | Datos desordenados o duplicados | `time_sorted` y `unique_key` FAIL → no se registran | AUD-0004, pruebas | ✅ Verificado |
| 16 | bookTicker no cronológico en origen | 180.806 retrocesos; orden único confirmado por `update_id` | DEC-020 | ✅ Tratado |
| 17 | Clave de `real_quotes` rechazaba actualizaciones legítimas | Esquema 1.1.0 con `seq` | DEC-019 | ✅ Corregido |
| 18 | Paquete subido (perpetuos) | 15m y funding idénticos a Binance; 1h idéntica a Binance | AUD-0006, AUD-0006b | ✅ Verificado |
| 19 | Binance 1h ≠ suma de 15m (4 horas) | Inconsistencia del proveedor | AUD-0006b, DEC-023 | ⚠️ Abierto (arbitrar con aggTrades; impacto bajo) |
| 20 | Versión de la licencia de Binance | "Last Updated 2026-08-26", SHA-256 `99c4921d…`, obtenida dos veces idéntica; commit no fijado | DEC-016 | ✅ / ⚠️ commit pendiente |
| 21 | Usos no autorizados | LIVE_EXECUTION, SIGNAL/COMMERCIAL/MODEL_DISTRIBUTION y PAPER_TRADING bloqueados por código | `licensing.py`, pruebas | ✅ Aplicado |
| 22 | Quotex: 403 presentado como imposibilidad | Se distinguen tres ausencias; OTC sigue bloqueado | FASE_0 v1.1 §A.5 | ✅ Corregido |
| 23 | Regulatorio Chile | CMF: páginas leídas sin mención; buscador no consultado; conclusiones jurídicas no establecibles | FASE_0 v1.1 §A.2–A.3 | ⚠️ Pendiente para el usuario |
| 24 | Potencia (3.800 / 10.500) | Exacto 3.883 / 10.593; DEFF 3,8–11 con solapamiento; segmentación 90 pruebas → 10.436 por segmento | EXP-0002 | ✅ Corregido (C4) |
| 25 | Datos de desarrollo de alta frecuencia | Solo la semana sandbox (no utilizable para hipótesis); 2022–2025 solo en 15m de perpetuo | AUD-0003 | ⚠️ **Abierto: bloquea la evaluación de hipótesis** |
| 26 | Persistencia del trabajo | `origin` = github.com/jhohanMH/Binaria; `main` publicada y verificada | DEC-025 | ✅ Resuelto (datos locales no versionados: siguen solo en el contenedor) |

**Defectos críticos sin resolver en el código:** ninguno.
**Riesgos abiertos que bloquean la evaluación con datos:** #11, #25 y, para la credibilidad del preregistro, #6/#26.

## Condiciones para la Fase 2

**Autorizado ahora** (no toca conjuntos de prueba ni datos de evaluación):
- Biblioteca de conocimiento: fichas por fuente.
- Definiciones matemáticas parametrizadas de H-001…H-014.
- Módulo `features/` con pruebas de no anticipación sobre datos sintéticos.
- Script de ingesta de velas de 1 s y medición de latencia.

**No autorizado todavía:**
- **Registrar** hipótesis (congelar especificaciones): esperar a anclar el preregistro externamente (#6/#26) y a disponer de los datos de desarrollo (#25), para que el registro incluya un tamaño muestral factible.
- **Evaluar** hipótesis con datos, sea cual sea el periodo.
- Cualquier acceso al holdout o a la prueba prospectiva.
- Cualquier trabajo OTC.

**Para autorizar la evaluación:**
1. Periodo de desarrollo de alta frecuencia ingerido y auditado (mismos controles que AUD-0003).
2. Puerta DEC-024 implementada en la librería de validación.
3. Preregistro anclado fuera del contenedor.

## Actualización tras la publicación (2026-12-05, 19:2x–20:xx UTC)
- **Repositorio:** https://github.com/jhohanMH/Binaria, rama `main`. Anclaje con hora del servidor de GitHub: 2026-12-05T19:21:52Z (`docs/PUBLICATION.md`).
- **Prueba prospectiva:** inicio confirmado `2026-12-06T00:00:00Z` (DEC-026).
- **Experimentos (prerregistros publicados antes de ejecutar):**
  - EXP-0003 → velas de 1 s **no adoptadas** con el criterio prerregistrado;
  - EXP-0003b (post hoc) → equivalencia exacta con referencias estrictas (propuesta DEC-027).
- **Ingesta 2022–2025:** viable con condiciones; no ejecutada (`docs/DEV_DATA_PLAN.md`).
- **Defectos:** DEF-010 (marca de saltos en velas de 1 s) corregido.

## Próxima tarea de mayor valor (actualizada)
1. **Decidir DEC-027** (contrato estricto) y publicarlo antes de cualquier evaluación.
2. Implementar la ingesta mensual (un dataset por mes) e ingerir velas de 1 s del 2022-01-01 al 2025-02-18, con auditoría AUD-0003.
3. Completar la Fase 2: módulos de régimen y volumen relativo, y valores de parámetros por razonamiento previo. Después, registrar las hipótesis.

## Próxima tarea de mayor valor (versión anterior, conservada)
**Validar y adoptar las velas spot de 1 s de Binance como base de etiquetas para 2022–2025.** Existen mensuales desde 2017-08 para BTCUSDT y ETHUSDT. El trabajo consiste en:
1. Experimento metodológico en el sandbox: comprobar que la apertura y el cierre de las velas de 1 s reproducen exactamente las referencias "primera ≥ t" y "última ≤ t" de aggTrades en segundos enteros, como ya ocurre con las de 1 min (EXP-0001-v2).
2. Si se confirma, ingerir 2022–2025 con auditoría de integridad. Es mucho más ligero que aggTrades (~15× menos filas).

Esto desbloquea el riesgo #25. Las referencias con ventana (mediana, VWAP) seguirán requiriendo aggTrades en muestras.

## Registro de defectos
| Id | Estado | Descripción |
|---|---|---|
| DEF-001 | Cerrado (v1.0); caracterización corregida en DEC-022 | Detector de saltos inadecuado para ticks |
| DEF-002 | Cerrado | Ingesta sin guarda del holdout |
| DEF-003 | Cerrado | Autorización genérica de acceso al holdout |
| DEF-004 | Cerrado | Sin protección para datos futuros |
| DEF-005 | Cerrado | Semana examinada reutilizable para hipótesis |
| DEF-006 | Cerrado (documental) | Atribución errónea en EXP-0001 |
| DEF-007 | Cerrado (documental) | Caracterización errónea de las marcas de atípicos |
| DEF-008 | Cerrado | Clave de `real_quotes` |
| DEF-009 | Cerrado | Tamaño muestral aproximado sin DEFF |
| DEF-010 | Cerrado | Marca de saltos degenerada en velas de 1 s (DEC-028) |
| DEF-011 | Cerrado (documental) | Diseño de EXP-0003: el inicio de la vela como instante de observación no es conservador para FIRST (veredicto de EXP-0003 mantenido) |

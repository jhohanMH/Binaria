# AUD-0001 — Auditoría del conjunto de prueba reservado

**Fecha:** 2026-12-05 · **Auditor:** ORACLE (revisión adversarial del propio trabajo)
**Objeto:** ventana REAL `[2026-01-01T00:00Z, 2026-12-01T00:00Z)` definida en la versión 1.0.

## 1. ¿Cuándo se registró?

| Evidencia | Instante (UTC) | Fuerza probatoria |
|---|---|---|
| Escritura de `config/settings.yaml` con el bloque `holdout` (registro de la sesión de Claude Code) | 2026-12-05 13:06:58 | Media: el registro de sesión está en el contenedor; no está anclado externamente |
| Primer commit que lo contiene (`d63d0c3`) | 2026-12-05 13:27:45 | Baja-media: repositorio local, sin remoto; las fechas de commit pueden falsificarse |
| Anclaje externo (remoto git, sello de tiempo) | — | **No existe** |

## 2. ¿Se definió antes de consultar sus observaciones?
Sí. Antes de las 13:06:58 solo hubo: sondeos de disponibilidad de servidores (sin contenido de mercado guardado ni mostrado), un archivo `.CHECKSUM` de 2024-01-02, el listado de nombres de archivo de BTCUSDT 1m de 2017–2018 y la lista de carpetas de nivel superior de Binance Vision. Ningún dato de 2026.

## 3. ¿Accedió algún proceso a sus datos?
Inventario reproducible: `audits/scripts/session_access_audit.py` → `audits/evidence/AUD-0001_session_network_access.json`.

- 31 llamadas a herramientas con acceso a red (curl, descargas desde Python, búsquedas web, lecturas web delegadas).
- **0** llamadas con fechas ≥ 2026-01-01 en URLs o rangos de descarga. Fechas presentes: 2024-01-01, 2024-01-02 y 2024-01-07.
- Capa RAW: todos los archivos son de 2022–2025.
- Datasets normalizados: ninguno con filas ≥ 2026-01-01.
- `logs/holdout_access.jsonl`: inexistente hasta esta auditoría (0 accesos autorizados).
- Observación menor: a las 13:01:10 un sondeo de disponibilidad a la API pública de Bitstamp devolvió el ticker actual (2026-12-05); la respuesta se descartó (`-o /dev/null`) sin mostrarse. Es posterior a la ventana y no la afecta.

## 4. Defectos encontrados en la protección de la versión 1.0
| Id | Defecto | Gravedad | Corrección |
|---|---|---|---|
| DEF-002 | La ingesta no comprobaba el holdout: descargar días de 2026 habría guardado los datos y **mostrado ejemplos de filas** (precios) en el informe de calidad. | Crítica (latente: no llegó a ocurrir) | `HoldoutPolicy.check_range` en la ingesta; autorización explícita por ventana; informes sellados sin ejemplos (DEC-015) |
| DEF-003 | `allow` desbloqueaba el holdout con un motivo, sin nombrar la ventana ni numerar los accesos. | Media | Autorización nominal por ventana y numeración de accesos; desde el segundo, `NO_LONGER_BLIND` |
| DEF-004 | Ventanas solo cerradas: no había forma de proteger datos futuros (prueba prospectiva). | Media | Ventanas múltiples con tipo; `PROSPECTIVE_TEST` abierta |
| DEF-005 | La semana 2024-01-01..07, ya examinada en EXP-0001, seguía disponible para evaluar hipótesis. | Media | `METHODOLOGY_SANDBOX_2024W01`, vinculante para el propósito `research` |

## 5. Limitación que no puede corregirse: conocimiento previo del investigador
El modelo que ejecuta ORACLE tiene conocimiento de entrenamiento hasta aproximadamente **junio de 2026**. Puede, por tanto, conocer de forma general el comportamiento del mercado de cripto en el primer semestre de 2026 (tendencias, niveles, episodios destacados), aunque no las series minuto a minuto. El usuario también puede tenerlo. El holdout es **ciego respecto de los datos consultados por ORACLE**, pero no puede considerarse ciego respecto del conocimiento general del investigador para enero–junio de 2026. El tramo julio–noviembre de 2026 es más limpio en este aspecto. Sin cambiar la ventana, se recomienda informar los resultados finales por separado para ambos tramos.

## 6. Dictamen
- La reserva se conserva con sus fechas originales como **`HISTORICAL_BLIND_HOLDOUT`**: histórica, preregistrada antes de consultar datos y sin accesos de ORACLE. **No es una prueba prospectiva.**
- El preregistro es verificable **solo localmente** (registro de sesión + git). Para reforzarlo: publicar el repositorio en un remoto o sellar en el tiempo el hash del commit `7695c80`.
- Nuevas ventanas (registradas a las 14:07:07 UTC del 2026-12-05): `EXCLUSION_2026_12_01_TO_06` (cuarentena), `PROSPECTIVE_TEST` desde 2026-12-06T00:00Z (abierta) y `METHODOLOGY_SANDBOX_2024W01`.
- Regla prospectiva: para cada hipótesis o modelo solo cuenta como prospectivo el tramo posterior a su propio registro o congelamiento.

# Registro de auditorías

| Id | Objeto | Estado | Informe / evidencia | Resultado principal |
|---|---|---|---|---|
| AUD-0001 | Conjunto de prueba reservado | Cerrada | `AUD-0001_holdout.md`, `evidence/AUD-0001_session_network_access.json` | 0 accesos a 2026; preregistro anterior a toda descarga (solo verificable localmente); defectos DEF-002…005 corregidos |
| AUD-0002 | Construcción de datasets de auditoría | Cerrada | `evidence/AUD-0002_datasets.json` | 15 datasets; reconstrucción determinista (mismos ids que la v1.0) |
| AUD-0003 | Integridad de datos | Cerrada | `evidence/AUD-0003_data_integrity.json` | 14/14 series completas y sin duplicados; 249/249 sumas de Binance re-verificadas; velas = operaciones (0 discrepancias) |
| AUD-0004 | Filtro de impresiones atípicas | Cerrada con hallazgo | `evidence/AUD-0004_outlier_filter.json` | Detecta errores ≥ 10 pb, pero marca barridos reales cortos; marcas 40× en el desplome; caracterización de la v1.0 incorrecta (DEC-022) |
| AUD-0005 | Licencias y fuentes | Cerrada | `config/licenses.yaml`, `docs/FASE_0_VIABILIDAD.md` §A–B | Versión y hash de los términos fijados; puerta de usos; OTC bloqueado con distinción de ausencias |
| AUD-0006 | Paquete subido por el usuario (perpetuos) | Cerrada con hallazgo | `evidence/AUD-0006_user_perp_bundle.json`, `evidence/AUD-0006b_hourly_diagnostic.json` (no prerregistrado) | 15m y funding idénticos a Binance; inconsistencia interna de Binance entre 1h y 15m en 4 horas |

Scripts en `scripts/`. Todos son de solo lectura sobre los datos, salvo las descargas a RAW.

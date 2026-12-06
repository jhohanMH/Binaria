# Publicación y anclaje externo

Registro de cada publicación del repositorio. El objetivo es disponer de un anclaje externo verificable, no afirmar una inmutabilidad absoluta: quien controle la cuenta podría reescribir la rama si no está protegida. Ver las recomendaciones al final.

## Publicación 1 — 2026-12-05

| Campo | Valor |
|---|---|
| Repositorio | https://github.com/jhohanMH/Binaria (público) |
| Remoto | `origin` = `https://github.com/jhohanMH/Binaria.git` |
| Estado previo del remoto | Vacío: sin referencias (`git ls-remote` sin salida; clon "empty repository") |
| Rama publicada | `main` (rama por defecto del repositorio) |
| Método | `git push -u origin main`, sin force push; historial local intacto (sin reinicializar ni reescribir) |
| Commit publicado (HEAD) | `cd17d78f575727f0344d081521da35d882f5cc9a` |
| Hora registrada por GitHub (servidor) | **2026-12-05T19:21:52Z** (`/repos/jhohanMH/Binaria/activity`: `branch_creation refs/heads/main`, before `0000…`, after `cd17d78…`; `pushed_at` del repositorio idéntico) |

### Commits anclados (verificados en el servidor con la API de GitHub: mismo hash de commit y mismo árbol)

| Commit | Árbol | Significado |
|---|---|---|
| `d63d0c3d4206eed272ee63385919815c8053a847` | `9901b87b…` | Registro original del holdout [2026-01-01, 2026-12-01) |
| `7695c80bb1ad08b1bed1a613618ddbc5e413a5f0` | `e15b8e47…` | **Prerregistro** de EXP-0001-v2, EXP-0002 y AUD-0003/0004/0006; ventanas protegidas v2 |
| `6205ca388e944270c7a4e12a2d62093ed1300921` | `ed23659c…` | **Estado de auditoría v1.1** |
| `cd17d78f575727f0344d081521da35d882f5cc9a` | `bc47d237…` | Aviso de datos y licencias (previo a la publicación pública) |

Verificación: `git ls-remote origin` → `refs/heads/main = cd17d78…` = `git rev-parse main` local. `config/settings.yaml` publicado: blob `6236bb30…`, idéntico al local.

### Etiquetas anotadas (creadas en local; NO publicadas)

| Etiqueta | Objeto de etiqueta | Commit |
|---|---|---|
| `prereg/EXP-0001-v2` | `b2e28ab05ce41989664b2248b73b7a4d5a275aa3` | `7695c80…` |
| `audit/v1.1` | `e3c5d589138a674f6b0954c345400f16c82f9d89` | `6205ca3…` |
| `prereg/holdout-original` | `8b26935928ef258a2125ea78cceff010f6951db0` | `d63d0c3…` |

`git push origin refs/tags/...` fue rechazado con **HTTP 403 por el proxy de salida de la sesión**, en los 4 intentos. La rama sí se aceptó. Según la política del entorno, un 403 del proxy no se reintenta ni se rodea: las etiquetas **no** se crearon por otras vías (API de GitHub o ramas que las imiten). El anclaje de los commits no depende de las etiquetas: los hashes ya están en el servidor con hora registrada por GitHub. Para publicar las etiquetas desde un equipo con acceso:

```bash
git fetch origin && git tag -a prereg/EXP-0001-v2 7695c80bb1ad08b1bed1a613618ddbc5e413a5f0 -m "Prerregistro de EXP-0001-v2 (ver docs/PUBLICATION.md)"
git tag -a audit/v1.1 6205ca388e944270c7a4e12a2d62093ed1300921 -m "Estado de auditoría v1.1"
git tag -a prereg/holdout-original d63d0c3d4206eed272ee63385919815c8053a847 -m "Registro original del holdout"
git push origin prereg/EXP-0001-v2 audit/v1.1 prereg/holdout-original
```

(Los objetos de etiqueta creados en otro equipo tendrán otro hash; los commits a los que apuntan son los mismos.)

### Archivos excluidos de la publicación (auditados antes de publicar)
- Nunca versionados en ningún commit del historial: `data/` (RAW de Binance, Parquet, paquete subido por el usuario, copia de los términos), `logs/`, `.venv/` y cachés. No hay ningún `.parquet`, `.duckdb`, `.zip`, `.csv`, `.env`, `.key` ni `.pem`.
- Búsqueda de secretos en todo el historial (`git log --all -p`): 0 tokens de GitHub, AWS, OpenAI o Anthropic, Slack o Google; 0 claves privadas, JWT, asignaciones de secretos, URL con credenciales o IP privadas. Las únicas "direcciones de correo" son falsos positivos (`@pytest`). Autoría de los commits: `Claude <noreply@anthropic.com>`.
- Los resultados publicados (`experiments/results/`, `audits/evidence/`) son estadísticos agregados, sin series de precios. Se publican con atribución a Binance Vision y bajo CC BY-NC-SA 4.0 (`DATA_NOTICE.md`), conforme a los Vision Dataset Terms §4.5.
- Los datos locales necesarios para la investigación se conservan en el contenedor (no se eliminó nada).

### Prueba prospectiva
- Inicio definido: `2026-12-06T00:00:00Z` (registrado el 2026-12-05T14:07:07Z; publicado en `cd17d78`).
- Publicación externa verificable: 2026-12-05T19:21:52Z, anterior al inicio. La primera medianoche UTC posterior a la publicación es **2026-12-06T00:00:00Z**: **la fecha se mantiene**.
- Ninguna observación anterior al inicio pertenece al conjunto prospectivo: [2026-12-01, 2026-12-06) es la ventana de exclusión y [2026-01-01, 2026-12-01) el holdout histórico.

## Publicación 2 — 2026-12-05 (pushes incrementales, sin force push)

Cada push es fast-forward sobre el anterior. Horas tomadas del servidor (`gh api repos/jhohanMH/Binaria/activity`):

| Hora GitHub (UTC) | Antes → después | Contenido |
|---|---|---|
| 19:24:03 | `cd17d78` → `37bae7a` | Registro del anclaje externo (DEC-025), confirmación del inicio prospectivo (DEC-026) |
| 19:25:34 | `37bae7a` → `80d6acc` | **Prerregistro de EXP-0003**, publicado antes de ejecutarlo |
| 19:27:19 | `80d6acc` → `cdc6f7d` | Resultado de EXP-0003 (velas de 1 s NO adoptadas según el criterio prerregistrado) |
| 19:28:10 | `cdc6f7d` → `24c0c5e` | Prerregistro de EXP-0003b (no confirmatorio) |
| 19:28:37 | `24c0c5e` → `e09fe14` | Resultado de EXP-0003b y propuesta DEC-027 |
| 19:30:15 | `e09fe14` → `600e723` | DEF-010; determinación de la ingesta 2022–2025 |
| 19:33:20 | `600e723` → `edbb381` | Fase 2 (especificación de features) |
| 20:00:50 | `edbb381` → `dcd9799` | Ingesta mensual y constructor de insumos de EXP-0004 |

### Discrepancia entre el informe de publicación y la vista pública (resuelta)
- **Síntoma.** La API pública mostró `size: 0` y ninguna etiqueta poco después de la primera publicación, lo que sugería un repositorio vacío.
- **Comprobaciones:**
  - `git ls-remote origin` devuelve el mismo HEAD que el local;
  - la API (`/commits`, `/git/trees`) y la página HTML pública muestran los commits y `DATA_NOTICE.md`;
  - `size` pasó a 330 KB después.
- **Causa.** `size` es un valor que GitHub calcula de forma diferida. La ausencia de etiquetas se debe a que el proxy de la sesión rechazó su push (HTTP 403, ver arriba). Ningún commit faltaba.

## Publicación 3 — 2026-12-05: prerregistro de ORACLE-SR-01 (EXP-0004)

| Campo | Valor |
|---|---|
| Commit | `31db72d136e1a191339cb8198812b78da2a5674d` (árbol `274c1d102b6c92103c373c789d9844bd4b0b2a37`), hijo de `0116690` |
| Push (hora del servidor de GitHub) | **2026-12-05T22:10:41Z** (`/activity`: push `dcd9799` → `31db72d`) |
| Verificación | `git ls-remote origin` → `refs/heads/main = 31db72d…` = HEAD local. La API devuelve el mismo árbol. El blob de `docs/PREREGISTRATION_ORACLE_SR01.md` (`6768c79b…`) es idéntico al local |
| Contenido anclado | Prerregistro con huellas del código (combinada `a6e170fc…`, `src/oracle` `22d572a2…`), `uv.lock` (`88590fb2…`) e insumos (`20b31cdd…`); H-016 REGISTRADA (spec `484e9a9b…`, eventos 15 y 16 del registro, 22:10:30Z) |
| Prospectiva | Publicado antes de 2026-12-06T00:00:00Z: el inicio prospectivo **se mantiene** |

Ejecución posterior:
- H-016 pasa a EN_INVESTIGACION (evento 17) en el commit siguiente, que no cambia ningún archivo congelado.
- EXP-0004 se ejecuta sobre ese commit con el árbol limpio.

## Publicación 4 — 2026-12-05: ejecución y resultado de EXP-0004

| Hora GitHub (UTC) | Antes → después | Contenido |
|---|---|---|
| 22:11:12 | `31db72d` → `05941d1` | H-016 → EN_INVESTIGACION (evento 17); registro de la publicación 3. Sin cambios en archivos congelados |
| 22:20:17 | `05941d1` → `6d9ecd1` | Resultados de EXP-0004 (ejecutado de 22:11:25Z a 22:17:49Z sobre `05941d1`, árbol limpio); H-016 → RECHAZADA (evento 18); DEC-032 |

Verificación: `git ls-remote origin` → `refs/heads/main = 6d9ecd1…` = HEAD local. En HEAD, la huella combinada de los archivos congelados sigue siendo `a6e170fc…`, igual que en el prerregistro.

## Publicación 5 — 2026-12-06: programa de descubrimiento (EXP-0005 → EXP-0007)

| Hora GitHub (UTC) | Antes → después | Contenido |
|---|---|---|
| 01:16:51 | `e69b979` → `8d7a3fa` | Laboratorio, gobernanza y rejillas fijas, **antes** de explorar |
| 02:11:03 | `8d7a3fa` → `917cd3c` | EXP-0005 y **prerregistro de EXP-0006/0007** (27 candidatas, SHA-256 `5bb57415…`), antes del cribado |
| 03:09:36 | `917cd3c` → `c0741c0` | Resultado del cribado (5 avanzan), **antes** de descargar la reserva |
| 03:10:34 | `c0741c0` → `269bf56` | Script de confirmación, **antes** de descargar la reserva |
| 03:12:22 | `269bf56` → `e15d7f2` | Insumos de la reserva (primer acceso auditado 03:11Z) |
| ver `git log` | `e15d7f2` → siguiente | Resultados de EXP-0007 (3 CONFIRMADAS), diagnósticos, H-017 → PENDIENTE_VALIDACION_PROSPECTIVA |


## Publicación 6 — 2026-12-06: misión final de despliegue (EXP-0008, motor `oracle-live`, NOT READY)

| Hora GitHub (UTC) | Antes → después | Contenido |
|---|---|---|
| 05:01:58 | `1dd1592` → `2db5a27` | EXP-0008 (futuros), backtester de futuros, motor de ejecución `oracle-live` con pruebas, panel, autoprueba, manual, DEC-036/037 y decisión **NOT READY** |
| ver `git log` | `2db5a27` → siguiente | Reproducción de EXP-0008 sobre el commit limpio `2db5a27` (cifras idénticas) y registro de esta publicación |

Verificación: `git ls-remote origin` → `refs/heads/main = 2db5a27…` = HEAD local tras el primer envío. La hora es la del servidor de GitHub (API de actividad del repositorio).

## Publicación 7 — 2026-12-06: Misión 006 (EXP-0009 → EXP-0013)
- **Prerregistros publicados antes de ejecutar:**
  - EXP-0009: protocolo, con adendas §6-§8;
  - EXP-0012: congelamiento de la mejor candidata (`4a87e23`) y archivo congelado (`3dc326b`),
    publicados antes de abrir el holdout 2026.
- **Resultados publicados en cuanto se obtuvieron:**
  - EXP-0009, cribado;
  - EXP-0010, selección: ninguna pasa;
  - EXP-0012, holdout: NO CONFIRMADA (`0c94b33`);
  - diagnóstico, robustez y capital (`ed7d22d`);
  - panel móvil (`2c26b08`).
- **Observación prospectiva:** EXP-0013 prerregistrada con esta publicación.
- **Panel móvil:** artifact privado de claude.ai (https://claude.ai/artifact/2HGvoMi6VqqHtGu8XNndVq).
  Su fuente está en el repositorio.

## Recomendaciones al titular del repositorio
1. **Proteger `main`** (Settings → Rules → Rulesets, o Branch protection): bloquear force push, bloquear la eliminación de la rama y exigir pull request para los cambios. Hoy el repositorio no tiene reglas (`/rulesets` vacío).
2. Publicar las etiquetas desde su equipo (comandos arriba) y protegerlas contra borrado (ruleset de etiquetas `prereg/*`, `audit/*`).
3. Decidir una licencia para el código fuente (ahora sin licencia explícita).
4. Opcional: sellar en el tiempo los hashes de los commits con un servicio independiente (p. ej. OpenTimestamps).

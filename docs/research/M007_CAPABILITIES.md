# Misión 007 — Inventario de capacidades verificadas (2026-12-06)

Cada fila indica cómo se comprobó. «No disponible» significa que la herramienta no aparece en esta
sesión, no que no exista en el producto.

## Modelo y sesión

| Capacidad | Estado | Cómo se verificó |
|---|---|---|
| Modelo | `claude-opus-5-5` (configurado y servido en el último turno) | `get_session`: `configured_model`, `last_served_model` |
| Esfuerzo | `max` | `get_session`: `effort_level` y `flag_settings.effortLevel` |
| Ultracode / flujos dinámicos | Indicador `ultracode: true` en la sesión | `get_session`: `flag_settings`. No existe una herramienta «workflow»: la orquestación se hace con subagentes, la lista de tareas y el flujo reproducible de `docs/research/M007_WORKFLOW.md` |
| Razonamiento adaptativo | Activo (razonamiento extendido del modelo) | No hay un ajuste legible aparte del esfuerzo |
| Ventana de contexto | 1.000.000 tokens; compactación automática a ≈ 901.600 | `get_session`: `context_usage`, `autocompact_state` |
| Claude Code | 2.1.337 (contenedor en la nube) | `claude --version` |
| Límites de uso | Ventana de 5 h, estado «allowed» al empezar | `get_session`: `rate_limit_info` |
| Uso acumulado | Alto: el usuario ya alcanzó el límite dos veces | Por eso no hay más de 3 especialistas en paralelo |

## Agentes y orquestación
- **Subagentes:** herramienta `Agent` (general-purpose, Explore, Plan, web-fetch, fork), ejecutados
  en segundo plano con aviso al terminar.
- **Mensajería entre agentes:** `SendMessage` y `ListAgents` para continuar un agente.
- **Agent Teams:** no hay una herramienta de equipos en esta sesión.
- **Fable 5.2:** disponible como opción de modelo de subagente. **No se usa**: no hay evidencia de
  que mejore este trabajo, y el usuario prohibió gastos de consumo sin autorización.

## MCP y conectores

| Servidor | Uso en M007 |
|---|---|
| Binance MCP | Solo lectura de mercado (lista de abajo). Las herramientas de órdenes, apalancamiento, margen y transferencias existen en el servidor, pero **está prohibido usarlas** |
| claude-artifacts | Panel móvil: página, base de datos y lectura de conectores desde la página |
| claude-code-remote | Sesión, entorno, tareas programadas (no se crean sin pedirlo) |
| memory | Notas del usuario (vacías) |
| Claude Docs, Google Drive | Disponibles, no necesarios |

**Endpoints de Binance comprobados en esta sesión:**
- **Herramientas propias:**
  - velas, velas de prima, de precio de marca y de índice;
  - información del exchange y precio.
- **Vía `tool_execute`, todos de lectura:**
  - historial de funding e información de intervalos;
  - libro de órdenes, mejor precio, precio de marca;
  - operaciones recientes;
  - aggTrades (≤ 24 h) y operaciones antiguas (≤ 1 mes);
  - interés abierto actual y su historial (≤ 1 mes).
- **Consecuencia:** la API no da historia larga de OI ni del libro. La historia sale de Binance
  Vision, con licencia solo de investigación.

## Herramientas
- **Web:** `WebSearch` y el agente web-fetch.
- **Terminal y Python:** Bash; Python 3.12 con uv.
  - Instalado: numpy, polars, scipy, scikit-learn, LightGBM, hmmlearn, duckdb.
  - No instalado: xgboost, torch, statsmodels, pandas, pyarrow. Se pueden instalar desde PyPI si
    aportan valor; torch (CPU) es pesado y solo se instala si los modelos simples muestran valor
    fuera de muestra.
- **Node 22 y Chromium/Playwright:** pruebas del panel.
- **GitHub:** `git push` a `main` funciona; `gh` preconfigurado. Las etiquetas fueron rechazadas
  antes (403).
- **Skills disponibles:**
  - revisión: code-review, security-review, simplify;
  - investigación y visualización: deep-research, dataviz;
  - creación de skills: skill-creator;
  - comprobación de artifacts: artifact-emulator;
  - documentos: docx, pdf, xlsx, pptx;
  - configuración: claude-api, update-config.
- **Plugins:** se pueden buscar en el catálogo (`SearchPlugins`). No se instala ninguno sin
  necesidad.
- **Hooks:** se definen en `.claude/settings.json` del repositorio. Se aplican al iniciar sesiones
  nuevas en el repositorio.

## Entorno de ejecución
- **Máquina:** 4 CPU, 15 GB de RAM y ≈ 47 GB de disco libres.
- **Red:**
  - Binance Vision: accesible.
  - API de producción de Binance: responde 451 desde el contenedor (restricción geográfica, no se
    elude). Se usa el conector.
  - Testnet: accesible.
- **Uso adecuado:** Claude Code Cloud es un entorno de desarrollo, no un servidor de trading
  permanente (§11 del encargo).

# ORACLE — Binary Intelligence & Quantitative Research System

Infraestructura de investigación cuantitativa para determinar, con evidencia reproducible, si existe una ventaja estadística explotable en contratos binarios de 60/300/900 s **después** del pago efectivo. La hipótesis por defecto es que **no** existe.

> ⚠️ **Decisión de lanzamiento: NOT READY** (`docs/LAUNCH_DECISION.md`). Incluye un motor de ejecución para Binance USDⓈ-M (`oracle-live`), probado con un simulador y con la conectividad pública del testnet. **El modo con dinero real está bloqueado por código**: ninguna estrategia tiene una expectativa neta positiva demostrada. El dominio OTC (Quotex) está bloqueado: no existe una vía legítima verificada para obtener sus datos contractuales (ver `docs/FASE_0_VIABILIDAD.md`). Nada de este repositorio es asesoramiento financiero ni legal.

## Estado
Fase 0 completada y auditada (AUD-0001…0006) · núcleo de la Fase 1 corregido · Fase 2 autorizada solo para especificación.
**ORACLE-SR-01** (primera estrategia, prerregistrada): **rechazada** en EXP-0004. **Programa de descubrimiento** (EXP-0005 → EXP-0007): 3 estrategias con ventaja estadística **confirmada en datos históricos independientes** de 2025 (`docs/strategies/ORACLE-CONFIRMED-2025.md`). Pendiente: prueba prospectiva y verificación de pago y liquidación en la plataforma. **Futuros USDⓈ-M** (EXP-0008): esas señales no cubren los costes de un futuro, y las estrategias nativas de tendencia, ruptura y reversión no superan el walk-forward (`docs/research/EXP-0008_FUTURES.md`). **Misión 006** (EXP-0009 → 0013): estrategias propias de futuros con un protocolo de tres tramos prerregistrado. Ninguna superó la selección; la mejor candidata (H-023, tendencia eficiente en ETHUSDT) es **NO CONFIRMADA** en el holdout 2026 y queda en observación prospectiva (`docs/research/M006_REPORT.md`). Panel móvil (artifact privado): calcula la señal en el teléfono con el conector Binance del usuario, en solo lectura (`dashboard/m006/index.html`, `docs/M006_ANDROID_GUIDE.md`). **Misión 007** (multiactivo, 30 perpetuos, 14 familias, protocolo prerregistrado con confirmación única): **sin ventaja demostrada**. El carry de funding transversal queda en observación (`docs/research/M007_REPORT.md`). **Misión 008** (carry cubierto spot–perpetuo, prerregistrado): la cobertura pasiva pasó el desarrollo y **no se confirmó** en 20 activos nuevos (−0,065 pb/día, p 0,768). Queda en observación simulada; el panel móvil es `dashboard/m008/index.html` (`docs/research/M008_REPORT.md`, `docs/M008_ANDROID_GUIDE.md`). **Misión 009** (ingeniería inversa): C13/C25/C20 en prueba prospectiva con registro verificable y panel M009; ETH TREND reproducido de forma independiente: PROMETEDORA_NO_CONFIRMADA; motor forense v1 (`docs/research/M009_REPORT.md`, `docs/M009_ANDROID_GUIDE.md`). Sin dinero real. Ver `docs/PROJECT_STATUS.md` y `audits/README.md`.

## Salvaguardas activas
- **Ventanas protegidas** (`config/settings.yaml`): sandbox metodológico 2024-W01, holdout histórico ciego 2026-01-01→2026-12-01, exclusión 1–6 dic 2026 y prueba prospectiva desde 2026-12-06. La carga y la ingesta dentro de ellas exigen autorización nominal y quedan registradas en `logs/holdout_access.jsonl`.
- **Licencias** (`config/licenses.yaml`): se deniega por defecto. Binance Vision solo permite METHODOLOGY e HISTORICAL_RESEARCH.

## Requisitos
- Python 3.12 y [uv](https://docs.astral.sh/uv/) (Windows, macOS o Linux).

```bash
uv sync
```

## Uso

```bash
uv run oracle doctor
```

```bash
uv run oracle fetch-binance --symbol BTCUSDT --type klines --start 2024-01-01 --end 2024-01-07
```

```bash
uv run oracle fetch-binance --symbol BTCUSDT --type aggTrades --start 2024-01-02 --end 2024-01-02
```

```bash
uv run oracle datasets
```

```bash
uv run oracle label-summary --dataset <dataset_id> --horizon 60 --every 60
```

```bash
uv run oracle hypotheses list
```

```bash
uv run oracle sample-size --payout 0.80 --edge 0.02 --tests 100
```

Los datos descargados de Binance Public Data se rigen por sus términos (CC BY-NC-SA 4.0, uso no comercial; prohibido su uso en ejecución en vivo). No se versionan.

### Motor de ejecución (Binance USDⓈ-M, solo paper, testnet o Demo)

Manual completo: `docs/LIVE_DEPLOYMENT_GUIDE.md`. Estrategia: `docs/strategies/FUT-TSMOM-ETH-1H.md`. Las claves se leen solo de `ORACLE_BINANCE_API_KEY` y `ORACLE_BINANCE_API_SECRET`; nunca de archivos.

Conectividad pública y filtros del símbolo (sin claves):

```bash
uv run oracle-live check --venue live --symbol ETHUSDT
```

Ciclo completo contra el simulador local (sin red; el resultado es SIMULADO):

```bash
uv run oracle-live selftest --mode paper
```

Autoprueba real en Binance Demo Trading, con claves de Demo en variables de entorno:

```bash
uv run oracle-live selftest --mode demo
```

Ejecución continua en Demo:

```bash
uv run oracle-live run --mode demo
```

Panel local de solo lectura en http://127.0.0.1:8765:

```bash
uv run oracle-live dashboard --mode demo
```

`run --mode live` termina con «BLOQUEADO» mientras no exista un certificado de preparación.

## Pruebas

```bash
uv run pytest
```

```bash
uv run pytest -m network
```

```bash
uv run ruff check src tests experiments
```

```bash
uv run mypy
```

## Estructura

```text
config/        settings, markets, expirations, risk (validados al cargar)
src/oracle/    domain, config, schemas, quality, storage, ingestion, labels, decision, research, lab, futures, live, cli
tests/         pruebas automatizadas (fixtures sintéticos, nunca datos de mercado)
experiments/   scripts y resultados de experimentos registrados
knowledge/     hipótesis (registro de solo anexión) y bibliografía
docs/          carta, viabilidad, arquitectura, datos, metodología, validación, riesgo, decisiones, limitaciones, experimentos, estado
data/, logs/   locales, no versionados
```

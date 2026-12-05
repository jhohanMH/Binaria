# ORACLE — Binary Intelligence & Quantitative Research System

Infraestructura de investigación cuantitativa para determinar, con evidencia reproducible, si existe una ventaja estadística explotable en contratos binarios de 60/300/900 s **después** del pago efectivo. La hipótesis por defecto es que **no** existe.

> ⚠️ **Solo investigación.** No contiene ni habilita ejecución con dinero real. El dominio OTC (Quotex) está bloqueado: no existe una vía legítima verificada para obtener sus datos contractuales (ver `docs/FASE_0_VIABILIDAD.md`). Nada de este repositorio es asesoramiento financiero ni legal.

## Estado
Fase 0 completada · núcleo de la Fase 1 implementado. Ver `docs/PROJECT_STATUS.md`.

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
src/oracle/    domain, config, schemas, quality, storage, ingestion, labels, decision, research, cli
tests/         pruebas automatizadas (fixtures sintéticos, nunca datos de mercado)
experiments/   scripts y resultados de experimentos registrados
knowledge/     hipótesis (registro de solo anexión) y bibliografía
docs/          carta, viabilidad, arquitectura, datos, metodología, validación, riesgo, decisiones, limitaciones, experimentos, estado
data/, logs/   locales, no versionados
```

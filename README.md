# ORACLE — Binary Intelligence & Quantitative Research System

Infraestructura de investigación cuantitativa para determinar, con evidencia reproducible, si existe una ventaja estadística explotable en contratos binarios de 60/300/900 s **después** del pago efectivo. La hipótesis por defecto es que **no** existe.

> ⚠️ **Solo investigación.** No contiene ni habilita ejecución con dinero real. El dominio OTC (Quotex) está bloqueado: no existe una vía legítima verificada para obtener sus datos contractuales (ver `docs/FASE_0_VIABILIDAD.md`). Nada de este repositorio es asesoramiento financiero ni legal.

## Estado
Fase 0 completada y auditada (AUD-0001…0006) · núcleo de la Fase 1 corregido · Fase 2 autorizada solo para especificación.
**ORACLE-SR-01** (primera estrategia, prerregistrada): **rechazada** en EXP-0004. **Programa de descubrimiento** (EXP-0005 → EXP-0007): 3 estrategias con ventaja estadística **confirmada en datos históricos independientes** de 2025 (`docs/strategies/ORACLE-CONFIRMED-2025.md`). Pendiente: prueba prospectiva y verificación de pago y liquidación en la plataforma. Sin dinero real. Ver `docs/PROJECT_STATUS.md` y `audits/README.md`.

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

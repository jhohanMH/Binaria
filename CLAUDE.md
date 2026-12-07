# ORACLE — guía para Claude Code

Investigación cuantitativa reproducible sobre perpetuos USDⓈ-M de Binance. **Ningún dinero real**: el
modo `live` del motor está bloqueado por código y por el hook `.claude/hooks/guard.py`.

## Reglas que no se negocian
- **Conector Binance: solo lectura de mercado.** Nunca usar herramientas de órdenes, apalancamiento,
  margen, transferencias, retiros ni de cuenta.
- **Ventanas protegidas** (`config/settings.yaml`): solo se abren con un protocolo prerregistrado y
  publicado en GitHub ANTES de ejecutar, en modo `allow_only`, con motivo y auditoría.
  - El holdout 2026 de ETH y BTC ya está usado (DEC-041).
  - Ver `.claude/rules/governance.md`.
- **Prerregistro antes de evaluar:** universo, ventanas, familias, rejillas y criterios. Se registran
  todas las variantes y se corrige por multiplicidad (walk-forward por familia, Holm, PBO, DSR).
- **Registros inmutables:** RAW (`data/raw`), auditoría de accesos y registro de hipótesis no se
  editan a mano. Nunca se reescribe un resultado publicado.
- **Datos de Binance Vision:** solo investigación. Una estrategia que vaya a operarse se re-deriva
  con la API oficial (DEC-039).
- **Git:** commits con atribución, sin force-push y sin subir datos brutos ni credenciales.

## Dónde está cada cosa
- Motor y laboratorio:
  - un activo: `src/oracle/futures/lab.py`;
  - carteras: `src/oracle/futures/multi.py`, con familias en `multi_families.py`;
  - capital: `src/oracle/futures/capital.py`.
- Motor de ejecución: `src/oracle/live/` (paper, testnet, simulador; `live` bloqueado).
- Experimentos: `experiments/`, con resultados en `experiments/results/`.
- Informes y prerregistros: `docs/research/`; decisiones en `docs/DECISIONS.md`.
- Panel móvil: `dashboard/m008/index.html`, publicado como artifact 2HGvoMi6VqqHtGu8XNndVq
  (`docs/M008_ANDROID_GUIDE.md`); los datos se incrustan con `experiments/m008_build_dashboard.py`.
- Carry cubierto (M008): `src/oracle/futures/carry.py`; estado y continuidad en
  `docs/research/M008_STATE.md`.
- M009:
  - binarias: `src/oracle/binary/` y `experiments/m009_binary_prospective.py`;
  - ETH TREND: `src/oracle/futures/ethtrend.py`;
  - forense: `src/oracle/forensics/`;
  - panel: `dashboard/m009/index.html` (artifact 5WYjEKCnRZ5fM7wnFAChb3);
  - estado: `docs/research/M009_STATE.md`.
- M010.1 (C25 con meta-modelo congelado, solo local y T+1): `experiments/m010_c25.py`,
  `experiments/m010_c25_fidelity.py --prospective-only`; informe `docs/research/M010_1_C25_REPORT.md`.
- Flujo de investigación M007: `docs/research/M007_WORKFLOW.md`. Especialistas en `.claude/agents/`.

## Comandos
- `uv run --no-sync pytest -q`
- `uv run --no-sync ruff check .`
- `uv run --no-sync mypy`
- Ingesta reanudable: `uv run --no-sync python experiments/m007_data.py`

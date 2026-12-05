# PRERREGISTRO — ORACLE-SR-01 / EXP-0004

**Estado:** CONGELADO antes de ejecutar EXP-0004 y antes de inspeccionar cualquier resultado de la estrategia.
**Fecha y hora de congelamiento (UTC):** 2026-12-05T22:10:30Z
**Hipótesis:** H-016 (especificación `knowledge/hypotheses/H-016_ORACLE-SR-01.yaml`, hash canónico `484e9a9b7a3290f461ba17b78d86e1d65ee8523418f680c9a6ed06a70822087a`; REGISTRADA en `knowledge/hypotheses/registry.jsonl` en el mismo commit).
**Commit:** el que introduce este archivo, hijo de `011669061a4496feba1dc481b2230370650f4390`. Su hash y la hora de publicación registrada por GitHub se anotan después en `docs/PUBLICATION.md` (un archivo no puede contener el hash de su propio commit).

## 1. Qué se congela
- **Regla:** `config/strategies/oracle_sr01.yaml` v1.0.0 y `docs/strategies/ORACLE-SR-01.md`.
- **Protocolo y reglas de decisión:** `docs/strategies/ORACLE-SR-01_VALIDATION.md`.
- **Código** (huellas SHA-256):

| Archivo | SHA-256 |
|---|---|
| `config/licenses.yaml` | `cb6100f7cbc364c53932de5cbb30c235cb54cda883a6bb1c0fd23ae08e5fafe9` |
| `config/settings.yaml` | `46c1014adb681d5e68ef663dbae3b7c6780f1f1c2c02b71a9d2a785201672d19` |
| `config/strategies/oracle_sr01.yaml` | `f3571f0d838f306140fd7fa09692d34a7497dc7be01bb391f7377b04528fb570` |
| `docs/strategies/ORACLE-SR-01.md` | `afdfbfbd3c385bbe5eb5e26fca50df53eb56a05a4c32694ee1e9043727070339` |
| `docs/strategies/ORACLE-SR-01_VALIDATION.md` | `61a0e12ff40a131f5e092462cae12017f59a9b777b39d3f32dd2f1ce783091a6` |
| `experiments/exp_0004_build_inputs.py` | `de1e00ea99ad9c458fb042b3e076885eba19b1723831157f9d7d5c4f39f522c6` |
| `experiments/exp_0004_oracle_sr01.py` | `4267a2e39bd47e0cade9225fe778bef34cd064785645d284bac92c090c5fbbc0` |
| `knowledge/hypotheses/H-016_ORACLE-SR-01.yaml` | `4dd722cd37663e6c5f9e30403f01330c591d0ce32c257cfc9db96c7e7c4d0ea6` |
| `src/oracle/decision/expected_value.py` | `bb9c54bbb1d6a63f76343a616ebaa2e16a795c168ecfb28f80212a807cb0dd4e` |
| `src/oracle/features/regime.py` | `a75e3d7645d58f0d9dff501ddd7e1aa72054332d77d1fcc27e15d066df413a27` |
| `src/oracle/ingestion/binance_vision.py` | `1c3fe29e22bad3e831bcbc704e056185b8aa9ce6ce1b748c41cbd5b3109f88aa` |
| `src/oracle/ingestion/pipeline.py` | `945682bd9cdc45177800ef927be7aa95e22c05322f091ad2936bed51b8e5073e` |
| `src/oracle/labels/contract.py` | `941ca13b05decd129d2934a573e835fb23feda5e9128e94dc7515c14079a7471` |
| `src/oracle/simulation/__init__.py` | `6a40e47f2d31f8a95d4a0628a77c1a6ace6a5e6a066dd53908d0eacb2e2f3b2f` |
| `src/oracle/simulation/bars.py` | `7ca7cb9dd43842d3d63143a77a78889370deb01088e579c8020657b19ebeeb4a` |
| `src/oracle/simulation/engine.py` | `6d6aa726b55244f9704c782114879ec8fa73926b9cecdb75b62fff828210000f` |
| `src/oracle/simulation/metrics.py` | `e9a032225a611172777f99b45ae9eb4f7bbe8b79da91ea861695c5afed03a9c3` |
| `src/oracle/simulation/second_prices.py` | `df3d83e3f1723bc25288099f3f329d0138886f88c93a66cba5006c539b97e711` |
| `src/oracle/simulation/selection.py` | `fd026f643add58c497d98bd09340263baca5eba43390f80c00b47e70df673a4d` |
| `src/oracle/storage/datasets.py` | `86dfc229f4cd4f7121c0622331cc5515312ddcaa41b3e2317e3aa8e00841b611` |
| `src/oracle/strategies/__init__.py` | `dc222ae1ec962ed7e88415fb6714b01f00dd596b71dc5a56f54b43508e40d6f1` |
| `src/oracle/strategies/oracle_sr01.py` | `33339504289584e4fb19ad9338133eeca2f1f84d094ea91b4f4e9e96f67e6854` |
| `tests/test_exp_0004_pipeline.py` | `737e39d8f1ca9f2f0ae1ab83ad3d96dbce02fbdd417769cc284460674ec4eb03` |
| `tests/test_oracle_sr01.py` | `c1efa225de57cd1633a3311e3d5269676e289b700590b8fad1a728e14794ead9` |
| `tests/test_sr01_audit_regressions.py` | `8f5877e383b02689267558d8b4eac0406d4c2f0c66f3041b16aabcb4ef2d4503` |

Huella combinada de la tabla (SHA-256 de las líneas `<sha256>  <ruta>` ordenadas por ruta; reproducible con `audits/scripts/code_hash.py`): `a6e170fc5b6408a5a6fec8e3297a13e3962de2063a3adb50b1478b414ce81b04`.
Huella de todo `src/oracle/**/*.py` (41 archivos, mismo método): `22d572a22860d44e48b60b7863dd3c35c21f7de6601621f800c86cd4187d5e9c`.

- **Entorno:** Python 3.12.3, dependencias fijadas en `uv.lock` (SHA-256 `88590fb2f823d2217fe665b89c06c527906abbfc5905dd4cb579d7c7709ee24f`).

## 2. Conjunto de datos previsto
- **Velas spot de 1 s de Binance Vision**, BTCUSDT y ETHUSDT, 2022-01-01 … 2025-02-18:
  - archivos mensuales 2022-01 … 2025-01 y diarios 2025-02-01 … 2025-02-18;
  - cada archivo verificado contra su `.CHECKSUM` SHA-256 publicado;
  - un dataset normalizado por mes, identificado por su huella. Lista congelada en `experiments/results/EXP-0004_inputs.json` (SHA-256 `20b31cdd74cce1f918e465792e3093af1982e722ce3c075f8fb970afbc8f6f74`). El script anota esa huella en su salida (`inputs_sha256`) para poder compararla con esta.
- **Estado de los datos al congelar.** Ya están descargados y verificados; solo se ha mirado su integridad, nunca resultados de la estrategia:
  - 38/38 meses por activo; 98.915.007 segundos (BTCUSDT) y 98.915.008 (ETHUSDT), de 98.928.000 posibles;
  - 12.993 y 12.992 segundos ausentes en 8 meses; hueco máximo de 4.818 s, el 2023-03-24;
  - estado de calidad WARN en todos los meses, por huecos y por impresiones alejadas de la mediana local, que se marcan pero no se eliminan;
  - ningún FAIL.
- **Términos de uso:** verificados de nuevo antes de descargar (SHA-256 del texto = `99c4921d…`, igual al registrado).
- **Exclusiones:** semana sandbox 2024-01-01..07; holdout 2026; exclusión 2026-12-01..05; prueba prospectiva.
- **Huecos:** los segundos sin operaciones y los huecos de la fuente (p. ej. 2023-03, DEC-029) no se rellenan. La estrategia se abstiene si faltan minutos en su ventana de 66 velas.
- **Base de las velas de 1 min:** su construcción desde velas de 1 s se verificó **solo** en el sandbox (AUD-0007: 0 discrepancias frente a las velas de 1 min de Binance en 20.160 minutos). Ningún resultado de la estrategia se calculó en el sandbox.

## 3. Hipótesis
- **Principal (2 contrastes):**
  - en VALIDATION (2024 sin sandbox), para BTCUSDT y para ETHUSDT por separado, con h = 300 s, latencia 1 s, referencias estrictas (DEC-027), selección sin solapes, pago 0,80 y empates reembolsados;
  - H1: p(acierto | sin empate) > 5/9, frente a H0: p ≤ 5/9.
- **Secundarias predefinidas (4 contrastes):** las mismas condiciones con h = 60 s y h = 900 s.
- **Familia de 6 contrastes:**
  - prueba binomial exacta unilateral;
  - p de Wald robusto por conglomerados de día (CR1), porque la binomial supone independencia;
  - p de decisión = máx(ambos);
  - corrección de Holm sobre los p de decisión, α = 0,05.

## 4. Métricas que se informarán (todas, sean favorables o no)
Por activo, horizonte (60/300/900 s) y periodo (DEVELOPMENT, VALIDATION, ADDITIONAL, ALL).

**SR-01 con selección sin solapes**
- **Celdas:**
  - latencias 0, 1, 2 y 5 s con referencias estrictas;
  - VWAP de 5 s con latencia 1 s.
- **En cada celda:**
  - operaciones, evaluables y no evaluables; victorias, derrotas y empates;
  - acierto sin empates con IC de Wilson y bootstrap por días;
  - EV con pagos de 0,60 a 0,90, con empates reembolsados y como pérdida. Con IC por bootstrap de días para ambas reglas de empate;
  - p exacto, p por conglomerados y p de decisión, para cada pago;
  - pago de equilibrio;
  - caída máxima con pago 0,80, con ambas reglas de empate;
  - menor acierto detectable (α/6, potencia 0,8).

**SR-01 con frecuencia completa**
- Latencia 1 s, referencias estrictas.
- Mismas métricas; los p binomiales se marcan como no válidos por el solapamiento.

**Actividad**
- Velas, ventanas válidas, estados de decisión, candidatos por día y proporción de abstenciones.

**Diagnósticos de SR-01** (latencia 1 s, estricta, sin solapes; estimaciones puntuales)
- Desgloses por régimen de volatilidad, por dirección y por fase del reloj.
- Benchmark de dirección aleatoria (1.000 réplicas).
- Placebo de 24 h.
- Concentración: 5 mejores días, EV sin ellos, EV dejando fuera cada mes y EV por trimestre.
- Movimiento firmado de la señal a la entrada y de la entrada al vencimiento.

**Benchmarks** (momentum de 5 min y reversión simple)
- Las mismas celdas sin solapes que SR-01, con estimaciones puntuales, sin bootstrap.

**Diagnóstico de robustez**
- Extremos tomados de los cierres de 1 s; estimaciones puntuales.

## 5. Reglas de decisión
Exactamente las de `docs/strategies/ORACLE-SR-01_VALIDATION.md` §5 (SUPPORTED / REFUTED / INCONCLUSIVE por celda). Están implementadas en `confirmatory()` del script congelado.

## 6. Compromisos
- No se modificará ningún parámetro, convención ni regla de decisión tras ver resultados. Toda variante será un experimento nuevo con su propio prerregistro, evaluable solo en datos que no la hayan motivado (prospectivos).
- Se publicarán todos los resultados, incluidos los negativos.
- **Prospectivo:** desde 2026-12-06T00:00Z. Este prerregistro se publica antes de esa fecha. Puntos de control: 2027-03-06 y 2027-06-06, con α = 0,025 cada uno.
  - Las velas de 1 s del periodo prospectivo se reconstruirán desde aggTrades, porque Binance Vision no publica velas de 1 s después del 2025-02-18.
  - Antes de usar la reconstrucción, se exigirá igualdad exacta con las velas de 1 s publicadas en el sandbox.
- **Ejecución:** EXP-0004 se ejecuta solo con el árbol de trabajo limpio. El script lo comprueba y registra el commit.
- No se ejecutará dinero real ni se distribuirán señales.

## 7. Revisión adversarial previa al congelamiento
Un revisor independiente (subagente de solo lectura) auditó el código antes de congelarlo. Sus hallazgos y las correcciones aplicadas se resumen en `docs/strategies/ORACLE-SR-01_AUDIT.md`.

# Misión 006 — Derechos de datos y uso en vivo

Fecha: 2026-12-06. Fuente principal: revisión del agente A, con lectura directa de los textos citados.
«Hecho» significa que el texto citado lo dice; «Interpretación» es un criterio de ORACLE, **no
asesoramiento jurídico**.

## 1. Binance Vision (datos históricos usados en la investigación)
Términos «Vision Dataset Terms» v1.0, «Last Updated: August 26, 2026». Están en
https://raw.githubusercontent.com/binance/binance-public-data/master/TERMS_AND_CONDITIONS.md (SHA-256
registrado en `config/licenses.yaml`) y en https://data.binance.vision/Binance_Vision-Terms_of_Use.pdf.

**Hechos (cláusulas citadas):**
- **§2.4:** «Use of any data derived from, calculated with, or extracted from the Datasets
  (including charts, models, and derivative analytical indicators) is strictly governed by these
  Vision Dataset Terms».
- **§3.1:** licencia CC BY-NC-SA 4.0.
- **§3.4:** el uso comercial exige un acuerdo empresarial escrito con Binance.
- **§4.1:** usos permitidos: investigación académica, proyectos educativos no monetizados,
  «algorithmic historical backtesting for purely personal non-production research» y evaluaciones
  de código abierto no comerciales.
- **§4.2:** «You shall not use the Datasets for live proprietary trading execution, automated
  commercial order generation, or signal distribution to third parties…».
- **§4.4:** prohibida su integración en plataformas comerciales de bots.
- **§4.5:** las obras derivadas que se redistribuyan atribuyen a Binance Vision y mantienen
  CC BY-NC-SA 4.0.

**Interpretación:**
- La investigación y los backtests de ORACLE están permitidos.
- Operar en vivo con reglas o modelos **ajustados** con datos de Vision probablemente choca con
  §2.4 + §4.2, sea cual sea el tamaño de la cuenta. Por eso ORACLE:
  - no publica modelos entrenados (solo sus huellas);
  - no conecta el motor a datos de Vision.

## 2. API oficial de Binance (datos en vivo y del propio venue)
**Hechos:**
- Términos de uso de Binance para las entidades de ADGM, vigentes desde el 27-10-2026
  (https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/f7c3c8a8fbda48eaa272ff503b8c2e54c6c98ad4f0f2a1e5da3667af5962c7de.pdf):
  - §14.1.2: acceso a la cuenta por las API, «subject to separate API terms and our approval»;
  - §33.7: la tecnología incluye API «for trading, analysing trades and markets, constructing
    automated trading systems».
- No se encontró el documento separado de «API terms».

**Interpretación:**
- Operar de forma automatizada en la propia cuenta, con datos de la API oficial, es un uso
  contemplado, sujeto a esos términos y a los límites de tasa.
- Redistribuir esos datos o vender señales requiere permiso escrito.

## 3. Alternativas con licencia para uso en trading (no contratadas; sin coste asumido)
- **Tardis.dev** (https://docs.tardis.dev/legal/terms-of-service):
  - permite uso «internal business, research, educational or personal purposes. This includes
    trading»;
  - permite datos derivados (§9.1), prohíbe redistribuir (§9.2) y la licencia de lo descargado es
    perpetua (§9.4);
  - cubre Binance USDⓈ-M desde 2019-11 (operaciones, libro L2, funding, liquidaciones y OI desde
    2020-05): https://docs.tardis.dev/historical-data-details/binance-futures;
  - precio: no se obtuvo.
- **CoinAPI:** los planes de pago permiten sistemas de trading propietarios
  (https://www.coinapi.io/blog/coinapi-data-commercial-use-policy).
- **Kaiko/Amberdata:** licencias empresariales, sin precio público.
- **CryptoDataDownload:** gratuito bajo CC BY-NC-SA, con licencia comercial de pago aparte.

## 4. Decisión de ORACLE para la Misión 006
1. **Investigación:** se hace con Binance Vision, dentro de §4.1.
2. **Puente a uso real:** la estrategia que se congele se **re-deriva y comprueba con datos de la
   API oficial**, obtenidos por el conector Binance del usuario (solo lectura) o por su propia clave.
   Por eso se prefieren estrategias cuyos insumos tengan historia completa en la API: velas,
   funding y prima.
   - El interés abierto y las ratios de posicionamiento solo dan 30 días en la API. Una estrategia
     que dependa de ellos necesitaría un proveedor con licencia (p. ej., Tardis.dev) antes de
     operarse.
3. **El panel móvil** calcula la señal en el dispositivo del usuario con datos de la API oficial
   (conector Binance del propio usuario). Nunca usa datos de Vision.
4. **Antes de cualquier operación con dinero real:** el usuario debe confirmar que estos términos
   le permiten el uso previsto. ORACLE no puede darlo por hecho.

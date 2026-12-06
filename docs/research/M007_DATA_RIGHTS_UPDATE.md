# Misión 007 — Actualización de derechos de datos (Agente 1)

**Fecha:** 2026-12-06. Todas las consultas se hicieron ese día (UTC).

**Convenciones:**
- No es asesoramiento jurídico.
- **Hecho:** lo dice el texto citado. **Interpretación:** criterio del agente.
- No se creó ninguna cuenta, no se contrató nada y no se pagó nada.

Este documento actualiza `docs/research/M006_DATA_RIGHTS.md`, que sigue vigente salvo lo que se
indica aquí.

## 1. Binance Vision: sin cambios
**Hechos:**
- **Términos en GitHub** (https://raw.githubusercontent.com/binance/binance-public-data/master/TERMS_AND_CONDITIONS.md):
  - descargados el 2026-12-06 a las 16:06:42 UTC;
  - su SHA-256 es `99c4921dbe023cd68c1a447775707d621453cc78aec6ac0bfe2e6c06a5114ee0`, **idéntico** al
    registrado en `config/licenses.yaml` (obtenido el 2026-12-05);
  - siguen siendo la versión 1.0, «Last Updated: August 26, 2026».
- **PDF** (https://data.binance.vision/Binance_Vision-Terms_of_Use.pdf):
  - misma versión y fecha;
  - SHA-256 `0ec62cd26207f8be17f424d83240f671280ec4b17f7ef9a0026e7b6e0258121f`. No estaba registrado:
    se sugiere añadirlo a `config/licenses.yaml` (lo hace el director).
- **Cláusulas sin cambios:**
  - **§2.4:** los modelos y los indicadores derivados quedan sujetos a estos términos.
  - **§3.1:** licencia CC BY-NC-SA 4.0.
  - **§3.4:** «Commercial licensing is strictly excluded under this agreement; any commercial
    utilization requires a separate, written enterprise data license agreement executed with
    Binance».
  - **§4.1:** solo backtesting histórico «purely personal non-production».
  - **§4.2:** prohíbe «live proprietary trading execution, automated commercial order generation, or
    signal distribution to third parties for direct or indirect compensation».
  - **§4.3:** prohíbe la explotación comercial.
  - **§4.4:** prohíbe integrarlos en productos comerciales, herramientas de fondos o plataformas
    comerciales de bots.
  - **§4.5:** las obras derivadas redistribuidas mantienen CC BY-NC-SA 4.0.
  - **§5.3:** Binance puede retirar conjuntos de datos sin aviso.
  - **§3.3:** los términos no limitan los derechos CC sobre datos ya descargados.

**Interpretación:**
- Se mantiene la conclusión de M006: la investigación está permitida; operar con reglas o modelos
  ajustados con Vision choca con §2.4 + §4.2.
- §3.3 no abre una vía, porque la propia CC BY-NC-SA es «NonCommercial». Si operar por cuenta propia
  con ánimo de lucro es «comercial» en el sentido de CC NC es dudoso. ORACLE debe suponer que sí.

## 2. API oficial de Binance (uso en vivo)
**Hechos:**
- **Términos de las entidades ADGM**, vigentes desde el 27-10-2026
  (https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/f7c3c8a8fbda48eaa272ff503b8c2e54c6c98ad4f0f2a1e5da3667af5962c7de.pdf):
  - el PDF no ha cambiado (su SHA-256 coincide con la dirección de contenido de la URL);
  - **§14.1.2(b):** acceso por «Binance APIs, subject to separate API terms and our approval»;
  - **§27:** la licencia de la propiedad intelectual de Binance se concede «solely as necessary to
    allow you to receive the Binance Services for non-commercial personal or internal business use»;
  - **§33.7:** la tecnología incluye API «for trading, analysing trades and markets, constructing
    automated trading systems», sin responsabilidad de Binance por esos sistemas;
  - **§33.11:** los datos de terceros se usan bajo el riesgo del usuario.
- **«API Key Terms»:** la página de gestión de claves dice que usar la clave implica aceptarlos. Su
  texto no es público sin iniciar sesión: **no verificado**. Según una fuente secundaria
  (cryptomarkets.tools, actualizada el 2026-09-19), regulan la credencial y no dicen nada sobre
  republicar precios.
- **Cláusula antigua de la FAQ de datos históricos.** Según cryptomarkets.tools, aparece en las
  capturas de 2020-10 a 2023-02 [S]. Sin permiso escrito prohibía:
  - servicios de alimentación o difusión de datos de mercado de Binance;
  - servicios que cobren por esos datos o se lucren con ellos.

  La URL actual de esa FAQ devuelve «This article does not exist» (comprobado el 2026-12-06), así
  que su vigencia es desconocida.
- **Historia disponible en la API** (documentación de desarrolladores, 2026-12-06):

  | Endpoint | Límite por llamada | Historia |
  |---|---|---|
  | `/fapi/v1/klines` (con volumen tomador y número de operaciones) | 1500 | sin límite declarado |
  | Prima (`/fapi/v1/premiumIndexKlines`) | — | no re-verificado hoy (la página devolvió la sección de klines); M006 la consideró con historia completa |
  | `/fapi/v1/fundingRate` | 1000 | sin límite declarado |
  | Interés abierto, basis y ratios largo/corto | — | «only the latest 30 days / 1 month» |
  | `aggTrades` | — | solo las últimas 48 h |
  | `historicalTrades` | — | último mes |

- **Intervalos de funding variables por contrato:**
  - de 8 h a 4 h en algunos contratos (p. ej., desde el 2023-10-12);
  - a 1 h cuando se toca el techo o el suelo (anuncio del 2025-05-02);
  - cambios entre 2 h y 4 h en 2025;
  - la fórmula divide por 8/N, siendo N el intervalo en horas;
  - anuncio: https://www.binance.com/en/support/announcement/3243c81a35bd4f0c86a37315c3dc96cc.

  `funding_sum` y `funding_8h` del código ya lo tienen en cuenta.

**Interpretación:**
- **Uso permitido:** operar de forma automatizada en la propia cuenta con datos de la API oficial
  encaja en §27 (uso «personal or internal business») y en §33.7, sujeto a los API Key Terms (no
  leídos) y a los límites de tasa. Redistribuir datos o vender señales requiere permiso.
- **Re-derivación (DEC-039):** las 10 familias y A1-A3 solo usan velas, volumen tomador, funding y
  prima, así que se pueden reconstruir con la API para los símbolos que **siguen listados**.
  - No verifiqué si la API sirve velas de contratos ya deslistados. Si no lo hace, re-derivar sin
    sesgo de supervivencia 2022-2025 exige Vision (solo investigación) o un proveedor con licencia.
- **Interés abierto:** una hipótesis que dependa de él no es re-derivable con la API (solo 30 días).
- **Pendiente:** qué entidad de Binance y qué términos aplican al usuario según su residencia, y si
  puede operar derivados. No se ha evaluado.

## 3. Proveedores alternativos (precios públicos consultados el 2026-12-06; nada contratado)

| Proveedor | Datos útiles para ORACLE | Historia | Licencia: comercial, trading y modelos | Precio público | Verificación |
|---|---|---|---|---|---|
| **Tardis.dev** | Binance USDⓈ-M: operaciones con lado agresor (permite rehacer velas horarias y el volumen tomador), libro L2, cotizaciones, liquidaciones (desde 2020-01-07), `derivative_ticker` con funding, funding previsto, OI, marca e índice (OI desde 2020-05-13) | todos los contratos desde 2019-11-17; datos irregulares antes de 2020-05-14 | ToS del 2026-10-28: «Permitted Use» interno, de investigación o personal, «This includes trading…»; §9.1 datos derivados; §9.2 sin redistribución; §9.3 publicación de derivados solo en informes o agregados ≥ 10 min; §9.4 licencia **perpetua** de lo descargado; §9.5 modelos propios permitidos, sin modelos fundacionales para terceros ni venta de modelos; §9.7 lo obtenido directamente del exchange sigue sus términos; §10.4 pueden exigir cesar si hay infracción | Perpetuals: Academic 350 $/mes (trimestral o anual), Solo 700, Professional 1.000, Business 3.000; All exchanges Solo 1.200 | [T] |
| **CoinAPI** | OHLCV y operaciones; métricas de derivados (funding actual y siguiente, OI, marca, índice) para BINANCEFTS | no verificada para perpetuos de Binance | política de uso: plataformas de trading internas, investigación cuantitativa y modelos ML «Allowed»; salidas derivadas permitidas si no reconstruyen el dato; **sin redistribución** del dato bruto en ningún plan. No revisé los ToS vinculantes | Startup 79 $/mes, Streamer 249, Pro 599; pago por uso con 25 $ de crédito; Enterprise a medida | [T] (páginas de política) |
| **Kaiko** (desde 2026-06-02 incluye Amberdata) | indicadores de derivados: funding actual y previsto, OI | no verificada | términos estándar §1.1: uso «solely in connection with Client's internal business purposes»; derivados internos permitidos; para comercializarlos hace falta su permiso; sin redistribución; no menciona trading ni ML | indicadores de derivados: desde 750, 900 y 2.000 $/mes; datos de mercado a presupuesto | [T] términos y [R] |
| **Amberdata** | endpoints de funding y OI | no verificada | ToS no obtenidos | a presupuesto | [R]/[S] |
| **CoinDesk Data** (antes CCData/CryptoCompare) | API de mercado | — | acuerdo de licencia de la API del 22-04-2026: uso interno (§2.1); «the API Data is not intended for trading purposes» (§10.1.1); prohibido para índices o productos financieros (§2.4.3) → **la licencia estándar no sirve para operar** | — | [T] |
| **CoinGlass** | funding, OI, liquidaciones y ratios agregados por exchange | 1 h: de 180 a 720 días según plan; diario: toda la historia | Hobbyist y Startup «Personal use»; Standard y Professional «Commercial use»; ToS no revisados | 29, 79, 299 y 699 $/mes; Enterprise a medida | [T] (precios) |
| **Coin Metrics** | funding, OI y operaciones | en la API comunitaria, solo 24 h de datos de mercado | comunitaria con Creative Commons (probablemente CC BY-NC 4.0); Pro con licencia | a presupuesto | [S] |
| **CryptoDataDownload** | funding de perpetuos de Binance (29 símbolos, desde 2019-09-08) | — | gratuito con CC BY-NC-SA 4.0; licencia comercial «Pro» | API 79,99 $/mes (catálogo; no verificado) | [S] |

**Fuentes:**
- Tardis.dev: https://docs.tardis.dev/legal/terms-of-service, https://docs.tardis.dev/faq/billing-and-subscriptions,
  https://docs.tardis.dev/historical-data-details/binance-futures, https://tardis.dev/ y
  https://docs.tardis.dev/downloadable-csv-files/data-types.md.
- CoinAPI: https://www.coinapi.io/blog/coinapi-data-commercial-use-policy, https://www.coinapi.io/usage-policy
  y https://www.coinapi.io/market-data-api/pricing.
- Kaiko: https://kaiko.com/terms, https://www.kaiko.com/products/derivatives-risk-indicators y
  https://kaiko.com/news/kaiko-acquires-amberdata-in-landmark-digital-asset-data-consolidation.
- CoinDesk Data: https://data.coindesk.com/api-licence-agreement.
- CoinGlass: https://coinglass.com/pricing.
- Coin Metrics: https://docs.coinmetrics.io/packages/coin-metrics-community-data.
- CryptoDataDownload: https://www.cryptodatadownload.com/data/.
- Fuente secundaria sobre los términos de Binance: https://cryptomarkets.tools/guides/exchange-api-terms.

**Interpretación:**
- **Tardis.dev es el mejor candidato** para re-derivar, porque permite de forma expresa el trading y
  entrenar modelos propios, y la licencia de lo descargado es perpetua.
  - Con el plan Solo anual, la historia llega 4 años atrás, y 12 meses más pagando por
    transferencia (según su FAQ). Comprado en diciembre de 2026, cubre desde ≈ 2022-12, o desde
    ≈ 2021-12 con transferencia. Hay que confirmarlo antes de pagar.
  - Coste: ≈ 700 $/mes (Perpetuals, Solo). El plan Academic es para investigación universitaria y no
    parece adecuado para operar.
- **CoinAPI** es la opción explícita más barata (trading y ML permitidos), pero falta comprobar la
  profundidad de los perpetuos de Binance y si da archivos planos.
- **Riesgo residual:** los datos de un proveedor salen de los canales públicos de Binance. La
  licencia del proveedor rige su conjunto de datos, pero no elimina las pretensiones de Binance
  (Tardis §9.7 y §10.4). Para operar por cuenta propia el riesgo parece bajo, pero no es nulo.

## 4. Consecuencias para M007
1. **Investigación:** se sigue haciendo con Vision (§4.1).
2. **Antes de cualquier dinero real:** la estrategia que se congele se re-deriva y valida con la API
   oficial (símbolos listados) o con Tardis.dev (sin sesgo de supervivencia), como manda DEC-039.
3. **Interés abierto:** cualquier hipótesis futura que dependa de él necesitará un proveedor.
4. **Registro en `config/licenses.yaml` (director):**
   - el hash del PDF de Vision;
   - los ToS de Tardis.dev con fecha 2026-10-28, si se elige ese proveedor.
5. **Usuario:** debe confirmar que estos términos permiten el uso que pretende, incluidas su
   jurisdicción y la entidad de Binance que le corresponde.

## 5. No verificado
- El texto de los «API Key Terms» de Binance y la vigencia de la antigua cláusula de la FAQ de datos.
- Si la API oficial sirve velas y funding de contratos deslistados.
- La profundidad histórica de CoinAPI, Kaiko y Amberdata para perpetuos de Binance, y los ToS
  vinculantes de CoinAPI, Amberdata y CoinGlass.
- Los precios trimestrales y anuales de Tardis.dev: la página solo muestra precios mensuales.

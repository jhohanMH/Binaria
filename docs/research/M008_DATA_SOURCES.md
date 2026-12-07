# Misión 008 — Fuentes de datos y licencias

**Fecha:** 2026-12-07 (todas las consultas, UTC). Actualiza `M007_DATA_RIGHTS_UPDATE.md`, que sigue
vigente salvo lo que se indica aquí.

**Convenciones:**
- No es asesoramiento jurídico. No se creó ninguna cuenta, no se contrató ni se pagó nada.
- **[T]:** texto de la fuente primaria leído hoy. **[E]:** comprobado hoy con curl o con el conector
  MCP de solo lectura. **[S]:** fuente secundaria o extracto de buscador. **[M007]:** viene de
  `M007_DATA_RIGHTS_UPDATE.md` y no se ha re-leído hoy.
- «Interp.» marca un criterio del agente.

## 1. Cobertura técnica

| Fuente | Exchanges e instrumentos | Tipos de datos | Historia | Granularidad | Latencia |
|---|---|---|---|---|---|
| **API oficial de Binance** | Binance spot, USDⓈ-M y COIN-M | Velas spot y perp (con volumen tomador), funding (`/fapi/v1/fundingRate`, 1000 por llamada), prima, marca e índice; OI actual. Ratios e `openInterestHist`, **solo el último mes** [T]. Libro L2 por REST y WS; operaciones; WS `markPrice` con funding estimado. Liquidaciones por WS `forceOrder`: instantánea, **como mucho 1 por símbolo y 1000 ms** [S] | Velas y funding desde el listado. **Incluye deslistados:** SRMUSDT sirve velas perp, funding, prima y velas spot de 2022 [E]. Prima de BTCUSDT desde 2020-01-01 [E] | 1 s (spot) o 1 min (perp) hasta 1 mes; funding por evento (8 h, 4 h o 1 h) | Tiempo real (REST y WS). Desde este contenedor, api y fapi devuelven 451: solo por el conector MCP |
| **Binance Vision** | Las mismas | Velas, operaciones, aggTrades, `fundingRate` mensual (BTCUSDT desde 2020-01), prima, marca e índice. `metrics` (OI, ratios y tomador cada 5 min; BTCUSDT desde **2020-09-01**). `bookDepth` desde 2023-01-01. Liquidaciones: **solo COIN-M** (BTCUSD_PERP desde 2023-06-25); en UM, nada [E] | Desde 2017 (spot) y 2019-2020 (UM) | La del fichero (velas desde 1 s; métricas 5 min) | Ficheros diarios o mensuales, ≈ T+1 (no verificado) |
| **Tardis.dev** | Más de 50 exchanges: Binance, OKX, Bybit, Deribit, Hyperliquid… | Ticks de operaciones con lado, L2 incremental, cotizaciones, liquidaciones, `derivative_ticker` (funding y funding previsto, OI, marca, índice) | Binance UM desde 2019-11-17 [M007]. Lo accesible depende del plan: mensual → 4 meses; trimestral → 12; anual → 4 años (+12 meses pagando por transferencia) [T] | Tick | Histórico descargable. En vivo, sus librerías abiertas conectan directamente con el exchange, gratis y sujetas a los términos de ese exchange (§9.7) [T] |
| **OKX: API pública** | Spot, swaps, futuros y opciones | Velas, operaciones, libro, OI, funding actual con techo y suelo (±0,375 % en BTC) [E] | `funding-rate-history`: ~3 meses [E] | Funding cada 8 h | Tiempo real |
| **OKX: archivo histórico** (`/api/v5/public/market-data-history` y la página *historical-data*) | Spot y contratos (swaps comprobados) | Módulos [E]: 1 operaciones (desde 2021-09); 2 velas (desde 2023-07); 3 **funding (desde 2022-03)**; 4 y 5 L2 de 400 y 5000 niveles (desde 2023-03); 6 fichero `public_tbt` (contenido no verificado). Además, tipos de préstamo desde 2021-12 [T] | Ver columna anterior; máximo 10 meses por consulta [E] | Tick (operaciones), L2, funding por evento | Ficheros diarios o mensuales |
| **Bybit: public.bybit.com** | Perpetuos lineales (2186 carpetas), spot, 11 inversos | `trading/`: operaciones diarias (BTCUSDT 2020-03-25 … 2026-12-03). `spot/`: mensual desde 2022-11. `kline_for_metatrader4/`: velas de 1 y 15 min desde 2020. `premium_index/` y `spot_index/`: solo inversos. **Sin funding, OI, liquidaciones ni L2 de los USDT** [E] | Ver columna anterior | Tick y velas | ≈ T+4 (el último fichero el 2026-12-07 era del 03-12) [E]. La API está bloqueada por geolocalización (403): no se elude |
| **Deribit: API pública** | BTC, ETH y **151 perpetuos lineales USDC** listados hoy (altcoins y acciones tokenizadas) [E]; opciones | Funding horario (`interest_1h`, `interest_8h`), operaciones, libro, OI e índices | Funding de BTC-PERPETUAL al menos desde 2022-03 [E] | 1 h | Tiempo real |
| **Hyperliquid** (DEX, extra) | Perpetuos | `fundingHistory`, velas, libro | BTC al menos desde 2024-01 [E] | 1 h | Tiempo real |
| **CoinGlass API** | Agregado de los grandes exchanges | Funding, OI, liquidaciones y long/short por exchange | Velas de 1 h: 180-720 días según plan; **diario: toda la historia** en todos los planes [T] | 1 min-1 d | ≤ 1 min [T] |
| **Kaiko** (Amberdata incluida desde 2026-06) | No los nombra en la página | Funding actual y previsto, OI, liquidaciones por token, IV/griegas [T] | No publicada | — | «Real-time» |
| **CoinAPI** | Muchos; BINANCEFTS con métricas de derivados [M007] | OHLCV, operaciones, cotizaciones, libros; funding, OI, marca, índice | Profundidad de los perpetuos de Binance: no verificada | Tick-1 d | REST, WS y FIX |
| **Laevitas** | Opciones y perpetuos de varios exchanges | Funding, liquidaciones, OI, futuros con vencimiento, libro [T] | Free: 1 semana; Premium: 1 año [T] | — | API solo en Enterprise |
| **Velo** | binance, binance-futures, bybit, deribit… [T] | OHLCV y funding normalizado a 8 h [T]; OI y liquidaciones (doc. de gráficos [S]) | No publicada | Múltiplos de 60 min | API con clave; precio no publicado |

## 2. Licencias y precios

| Fuente | (a) Investigación | (b) Uso comercial | (c) Operar en vivo | (d) Modelos derivados | Precio público | Restricciones clave |
|---|---|---|---|---|---|---|
| **API de Binance** | Sí (interp.) | No sin permiso. Licencia de PI «solely… for non-commercial personal or internal business use» (§27) [M007] | **Sí, en la cuenta propia** (§33.7: API para «constructing automated trading systems») [M007] | Uso propio (interp.). Vender señales o redistribuir requiere permiso | **0 $** (límites de peso) | API Key Terms no públicos: no verificado. Antigua cláusula de la FAQ contra feeds y reventa [S] |
| **Binance Vision** | **Sí**, solo backtesting «purely personal non-production» (§4.1) | **No** (§3.4, §4.3, §4.4) | **No** (§4.2) | Quedan sujetos a los términos (§2.4): no sirven para operar | 0 $ | Términos v1.0 del 2026-08-26 sin cambios: SHA-256 `99c4921d…ee0` idéntico hoy [E]. CC BY-NC-SA 4.0 |
| **Tardis.dev** | Sí | Uso interno de negocio; sin redistribución (§9.2) | **Sí:** «Permitted Use… includes trading» (§1.1) [T] | Modelos propios sí; venderlos o modelos fundacionales para terceros, no (§9.5). Licencia **perpetua** de lo descargado (§9.4) | Perpetuals: Academic 350, Solo **700**, Professional 1.000, Business 3.000 $/mes. Spot o Derivatives: 450, 900, 1.350, 3.500. All Exchanges: 650, **1.200**, 2.200, 6.000 [T] | ToS del 2026-10-28. Academic: email universitario y pago trimestral o anual. Pedido mínimo 300 $. Sin compras sueltas ni descuentos. **Gratis el día 1 de cada mes** [T] |
| **OKX** (API y archivo) | No se menciona; para la operativa propia parece cubierta (interp.) | **No** sin consentimiento escrito (§9.4(a), (b), (d)) | Sí: «solely for your own personal, non-commercial trading and account management purposes» (§9.4) [T] | No entrenar modelos «intended to be commercialized» (§9.4(c)) | 0 $ | API Agreement del 28-07-2026. Prohíbe «publish, display»; limita la extracción masiva que excede la operativa personal. Se aplica también a los endpoints públicos [T] |
| **Bybit** (public.bybit.com) | Probable (interp.) | No verificado. Términos de la API: «shall not commercially exploit the APIs» [S] | No aplica: la API está bloqueada aquí | No verificado | 0 $ | **No hallé licencia del archivo.** La web devolvió 503 al lector: términos no leídos. Tratar como investigación personal |
| **Deribit** | Sí, uso personal | **No** sin aprobación (art. 4.6 de 2021 [T]) | Personal (interp.) | Los datos derivados también son «for personal use only» | 0 $ | Términos de miembro de Deribit FZE (26-01-2026), cl. 2.10: uso personal [S]; la página dio 403 al lector |
| **Hyperliquid** | No verificado | No verificado | No verificado | No verificado | 0 $ | Términos no leídos |
| **CoinGlass** | Sí | Solo Standard y Professional («Commercial use») [T] | Hobbyist y Startup son «Personal use»; si eso cubre operar por cuenta propia no está verificado | No verificado | Hobbyist **29 $/mes** (348 $/año), Startup 79 (948), Standard 299 (3.588), Professional 699 (8.388), Enterprise a medida [T] | Prohíbe copiar, vender o redistribuir (versiones no inglesas de los ToS [S]); ley de Hong Kong |
| **Kaiko / Amberdata** | Uso interno | Derivados comerciales con permiso [M007] | No se menciona | Internos sí [M007] | Indicadores de derivados: desde 750, 900 y 2.000 $/mes [T]. Amberdata redirige a Kaiko [E] | Sin redistribución |
| **CoinAPI** | «Allowed» [T] | Sin redistribución del dato bruto en ningún plan [T] | **Sí:** «Internal trading systems are generally considered internal use» [T] | IA interna permitida [T] | Pago por uso con 25 $ de crédito; Startup **79 $/mes** (69 anual), Streamer 249 (199), Pro 599 (499) [T] | Política de uso leída, ToS vinculantes no. Mostrar datos a terceros puede ser redistribución |
| **Laevitas** | — | No verificado | No verificado | No verificado | Free 0; Premium 50 $/mes por puesto (CSV, sin API); Enterprise 500 $/mes (API) [T] | ToS no leídos |
| **Velo** | — | No verificado | No verificado | No verificado | No publicado | Términos no hallados |

### Notas
- **Supervivencia:** la API oficial sirve velas, funding y prima de contratos deslistados.
  - Se probó con un solo símbolo (SRMUSDT) [E]. La vela diaria de prima probada tenía apertura y cierre = 0, así que hay que validar la calidad antes de usarla.
  - Si se confirma con más símbolos, re-derivar sin sesgo de supervivencia (DEC-039) es gratis y no necesita Vision ni Tardis.
- **Liquidaciones de Binance:**
  - no hay histórico público en la API (solo las propias, USER_DATA [S]) ni en Vision UM;
  - cualquier proveedor que las capture del WS `forceOrder` hereda el muestreo de ≤ 1 por segundo y símbolo (no verificado por proveedor).
- **Publicación en GitHub:**
  - OKX prohíbe «publish» datos de mercado y Deribit prohíbe publicar datos derivados salvo para uso personal;
  - si el repositorio es público, conviene publicar solo agregados mínimos de esas fuentes (interp.).
  - Vision (CC BY-NC-SA) y Tardis (§9.3) sí permiten informes.
- **Corrección a `M008_STATE.md`:**
  - el funding de OKX está disponible gratis **desde 2022-03** en el archivo, no solo ~3 meses;
  - Deribit ya no es «casi solo BTC y ETH» (151 perpetuos USDC), aunque su liquidez no está verificada.

## 3. Recomendación: la vía legítima más barata

1. **Investigación del carry spot-perp en Binance (funding y precios): 0 $.**
   - Binance Vision: velas spot y UM, funding mensual, prima y OI de 5 min desde 2020-09.
   - El conector MCP sirve para comprobaciones puntuales.
   - Licencia: solo investigación.
2. **Operar ese carry: 0 $.**
   - API y WebSocket oficiales de Binance (§27, §33.7): `markPrice`, velas, libro y funding.
   - La estrategia congelada se re-deriva con la historia de la API, que es gratuita e incluye deslistados según la prueba [E].
   - Hay que ejecutarla donde api y fapi sean accesibles de forma legítima. Este contenedor recibe 451; el MCP vale para pocas llamadas, porque cada respuesta pasa por el contexto.
   - Solo si una regla usa OI de más de un mes, liquidaciones o ticks hace falta Tardis:
     - Perpetuals Solo: **700 $/mes**. Con pago mensual solo da 4 meses de historia; con pago anual, 8.400 $ por 4 años (12 × 700; la FAQ dice que no hay descuentos).
     - Si además se necesitan ticks spot: All Exchanges Solo, **1.200 $/mes**.
     - Alternativa con derecho expreso a operar: CoinAPI Startup a **79 $/mes**, o pago por uso con 25 $ gratis. Antes hay que verificar su profundidad.
3. **Estudios de funding entre exchanges (investigación): 0 $ sin Bybit.**
   - Fuentes gratuitas:
     - Binance, por Vision o la API;
     - OKX, por el archivo desde 2022-03;
     - Deribit, con funding horario desde al menos 2022-03;
     - Hyperliquid.
   - Para añadir Bybit (su API está bloqueada y el archivo público no tiene funding):
     - CoinGlass Hobbyist: **29 $/mes** (348 $/año), con funding diario de toda la historia y uso personal.
     - Tardis Perpetuals: Academic, 350 $/mes con pago trimestral (= 1.050 $ por 12 meses de historia), solo con email universitario; Solo, 2.100 $/trimestre.
     - Los días 1 de cada mes de Tardis sirven gratis como control.
4. **Arbitraje en vivo entre exchanges:** los datos de cada exchange son gratis para uso personal, pero el usuario no puede ejecutarlo (sección 4).

## 4. Arbitraje de funding entre exchanges

**Mecanismo:**
- Corto en el perpetuo del exchange con funding alto y largo en el del funding bajo, en el mismo activo.
- Se cobra la diferencia y se está cubierto frente al precio.
- No existe margen cruzado entre plataformas: cada pata se financia y se margina por separado y puede liquidarse sola ([He et al.](https://arxiv.org/abs/2212.06888) [S]).

**Evidencia publicada:**
- **He, Manela, Ross y von Wachter** (arXiv 2212.06888, v7 del 17-09-2026) [T]:
  - las desviaciones de los perpetuos respecto al precio de no-arbitraje son mayores que en divisas tradicionales, se mueven juntas entre criptos y se reducen con el tiempo;
  - el arbitraje implícito tiene Sharpe alto, incluso con las comisiones más caras de Binance [S].
- **Schmeling, Schrimpf y Todorov,** «Crypto carry» ([BIS WP 1087](https://www.bis.org/publ/work1087.htm), revisado en 2025) [S]:
  - el carry medio supera el 10 % anual, a veces el 40 %;
  - lo sostienen la demanda apalancada de minoristas y la escasez de capital de arbitraje por restricciones de margen y regulación;
  - el arbitraje es arriesgado por los picos de margen y las liquidaciones;
  - un carry alto predice caídas.
- **Zhivkov** ([Mathematics 14(2):346](https://www.mdpi.com/2227-7390/14/2/346), 2026; 26 exchanges, 8 días a 1 min) [S]:
  - el 17 % de las observaciones tiene diferenciales ≥ 20 pb;
  - solo el 40 % de las mejores oportunidades gana tras costes y reversión del diferencial;
  - los CEX lideran a los DEX;
  - continuación con 2 meses de datos horarios: [IJFS 14(5):103](https://www.mdpi.com/2227-7072/14/5/103).
- **Makarov y Schoar** (2020, JFE 135(2), [doi:10.1016/j.jfineco.2019.07.001](https://doi.org/10.1016/j.jfineco.2019.07.001); conocido, no re-leído hoy):
  - las desviaciones entre exchanges son grandes y recurrentes, sobre todo entre países;
  - el capital de arbitraje está limitado.
- **Webs de proveedores** ([MEXC](https://www.mexc.com/learn/article/funding-rate-arbitrage-in-crypto-how-0-24-in-fees-eats-a-quarter-of-your-yield/1), [justscreener](https://justscreener.com/en/screeners-and-bots/funding-arb)) [S], de baja calidad:
  - hablan de 0,03-0,08 % por 8 h en pares grandes y de un suelo de ~15 pb;
  - la medición siguiente sugiere que exageran para BTC y ETH.

**Medición exploratoria del agente:**
- Alcance: no prerregistrada; ventana DEV del 2022-03-01 al 2024-12-31, fuera de las ventanas protegidas; 1037 días.
- Método: suma diaria del funding de Binance UM (Vision, licencia de investigación) menos la de OKX (archivo).

| Activo | Funding medio Binance / OKX (anual) | Media Binance − OKX | Mediana de \|Δ\| diaria | p95 de \|Δ\| diaria | Días con \|Δ\| ≥ 5 pb |
|---|---|---|---|---|---|
| BTC | 8,2 % / 6,7 % | +0,42 pb/día (1,5 %/año) | 1,07 pb | 3,5 pb | 1,5 % |
| ETH | 7,6 % / 5,3 % | +0,62 pb/día (2,3 %/año) | 1,28 pb | 4,7 pb | 4,1 % |
| SOL | −8,2 % / −8,4 % | +0,06 pb/día | 1,62 pb | 6,9 pb | 8,5 % |
| DOGE | 9,8 % / 9,3 % | +0,11 pb/día | 1,32 pb | 4,4 pb | 3,0 % |

**Costes y capital:**
- **Ida y vuelta perp-perp en dos exchanges:**
  - 4 ejecuciones taker de 0,05 % más 1 pb de deslizamiento cada una ≈ **24 pb**;
  - con el diferencial mediano (~1-1,6 pb/día) hacen falta 15-22 días para cubrir costes; con el p95, 4-7 días.
  - Solo el sesgo persistente es aprovechable: Binance > OKX en BTC y ETH, 1,5-2,3 %/año.
- **Capital repartido 50/50:**
  - sin apalancamiento, la rentabilidad sobre el capital es la mitad del diferencial (≈ 0,8-1,1 %/año bruto en BTC y ETH);
  - el carry spot-perp dentro de Binance rendía ~8 %/año bruto sobre el nominal (≈ 4 % sobre el capital a 1×);
  - ida y vuelta en Binance VIP0: spot 0,10 % (0,075 % con BNB) y perp 0,05 % (−10 % con BNB) por lado ≈ 24-30 pb más deslizamiento [S].
- **Riesgos:**
  - liquidación de una pata sin margen cruzado;
  - transferencias para reequilibrar (minutos a horas, comisiones, suspensiones de red);
  - intervalos de funding distintos (Binance 8, 4 o 1 h; OKX 8 h; Deribit e Hyperliquid 1 h);
  - **contraparte:** FTX detuvo los retiros el 2022-11-08 y se declaró en quiebra el 11-11 ([The Block](https://www.theblock.co/post/184176/ftx-appears-to-have-stopped-processing-withdrawals-on-chain-data-show), [ABC](https://abc7.com/a-timeline-of-the-historic-collapse-of-ftx/12468749/)).

**Viabilidad para este usuario: no.**
- Necesita una segunda cuenta con KYC y capital en ambas plataformas.
- Bybit está bloqueada desde aquí, y la elegibilidad del usuario en OKX o Deribit no está verificada.
- En pares grandes, el beneficio neto es inferior al del carry de un solo exchange.
- Análogos dentro de Binance (no evaluados): perpetuo USDⓈ-M frente a COIN-M del mismo activo, y perpetuo frente a futuro trimestral. Comparten contraparte, pero evitan transferencias.
- El estudio descriptivo entre exchanges sigue siendo útil como contexto o señal para el carry de Binance.

## 5. No verificado
- Los API Key Terms de Binance.
- La cobertura de deslistados con más de un símbolo.
- Términos y licencia de public.bybit.com y del texto completo de Deribit 2026 (403).
- Hyperliquid, Velo y Laevitas: términos.
- CoinGlass: si «Personal use» incluye operar.
- La profundidad de CoinAPI y Kaiko.
- El contenido del módulo 6 de OKX.
- La latencia de publicación de Vision y Tardis.
- Las comisiones de OKX.

## Fuentes
- **Tardis.dev:**
  - [precios](https://tardis.dev/)
  - [FAQ de facturación](https://docs.tardis.dev/faq/billing-and-subscriptions)
  - [ToS](https://docs.tardis.dev/legal/terms-of-service)
- **OKX:**
  - [API Agreement](https://www.okx.com/en-us/help/okx-api-agreement)
  - [datos históricos](https://www.okx.com/en-us/historical-data)
  - [documentación de la API v5](https://www.okx.com/docs-v5/en/)
- **Binance:**
  - [términos de Vision](https://raw.githubusercontent.com/binance/binance-public-data/master/TERMS_AND_CONDITIONS.md)
  - [`openInterestHist`](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Open-Interest-Statistics)
  - [funding](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Get-Funding-Rate-History)
  - [liquidaciones](https://developers.binance.com/docs/derivatives/usds-margined-futures/websocket-market-streams/Liquidation-Order-Streams)
  - [comisiones de futuros](https://www.binance.com/support/faq/360033544231)
- **Deribit:**
  - [términos de miembro](https://support.deribit.com/hc/en-us/articles/25944532191645-Deribit-Exchange-Membership-Terms-Deribit-FZE)
  - [art. 4.6 (2021)](https://insights.deribit.com/exchange-updates/deribit-updates-terms-of-service-as-of-29-january-2021/)
- **CoinGlass:**
  - [precios](https://www.coinglass.com/pricing)
  - [términos](https://www.coinglass.com/terms)
- **Kaiko:**
  - [indicadores de derivados](https://www.kaiko.com/products/derivatives-risk-indicators)
  - [compra de Amberdata](https://www.kaiko.com/news/kaiko-acquires-amberdata-in-landmark-digital-asset-data-consolidation)
- **CoinAPI:**
  - [precios](https://www.coinapi.io/market-data-api/pricing)
  - [política de uso](https://www.coinapi.io/usage-policy)
- **Laevitas:** [precios](https://www.laevitas.ch/pricing)
- **Velo:** [documentación de la API](https://docs.velo.xyz/api/data)
- **Bybit:** [archivo público](https://public.bybit.com/)

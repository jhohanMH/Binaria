# Plataformas para contratos binarios cripto de 15 min desde Chile (M009, línea A)

**Fecha:** 2026-12-07 (consultas en UTC). **Autor:** agente de plataformas, oleada 1.

**Pregunta:** dónde, si en algún sitio, pueden operarse de forma legal contratos como C13 y C25 (ETHUSDT)
o C20 (BTCUSDT). Son contratos CALL/PUT a 15 min, validados con el contrato hipotético MA0: Binance spot,
pago 0,80 y empates reembolsados. El usuario vive en Chile y solo tiene un teléfono Android.

**Convenciones:**
- **[T]:** texto de la fuente primaria leído hoy (página oficial, PDF extraído o JSON público).
- **[S]:** fuente secundaria o extracto de buscador.
- **[N]:** no verificado.
- **(interp.):** criterio del agente.
- **[T·F0]:** verificado en fuente primaria el 2026-12-05 (`docs/FASE_0_VIABILIDAD.md`).
- **[M007] / [M008]:** viene de esos informes; no se ha releído hoy.
- No es asesoramiento jurídico ni financiero.
- **Restricciones respetadas:** no se creó ninguna cuenta, no se instaló nada, no se pagó ni se contactó
  a nadie.
- **Accesos fallidos:** varias webs devolvieron 403, 429 o 503, o necesitan JavaScript. Lo que dependía de
  ellas queda en [S] o [N] (§8).

## 0. Conclusión

1. **Ninguna plataforma está autorizada por la CMF para ofrecer en Chile binarias ni contratos de evento
   sobre cripto.**
   - La Ley 21.521 considera instrumentos financieros los derivados y los CFD [T].
   - Quien los intermedie debe estar inscrito, y una empresa internacional debe tener domicilio en Chile
     [T].
   - Con lo verificado, **ninguna vía con dinero real puede calificarse de «legal y regulada en Chile»**.
2. **Hay productos de mercado real con reglas publicadas y BTC/ETH a 15 min:**
   - **OKX Event Contracts:** índice OKX y API pública [T];
   - **Polymarket:** Chainlink TWAP y API pública [T];
   - **Kalshi:** CF Benchmarks, regulado por la CFTC [T/S].
   - Los tres usan **ventanas fijas de cuarto de hora y precio de mercado**, no un pago fijo.
3. **Binance Event Contracts** tiene pago fijo, inicio flotante y empates reembolsados, pero:
   - vence a 10, 30 o 60 min, **no a 15** [T];
   - solo se opera en la app;
   - la CMF alertó en 2021 de que Binance no está supervisada [T].
4. **La única liquidación sobre Binance spot** entre lo evaluado es la de los mercados **horarios** de
   Polymarket (vela de 1 h) [T]. El horizonte no coincide.
5. **Excluir:**
   - los brokers OTC con cotización propia: IQ Option, Quotex, Pocket Option, Olymp Trade, Binomo y
     ExpertOption;
   - Deriv (sin binarias cripto; alerta CMF);
   - Crypto.com (solo EE. UU.);
   - las opciones vanilla (vencimiento mínimo diario);
   - Kalshi como fuente de datos sin ser miembro.
6. **Prueba legítima posible: sin dinero.**
   - Seguir con MA0.
   - Añadir una **sombra de mercado**: registrar en cada señal los datos públicos de OKX y Polymarket
     (strike, liquidación, resultado y precio de compra).
   - La sombra se prerregistra como fuente separada y solo se publican agregados.
7. **Clave económica:** con precio de mercado, el acierto de equilibrio es el precio pagado más la
   comisión.
   - El acierto de 2025 (C13 62,7 %, C20 60,9 %, C25 57,8 %) solo rinde si en la señal se compra por debajo
     de ~0,58–0,63 antes de comisiones (interp.).
   - Ese precio no se conoce: hay que medirlo.

## 1. Marco chileno

### Ley Fintec (21.521, Diario Oficial del 04-01-2023) [T]
- **Art. 3 n.º 8:** «Se considerarán instrumentos financieros… contratos derivados, contratos por
  diferencia».
- **Art. 3 n.º 9:** intermediación incluye adquirir o enajenar «por cuenta propia» para el tercero. Un
  bróker contraparte de binarias encaja en esta definición (interp.).
- **Art. 5:** «Sólo podrán dedicarse en forma profesional» a esos servicios los inscritos en el Registro
  de Prestadores (RPSF). «Las empresas internacionales… deberán tener domicilio en Chile».
- **Art. 14 a):** prestar los servicios sin inscripción es una infracción grave.

### Aplicación por la CMF
- **Periodo transitorio:**
  - la NCG 502 rige desde el 03-02-2024 [S];
  - desde el 03-02-2025 solo pueden prestar servicios los inscritos o con solicitud en trámite no rechazada
    [T];
  - los demás «se encuentran operando fuera del marco legal» y «pueden estar sujetas a medidas de
    fiscalización y sanciones» (CMF, 04-02-2025) [T].
- **Opciones binarias:** no encontré ninguna alerta ni norma de la CMF que las nombre [S/N].
- **Tabla de advertencias de la CMF** (leída hoy) [T]:
  - **Binance**, 06-08-2021: «entidad no supervisada», sin autorización para prestar servicios en Chile
    (comunicado del 06-08-2021);
  - **DERIV** (deriv.com), 22-04-2023;
  - **«OKX (Imitadora)»** (okxieoo.com), 04-08-2026: es un clon, no OKX.
  - **Sin entrada:** IQ Option, Quotex, Pocket Option, Olymp Trade, Binomo, ExpertOption, Bybit,
    Polymarket, Kalshi y Crypto.com.
  - No figurar en la tabla no significa estar autorizado.
- **RPSF:** no pude leer el registro completo (§8).
  - Fuentes secundarias dicen que ni Binance ni OKX están inscritos [S].
  - Capitaria (CFD) tenía la solicitud en trámite en abril de 2026 [S].
  - **No encontré ningún prestador regulado por la CMF que ofrezca binarias ni contratos de evento cripto**
    [S] (interp.).
  - La Bolsa de Santiago lanzó opciones sobre acciones, que no son binarias [S].
- **El cliente:** la ley sanciona al prestador.
  - No hallé una norma que prohíba al residente contratar con una plataforma extranjera [S].
  - Si lo hace, queda sin protección de la CMF (interp.).
- **Apuestas:**
  - la Corte Suprema (12-09-2023) declaró las apuestas en línea «proscrita[s] en el ordenamiento jurídico
    chileno» [S];
  - Subtel ordenó bloquear 42 dominios el 01-09-2026 y 37 más el 21-09-2026 [S];
  - en la lista del 1-sep no hay brokers de binarias ni mercados de predicción [S];
  - el proyecto de ley (boletín 14.838-03) sigue en el Senado; el 09-11-2026 se aprobó una indicación para
    prohibir las casas de apuestas [S].
  - Un mercado de predicción podría calificarse de apuesta. Es una cuestión para un abogado (interp.).

### Otras jurisdicciones
- **UE:** la prohibición temporal de ESMA expiró en 2019, sustituida por medidas nacionales permanentes
  [T·F0].
- **Reino Unido:** la FCA prohíbe la venta de binarias a minoristas [S].
- **Australia:** ASIC las prohíbe hasta el 01-10-2031; un 80 % de los clientes perdía [S].
- **India:** la «Alert List» del RBI (19-11-2025) incluye a IQ Option, Quotex, Pocket Option, Olymp Trade,
  Binomo y Expert Option; Deriv no figura [T].

## 2. Tabla comparativa

«Regulado» se refiere a Chile salvo que se indique otro regulador.

| Plataforma | ¿Regulada? | ¿Acepta Chile? | ¿Cripto a 15 min? | Pago y empate | Fuente de liquidación | API | Términos sobre automatización y datos | Demo |
|---|---|---|---|---|---|---|---|---|
| **Binance Event Contracts** | No. CMF 2021: «no supervisada» [T] | Solo «ciertos países», sin lista publicada [T]. Chile [N] | **No.** BTCUSDT/ETHUSDT a 10 min, 30 min, 1 h y 1 d [T] | Ratio fijo al abrir, calculado por Binance [T]; ~0,80 [S]. Empate: se devuelve la prima [T] | Índice de precio de Binance: media ponderada de ~15 exchanges, Binance incluido. Apertura al segundo siguiente a la orden; cierre al vencimiento [T] | **No: solo la app** (Android ≥ 3.9.5) [T] | Prohíbe herramientas automáticas no autorizadas [T]. API oficial para uso propio [M007] | [N] |
| **OKX Event Contracts** | No en Chile [S]. Chile se atiende «through OKX El Salvador» [T] | LatAm elegible; no EE. UU., Reino Unido ni EEE [T]. Chile concreto [N] | **Sí:** BTC/ETH-UPDOWN-15MIN, además de 5 min [T] | Precio de mercado 0,01–0,99; el acierto cobra 1 USDT [T]. Sin comisión de liquidación; maker −0,009 [S]. Empate: gana «Higher» [T] | Índice OKX: Binance 25 %, OKX 25 %, Coinbase 18,75 %, Bybit 18,75 %, Bitget 12,5 % [T]. Strike al inicio de la ventana; liquidación = media de 60 s [T] | **Sí:** series y mercados públicos sin autenticación; órdenes con `outcome` [T] | Uso personal no comercial; no publicar datos [M008]. Límites de órdenes [T] | Demo general [S]; para Event Contracts [N] |
| **Polymarket 15 min** | No regulada; términos bajo ley de Panamá [T]. Sin alerta CMF [T] | Sí: Chile no está ni bloqueado ni en «close-only» [T] | **Sí:** BTC/ETH Up/Down en ventanas fijas [T] | Precio de mercado. Comisión taker 0,05·p(1−p) en BTC y 0,01·p(1−p) en ETH [T]: a 0,50 el pago neto es 0,951 y 0,990. Empate: Up [T] | Chainlink BTC/USD y ETH/USD, TWAP de 60 s: inicio frente a fin [T] | **Sí:** Gamma y CLOB (libro por WS); órdenes firmadas [T] | Prohíbe el scraping con robots y la VPN. La restricción de los «Data» alcanza solo a entidades profesionales y distribuidores [T] | No [N] |
| **Polymarket 1 h** | Igual | Igual | No: 1 h | Sin comisiones [T]. Empate: Up [T] | **Vela de 1 h de Binance BTCUSDT/ETHUSDT:** apertura frente a cierre [T] | Igual | Igual | No [N] |
| **Kalshi** | CFTC (EE. UU.) [T]. No en Chile; sin alerta CMF [T] | Fuera de EE. UU. según el Member Agreement [T]. Chile no está entre los 55 restringidos [S] | **Sí:** KXBTC15M [S]; ETH [N] | Precio de mercado; taker ≈ 0,07·p(1−p) [S] (≈ 0,93 a 0,50). Empate [N] | CF Benchmarks RTI: media del minuto previo a la apertura y al cierre [T] | Sí: REST público [T]; WS con clave [S] | **API solo para la operativa propia de miembros; no almacenar ni compartir datos** [T] | Entorno demo con fondos ficticios [S] |
| **Gate Event Contracts** (añadida) | [N] | [N] | Sí: BTC/ETH a 5 min, 15 min, 1 h y 4 h (jul-2026) [T] | 0,01–0,99; el acierto cobra 1 USDT; sin comisión de liquidación [T]. Empate: Up [T] | Chainlink TWAP [T] | [N] | [N] | [N] |
| **Bybit Odds** (añadida) | No en Chile [N]. Sin alerta CMF [T] | Bybit no restringe Chile [S]; Odds [N] | Sí: BTC/ETH Up/Down a 5 y 15 min; el reloj empieza al casar la orden [T/S] | Retorno mostrado antes de la orden [T]. **Empate: pérdida** [S] | Índice de Bybit al vencimiento [S] | **No** [S] | [N] | [N] |
| **Crypto.com Prediction** | CDNA, regulada por la CFTC [T] | **Solo EE. UU.** [T] | — | — | — | — | — | — |
| **Deriv** | Entidades en BVI, Vanuatu, Labuan, Mauricio y Caimán; la de SVG sin licencia [T]. **Alerta CMF del 22-04-2023** [T] | [N] | **No:** BTC solo como CFD y multiplicadores [T] | — | Feed propio: «no “official” price source»; precios con «bias in our favour» [T] | Sí: WS público sin autenticación; trading con token [T] | No almacenar el feed (caché ≤ 24 h); redistribuirlo es abuso [T] | Sí [S] |
| **IQ Option** | Digital Invest Ltd (FSA Seychelles, SD085) [T]. Fuera del EEE, Sky Ladder LLC (SVG), sin CySEC [T]. RBI y Banco de Rusia [T] | Chile no figura entre los excluidos [T] | Binarias y digitales cripto de 1–5 min [T]; cripto a 15 min [N] | Binarias: pago fijo. Digitales: variable, hasta 900 % [T]. **Empate: pérdida** en digitales [T] | **Cotización propia:** (Bid+Ask)/2 del servidor. Puede corregir o anular «non-market quotes» [T] | No oficial [S] | Cierre de cuenta por software HFT «abusivo» y por VPN/VPS. Prohíbe copiar contenidos [T] | Sí [S] |
| **Quotex** | No regulada [S]. CNMV 2021 [T·F0]; CMVM y KNF [S]; RBI [T] | Probable [S] | Cripto OTC [S] | Hasta 98 % [S]. Empate [N] | Feed OTC del propio bróker [S] | No encontrada [S] | [N]: la web da 403 | Sí [S] |
| **Pocket Option** | No regulada [S]. FCA (29-09-2021, actualizada el 10-02-2026) [T]; RBI [T]; BCSC 2026 [S] | Probable [S] | Cripto OTC [S] | Hasta 92 % [S]. Empate [N] | Propio [S] | No [S] | [N] | Sí [S] |
| **Olymp Trade** | Miembro de la Financial Commission, que no es un regulador [S]. RBI [T] | Probable [S] | Operaciones a tiempo fijo sobre cripto [S] | Hasta ~93 %; en cripto, mucho menos [S]. Empate [N] | Propio [N] | No [S] | [N]: el PDF no resuelve | Sí [S] |
| **Binomo** | FinaCom [S]; CySEC 2019 [S]; RBI [T] | Probable [S] | [N] | Hasta 90 % [S]. Empate [N] | Propio [N] | No [S] | [N] | Sí [S] |
| **ExpertOption** | EOLabs LLC (SVG) [S]. RBI [T] | Probable [S] | [N] | [N] | Propio [N] | No [S] | [N] | Sí [S] |
| **Opciones vanilla** (Deribit, OKX, Bybit, Binance) | Según el exchange; ninguno en Chile [N] | Probable [S] | **No:** el vencimiento mínimo es diario (Deribit, 08:00 UTC) [S] | Prima de mercado; no son binarias | Precio de entrega del exchange | Sí | Según el exchange [M008] | Testnet [S] |
| **Alternativa regulada por la CMF** | — | — | **Ninguna encontrada** [S] (interp.) | — | — | — | — | — |

## 3. Notas por plataforma

### Binance Event Contracts
- **Fuente:** FAQ oficial (publicada el 2024-12-23, actualizada el 2026-10-28) [T].
- **Producto:** BTCUSDT y ETHUSDT; vencimientos de 10 min, 30 min, 1 h y 1 d.
  - Prima mínima de 5 USDT.
  - Pérdida diaria máxima de 10.000 USDT, con enfriamiento de 7 días por cada 50.000 USDT de pérdidas.
- **Ratio de pago:** «calculated internally based on the asset volatility and market risk»; queda fijo al
  abrir.
- **Precios de apertura y cierre:** se toman del «Price Index».
  - Desde el 2026-01-28, la apertura es «the next second after placement».
  - Ejemplo de la FAQ: orden a las 17:59:59, apertura a las 18:00:00 y vencimiento a las 18:10:00.
- **Empate con el strike:** se paga una cantidad igual a la prima.
- **Acceso:** «only available via the Android and iOS app». Sin subcuentas desde 2025-09.
  - Hubo suspensiones en enero de 2026.
- **Índice:** media ponderada.
  - Fuentes: Binance, OKX, Coinbase, Kraken, Bybit, Bitget, KuCoin, Gate, MEXC, Bitfinex, HitBTC y varios
    DEX.
  - Hay topes de desviación por fuente; las ponderaciones no se publican (FAQ del índice, actualizada
    el 2026-12-04) [T].
- **Antecedentes:** sin pago típico publicado.
  - «0,8» procede de usuarios [S] y de un artículo académico que lo supone [S].
  - Binance «strictly prohibits the use of unauthorized automated trading tools» (blog del 2025-11-25)
    [T].

### OKX Event Contracts
- **Disponibilidad:** «available to eligible traders in Asia, the CIS region, and Latin America»; «Not
  available in the US, UK, and EEA» [T].
- **Entidad para Chile:** los términos de servicio (29-10-2026) incluyen Chile entre los países atendidos
  por OKX El Salvador [T].
- **API** [T]:
  - lanzada el 2026-04-15;
  - series, eventos y mercados son «Public» desde el 2026-05-19;
  - las órdenes usan el parámetro `outcome` (yes/no);
  - solo se publican datos de mercado del YES; el NO se deduce.
- **Series vigentes hoy:** incluyen `BTC-UPDOWN-15MIN` y `ETH-UPDOWN-15MIN`, liquidadas con `okx_index`
  [T].
- **Ejemplo de mercado** `BTC-UPDOWN-15MIN-261207-1230-1245` [T]:
  - strike 47.300,5, fijado a las 04:30:03 UTC;
  - liquidación 47.357,6 a las 04:45:00;
  - `outcome` = 1.
  - El endpoint devuelve los últimos 100 mercados.
- **Reglas:**
  - «Settlement Price ≥ Strike Price → Higher wins» [T];
  - la liquidación es la media de las velas de 1 s del índice [T];
  - la ventana de 15 min pasó de 60 a 15 s el 2026-05-14 y de 15 a 60 s el 2026-08-17 [T].

### Polymarket
- **Mercados de 15 min** (JSON de Gamma del 2026-12-06 07:00–07:15 ET) [T]:
  - «Up» si el TWAP de 60 s de Chainlink al final es mayor o igual que al inicio;
  - `resolutionSource`: data.chain.link (btc-usd-twap-60s-streams);
  - comisión `rate` 0,05 en BTC y 0,01 en ETH, solo para takers;
  - `eventMetadata` publica `priceToBeat` y `finalPrice`.
- **Mercados horarios:** «according to Binance BTC/USDT» (o ETH/USDT), vela de 1 h, con `feesEnabled`
  falso [T].
- **Términos de uso** (vigentes desde el 2026-08-11) [T]:
  - prohíben «data mining tools, robots, crawlers… to scrape» y la VPN para eludir restricciones;
  - el acceso a los «Data» está restringido solo para entidades profesionales de mercados de capitales y
    distribuidores de datos;
  - la resolución depende de UMA o de Chainlink.
- **Datos en vivo:**
  - el canal de mercado del CLOB (`wss://ws-subscriptions-clob.polymarket.com/ws/market`) se suscribe
    sin credenciales en el ejemplo oficial [T];
  - el TWAP de Chainlink en vivo (PolyBolt) exige credenciales CLOB y una clave de Chainlink [T].

### Kalshi
- **Internacional:** la elegibilidad fuera de EE. UU. depende del Member Agreement [T].
  - Fondeo internacional con tarjeta, transferencia (mínimo 1.000 USD) o cripto [T].
  - El PDF del acuerdo devolvió 429; la lista de restringidos viene de [S].
- **Cripto** [T]: «Most crypto price markets settle on a CF Benchmarks index»; el mercado de 15 min
  compara la media del minuto previo al cierre con la del minuto previo a la apertura.
- **Developer Agreement v1.1** [T]:
  - «limited to facilitating a members own trading»;
  - prohíbe almacenar datos de la API salvo para la operativa propia y compartirlos sin permiso;
  - exige ser miembro.

### Deriv
- **Términos de trading** (R26|03, 20-08-2026) [T]:
  - la entrada de las opciones digitales es «the next tick after our servers process the contract»;
  - se aplican filtros de ticks y correcciones;
  - las decisiones de Deriv son «final and binding».
- **Términos de la API** (R26|03, 16-11-2026) [T]: «You are not allowed to store any content (such as feed
  data)»; solo se permite caché de 24 h.

### IQ Option
- **Condiciones generales de Digital Invest Ltd** [T]:
  - la ejecución es «the Company acting as the Client's counterparty»;
  - lista de residentes excluidos (EE. UU., Canadá, Australia, Reino Unido, EEE, Japón, Israel, Rusia,
    Ucrania…) sin Chile.
- **Clientes fuera del EEE:** los atiende «SKY LADDER LLC» (SVG), que «does not fall under CySEC
  supervision» (blog actualizado el 2026-04-01) [T].
  - No consta si Chile depende de esa entidad o de la de Seychelles [N].

### Quotex, Pocket Option, Olymp Trade, Binomo y ExpertOption
- **Términos:** no los pude leer [N]. Quotex devolvió 403, Olymp Trade no resuelve y Binomo y ExpertOption
  necesitan JavaScript.
- **Lo que sí consta:** las alertas de reguladores de la tabla.
- **Coinciden las fuentes secundarias en:** cotización propia u OTC, el bróker como contraparte, sin API
  oficial y demo gratuita [S].
- **Herramientas:** ORACLE no usará librerías no oficiales (DEC-010).

## 4. Encaje con el contrato validado (MA0)

| Producto | Inicio | Plazo | Referencia | Empate | Pago | Encaje |
|---|---|---|---|---|---|---|
| **MA0 (validado)** | Primera operación ≥ señal | 15 min | Binance spot (última operación) | Reembolso | Fijo, 0,80 | — |
| Binance Event Contracts | Segundo siguiente a la orden | 10, 30 o 60 min, o 1 d | Índice de Binance | Reembolso | Fijo, interno | Plazo distinto: exige nuevo prerregistro |
| Bybit Odds | Al casar la orden | 15 min | Índice de Bybit | Pérdida | Fijo | El más parecido en estructura; difiere en referencia y empate; sin API [S] |
| OKX / Polymarket / Kalshi / Gate | Ventana fija: cuartos de hora en OKX y Polymarket [T]; Kalshi [S]; Gate [N] | 15 min | Índice OKX / TWAP Chainlink / CF RTI / Chainlink | Higher o Up / Up / [N] / Up | Precio de mercado + comisión | Ver notas |
| Polymarket horario | Hora en punto | 60 min | Vela de 1 h de Binance | Up | Precio de mercado | Plazo distinto |
| Brokers OTC | Orden | Libre | Cotización propia | Varía | Fijo | No verificable |

**Notas:**
- **Referencia:** a 900 s, el índice de Binance cambia el resultado frente a spot en el 1,60 % (BTC) y el
  2,01 % (ETH) de las decisiones; un VWAP de 10 s, en el 2,02 % y el 2,33 % [T·F0].
  - Las referencias promediadas (TWAP, medias de 60 s) deberían quedar en ese orden (interp.).
  - Los empates a 900 s son ≤ 0,3 % [T·F0]: la regla de empate pesa poco (interp.).
- **Horario:** C13 decide a las HH:00 UTC y su entrada coincide con el inicio de las ventanas fijas
  (interp.).
  - C20 y C25 disparan en minutos arbitrarios: en ventanas fijas solo encajarían sus señales de :00, :15,
    :30 y :45.
  - Las demás entrarían a mitad de ventana: sería otro contrato (interp.).
- **Precio de compra:** el mercado puede incorporar la señal antes de que se compre (selección adversa,
  interp.).
  - Pago neto según el precio p de compra:

| p | Polymarket BTC | Polymarket ETH | Kalshi (estándar) | Sin comisión |
|---|---|---|---|---|
| 0,50 | 0,951 (equilibrio 51,3 %) | 0,990 (50,3 %) | 0,932 (51,8 %) | 1,000 (50,0 %) |
| 0,52 | 0,878 (53,3 %) | 0,914 (52,3 %) | 0,861 (53,8 %) | 0,923 (52,0 %) |
| 0,55 | 0,778 (56,2 %) | 0,810 (55,3 %) | 0,763 (56,7 %) | 0,818 (55,0 %) |

  - Comparación: el pago fijo de 0,80 equivale a un equilibrio del 55,56 %; 0,70, del 58,82 %.

## 5. Recomendación

### 5.1 Lo que sí permite una prueba prospectiva legítima, sin dinero
1. **Seguir la prueba MA0** con Binance spot, como en `PREREGISTRATION_M009_BINARY.md`.
2. **Sombra de mercado:** sin cuenta y sin órdenes, registrar en cada señal y en cada ventana los datos
   públicos de:
   - **OKX:** `BTC/ETH-UPDOWN-15MIN`;
   - **Polymarket:** 15 min, y 1 h como control sobre Binance.
   - **Qué medir:**
     - concordancia de resultado con MA0;
     - precio YES/Up disponible en el instante de la señal, que da el pago implícito;
     - empates y anulaciones.
   - **Antes de recoger:** prerregistrarlo como fuente nueva (`SOMBRA_<plataforma>`), porque el addendum
     §3 exige prerregistro para cualquier idea nueva.
   - Nunca se mezcla con MA0.
3. **Binance Event Contracts:**
   - el resultado basado en el índice puede reconstruirse con la API oficial de Binance (§5.3);
   - pero es otro plazo (10 o 30 min) y necesita hipótesis y prerregistro propios;
   - el ratio de pago solo se ve en la app: anotarlo exige una cuenta del usuario, decisión suya y fuera de
     este encargo.
4. **Demo** (`DEMO_<plataforma>`): aporta poco.
   - En los brokers OTC el feed es propio y no valida nada.
   - Kalshi tiene una demo con fondos ficticios, pero exige cuenta y sus precios pueden no ser los de
     producción [N].
5. **Dinero real:** no recomendado. Si el usuario lo considerara:
   - primero asesoría legal en Chile;
   - consulta propia en el buscador de la CMF;
   - por estructura y documentación, los únicos candidatos razonables serían OKX Event Contracts (API, 15
     min, índice publicado) y, manualmente, Binance o Bybit;
   - ninguno está autorizado en Chile.

### 5.2 Excluir
- **IQ Option, Quotex, Pocket Option, Olymp Trade, Binomo y ExpertOption:**
  - offshore, con alertas de reguladores;
  - contraparte con cotización propia no verificable y facultad de anular «non-market quotes»;
  - términos contra la automatización;
  - sin API oficial (DEC-010).
- **Deriv:** no ofrece binarias cripto, tiene alerta de la CMF y prohíbe almacenar su feed.
- **Crypto.com Prediction:** solo EE. UU.
- **Opciones vanilla:** no hay vencimiento de 15 min.
- **Kalshi:** excluido como fuente de datos mientras el usuario no sea miembro (Developer Agreement).
- **Gate y Bybit Odds:** pendientes de verificación (§8). Bybit Odds, sin API y con empate perdedor.

### 5.3 Datos que pueden registrarse

| Dato | Fuente legítima | Modo | Condiciones |
|---|---|---|---|
| Binance spot (MA0) | API y WS oficiales; Vision T+1 | API | Vision solo para investigación; para operar, la API (DEC-039) |
| Índice de Binance (Event Contracts) | `/fapi/v1/indexPriceKlines` (1 min); stream `markPrice@1s`, que incluye el índice [S] | API | Uso propio [M007] |
| OKX: strike, liquidación y resultado | `GET /api/v5/public/event-contract/series` y `/markets`, sin autenticación [T] | API | Personal y no comercial; no publicar datos brutos [M008]. El uso para investigación sin cuenta no está previsto expresamente (interp.) |
| OKX: precio YES y libro | Datos de mercado `instType=EVENTS`, solo YES [T] | API | Igual |
| Componentes del índice OKX | `/api/v5/market/index-components` [T] | API | Igual |
| Polymarket: `priceToBeat`, `finalPrice` y resultado | Gamma: `events?slug=btc-updown-15m-<ts>` [T] | API | Términos §4.2: sin scraping; no redistribuir a profesionales [T] |
| Polymarket: libro | WS del CLOB `/ws/market` [T] | API | Igual |
| TWAP de Chainlink en vivo | PolyBolt: credenciales y clave de Chainlink [T] | — | No disponible sin cuenta; usar `finalPrice` a posteriori |
| Kalshi | — | — | No: hace falta ser miembro [T] |
| Ratio de Binance Event Contracts o Bybit Odds; operación demo o real | Pantalla de la app del usuario | **Manual** | Registrar antes del resultado: hora UTC, plataforma, activo, dirección, importe, ratio o precio, strike, vencimiento, liquidación y resultado, más el hash de la captura |
| Brokers OTC | — | — | Excluidos |

- **Repositorio público:** publicar solo agregados de OKX y Polymarket, nunca series brutas (interp.,
  coherente con M008).

## 6. Riesgos principales
- **Contraparte:**
  - en los brokers OTC la plataforma es la contraparte: lo consta en IQ Option [T], en los demás [S];
  - en Binance el ratio lo fija Binance [T]; en Bybit Odds intervienen creadores de mercado [T]; en ambos,
    quién es la contraparte no consta [N];
  - IQ Option puede corregir o anular operaciones [T];
  - Deriv aplica un «bias in our favour» y su decisión es final [T];
  - en Polymarket hay riesgo de oráculo y de custodia en USDC (interp.).
- **Regulatorio:**
  - sin autorización de la CMF, no hay protección;
  - una plataforma puede cerrar o bloquear la cuenta;
  - mercados de predicción: riesgo de que se califiquen como apuesta;
  - tributación no estudiada.
- **Asimetría de pago:**
  - con pago fijo de 0,80 el equilibrio es del 55,56 %, y de un 80 % de pago a un 70 % el equilibrio sube 3,3
    pp;
  - el empate perdedor (IQ Option digital, Bybit Odds) lo eleva más;
  - con precio de mercado, pagar 0,55 en vez de 0,50 cuesta ~5 pp de equilibrio;
  - ASIC: un 80 % de los minoristas pierde [S].
- **Referencia y reglas cambiantes:**
  - índices, TWAP y medias difieren de Binance spot;
  - OKX cambió dos veces su ventana de liquidación en 2026 [T].
- **Operativo:**
  - solo hay Android;
  - lo que es solo app no puede automatizarse legítimamente;
  - VPN o VPS pueden ser causa de cierre (IQ Option) o estar prohibidas (Polymarket) [T].
- **Clones:** la CMF alertó de un clon de OKX (2026-08-04) [T]; la FCA, de dominios imitadores [S].

## 7. Qué tendría que comprobar el usuario (ORACLE no puede)
- En el buscador de entidades de la CMF: cualquier plataforma, antes de nada.
- En su app de Binance: si Event Contracts aparece para Chile y qué ratio muestra. Requiere su cuenta.
- En OKX: la elegibilidad de Event Contracts para residentes en Chile.
- En todos los casos: asesoría legal y tributaria antes de usar dinero.

## 8. Sin verificar o con acceso bloqueado
- **Kalshi:** el Member Agreement y la página de reglas de KXBTC15M devolvieron 429. La lista de
  restringidos y el empate quedan en [S]/[N].
- **Bybit:** el centro de ayuda devolvió 503. Odds queda en [S].
- **Brokers OTC:** términos de Quotex (403), Olymp Trade (DNS), Binomo y ExpertOption (JavaScript).
- **I-SCAN de IOSCO:** 403.
- **RPSF de la CMF:** la tabla no se pudo leer entera; inscripciones en [S].
- **Términos de Binance** (JavaScript): sin leer.
  - Términos de Event Contracts: sin leer.
  - Elegibilidad de Chile y ratio típico: [N].
- **OKX:** comisión taker, demo de Event Contracts y elegibilidad exacta de Chile: [N]. Gate: términos,
  API y regiones: [N].
- **Polymarket:** historial de precios: [N].
- **Chile:** calificación jurídica de los mercados de predicción y de las binarias offshore para el
  cliente: requiere un abogado.

## Fuentes (consultadas el 2026-12-07)

### Chile
- [Ley 21.521, Diario Oficial (PDF)](https://www.diariooficial.interior.gob.cl/publicaciones/2023/01/04/43442/01/2246446.pdf)
- [CMF: balance del periodo transitorio de la Ley Fintec (04-02-2025)](https://www.cmfchile.cl/portal/prensa/625/w4-article-90522.html)
- [CMF: Registro de Prestadores de Servicios Financieros](https://www.cmfchile.cl/educa/621/w3-propertyvalue-46339.html)
- [CMF: alertas y advertencias](http://www.cmfchile.cl/portal/principal/623/w4-propertyvalue-48784.html)
- [CMF: Omegapro, Binance y Swedencap (06-08-2021)](http://www.cmfchile.cl/portal/prensa/625/w4-article-49167.html)
- [CMF: comunicado del 07-10-2026](https://www.cmfchile.cl/portal/prensa/625/w4-article-114061.html)
- [El Desconcierto: Subtel y la ley de apuestas](https://eldesconcierto.cl/tendencias/subtel-bloquea-sitios-apuestas-y-chile-sigue-ley-n5464241)
- [24horas: los 42 sitios bloqueados](https://www.24horas.cl/betano-coolbet-y-jugabet-en-la-lista-estas-son-las-42-casas-de-apuesta-casino)
- [DF: Capitaria ante la CMF](https://www.df.cl/mercados/bolsa-monedas/capitaria-espera-ingresar-al-perimetro-de-la-cmf-como-intermediario-y)

### Otros reguladores
- [RBI: Alert List](https://rbi.org.in/Scripts/Bs_viewcontent.aspx?Id=4235)
- [FCA: PocketOption](https://www.fca.org.uk/news/warnings/pocketoption)
- [Banco de Rusia: IQ Option](https://www.cbr.ru/eng/inside/warning-list/detail/?id=2851)
- [Finanstilsynet / CMVM: Quotex](https://www.finanstilsynet.no/en/investor-alerts/2023/quotex-maxbit-lcc-and-quotex-awesomo-ltd/)
- [ASIC 22-243MR](https://asic.gov.au/about-asic/news-centre/find-a-media-release/2022-releases/22-243mr-asic-s-binary-options-ban-extended-until-2031/)

### Binance
- [FAQ de Event Contracts](https://www.binance.com/en/support/faq/172247f1c4b8401ab106fb63900f3825)
- [FAQ del Price Index](https://www.binance.com/en/support/faq/what-are-mark-price-and-price-index-in-usd%E2%93%A2-margined-futures-360033525071)
- [Blog sobre bots no autorizados](https://www.binance.com/cs/blog/security/5461902802472279002)

### OKX
- [Learn: Event Contracts](https://www.okx.com/learn/okx-event-contracts)
- [FAQ de Event Contracts](https://www.okx.com/en-sg/help/event-contracts-faq)
- [Actualización de mayo](https://www.okx.com/help/okx-event-contract-may-product-update)
- [Registro de cambios de la API](https://www.okx.com/docs-v5/log_en)
- [Términos de servicio](https://okx.com/help/terms-of-service)
- [Series de Event Contracts (JSON público)](https://www.okx.com/api/v5/public/event-contract/series)
- [Mercados BTC-UPDOWN-15MIN (JSON público)](https://www.okx.com/api/v5/public/event-contract/markets?seriesId=BTC-UPDOWN-15MIN)
- [Componentes del índice BTC-USDT (JSON público)](https://www.okx.com/api/v5/market/index-components?index=BTC-USDT)
- Aviso de comisiones [S]: espejo no oficial, no se enlaza.

### Polymarket
- [Términos de uso](https://polymarket.com/tos)
- [Geobloqueo](https://docs.polymarket.com/api-reference/geoblock)
- [Comisiones](https://docs.polymarket.com/trading/fees)
- [Canal de mercado del CLOB](https://docs.polymarket.com/market-data/websocket/market-channel)
- [Datos en vivo (PolyBolt)](https://docs.polymarket.com/api-reference/live-data/overview)
- [Gamma: BTC 15 min](https://gamma-api.polymarket.com/events?slug=btc-updown-15m-1796558400)
- [Gamma: ETH 15 min](https://gamma-api.polymarket.com/events?slug=eth-updown-15m-1796558400)
- [Gamma: BTC 1 h](https://gamma-api.polymarket.com/events?slug=bitcoin-up-or-down-december-6-7am-et)
- [Gamma: ETH 1 h](https://gamma-api.polymarket.com/events?slug=ethereum-up-or-down-december-6-7am-et)

### Kalshi
- [Acceso internacional](https://help.kalshi.com/en/articles/14026044-can-i-trade-on-kalshi-from-outside-the-united-states)
- [Mercados cripto](https://help.kalshi.com/markets/popular-markets/crypto-markets)
- [Developer Agreement v1.1](https://kalshi-public-docs.s3.amazonaws.com/Kalshi-Developer-Agreement.pdf)
- [Datos de mercado públicos](https://docs.kalshi.com/getting_started/quick_start_market_data)
- [Datawallet: países restringidos](https://www.datawallet.com/crypto/kalshi-restricted-countries) [S]

### Gate, Bybit y Crypto.com
- [Gate: anuncio](https://www.gate.com/announcements/article/100686)
- [Gate: guía funcional](https://www.gate.com/help/event-contracts/functional-guidelines/100581)
- [Bybit Odds: nota de prensa](https://chainwire.org/2026/09/16/bybit-launches-bybit-odds-giving-traders-a-simpler-way-to-trade-crypto-price-views/)
- [Crypto.com Prediction](https://crypto.com/ae/prediction)
- [Crypto.com: restricciones geográficas de derivados](https://help.crypto.com/en/articles/4894470-derivatives-trading-geo-restrictions)

### Deriv
- [Términos de trading](https://deriv.com/terms-and-conditions/trading-terms)
- [Términos de la API](https://deriv.com/terms-and-conditions/api-users)
- [Página de Bitcoin](https://deriv.com/cryptocurrencies/btc)
- [Entidades reguladas](https://deriv.com/regulatory)
- [llms.txt de la documentación](https://developers.deriv.com/llms.txt)

### IQ Option
- [Condiciones generales (PDF)](https://static.cdnroute.io/files/storage/public/cc/i5/g32cpif6r6n5vlrg.pdf)
- [Blog: «Is IQ Option legit»](https://blog.iqoption.com/en/is-iq-option-legit-5-criteria-for-evaluating-trustworthiness)
- [Blog: guía de cripto](https://blog.iqoption.com/en/a-complete-guide-to-cryptocurrency-trading-on-iq-option/)
- [Blog: opciones digitales](https://blog.iqoption.com/es/how-to-trade-digital-options-an-advanced-version-of-binary-options/)

### Secundarias
- [DayTrading.com: Pocket Option](https://www.daytrading.com/pocket-option-vs-capex)
- [DayTrading.com: Binomo](https://www.daytrading.com/binomo)
- [Tradersunion: OTC de Quotex](https://tradersunion.com/brokers/binary/view/quotex/otc-market/)
- [Rankia: opciones binarias en Chile](https://www.rankia.cl/blog/analisis-ipsa/6430194-que-son-opciones-binarias)

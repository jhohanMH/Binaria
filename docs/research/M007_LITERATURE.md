# Misión 007 — Evidencia publicada para las familias multiactivo y tres hipótesis adicionales (Agente 1)

**Fecha:** 2026-12-06. **Autor:** agente 1 (literatura).

**Alcance (encargo reducido por el coordinador):**
1. evidencia para las 10 familias de `src/oracle/futures/multi_families.py`;
2. como máximo 3 hipótesis adicionales, no redundantes e implementables con velas de 1 h (más
   volumen tomador), funding y prima;
3. derechos de datos, en `docs/research/M007_DATA_RIGHTS_UPDATE.md`.

**Nivel de verificación de cada cita:**
- **[T]** texto leído, completo o en las secciones citadas;
- **[R]** resumen oficial leído (editorial, arXiv, RePEc o repositorio);
- **[S]** solo fuente secundaria (extracto del buscador, nota de prensa o informe del sector). Úsese
  con cautela.

SSRN, Wiley, ScienceDirect, Springer e INFORMS bloquearon la descarga automática (403 o
redirección). Por eso varias cifras recientes son [S]. Ninguna cifra de este documento es de ORACLE
salvo que se diga.

## 0. Resumen

| Familia | Apoyo bruto | Evidencia neta de costes | Decaimiento | Prior para ORACLE |
|---|---|---|---|---|
| M7_XS_MOM | fuerte, 1-4 semanas (2014-2025) | ≈ 0 neto en perpetuos de Binance 2020-2026 [S] | sí; frágil según la muestra | medio-bajo |
| M7_XS_REV | fuerte en monedas pequeñas e ilíquidas | negativa para quien toma liquidez | — | bajo |
| M7_XS_CARRY | moderado: el basis es la mejor señal transversal | sin prueba directa solo con perpetuos | fuerte desde 2024 | medio |
| M7_XS_PREMIUM | moderado (mismo mecanismo que el carry) | — | los desvíos se reducen | medio-bajo (redundante con el carry) |
| M7_TS_TREND | fuerte-moderado | positiva solo en la versión largo/fuera (10 pb) | posible | medio (la pata corta resta) |
| M7_XS_LOWVOL | contradictorio | negativa en perpetuos por el funding [S] | — | bajo |
| M7_XS_RESREV | débil en cripto | no sobrevive en alta frecuencia | sí | bajo |
| M7_XS_TAKER | débil (6 contratos) | lo predecible es < 1/10 de la comisión | — | bajo |
| M7_XS_VOLSHOCK | mixto; ≈ 0 si se puede vender en corto | sin prueba neta | — | bajo |
| M7_FUND_TS | débil: lo agregado no implica lo de cada activo | H-018 de ORACLE falló | funding anclado a la tasa base | bajo |

**Hipótesis adicionales (§3):**
- **M7-A1:** rupturas de Donchian con conjunto de horizontes, largo/fuera.
- **M7-A2:** momentum transversal con gestión de volatilidad.
- **M7-A3:** cesta larga condicionada por el carry agregado.

## 1. Evidencia por familia

### 1.1 M7_XS_MOM — momentum transversal (L = 72-672 h; q = 20 % o 1/3; R = 24 o 168 h)
**Mecanismo:** infrarreacción y persecución de tendencias por minoristas. En cripto el horizonte es
corto, de 1 a 4 semanas.

| Estudio | Muestra | Formación / mantenimiento | Resultado | ¿Costes? |
|---|---|---|---|---|
| Liu, Tsyvinski y Wu (2022), JF [S] | monedas, 2014-2018 | 1-4 semanas / 1 semana | en monedas grandes, 4,2 %/semana (significativo); en pequeñas, 0,6 % (n. s.) | no |
| Borri, Liu, Tsyvinski y Wu (2025-26), arXiv v4 [T] | CoinGecko (> 1 M$), 2014…2025-09; quintiles ponderados por capitalización | 2 semanas / 1 semana | 5−1 = 2,6 %/semana (2,1 % desde 2020), significativo; 12 y 24 semanas, n. s. | no |
| Arefev (2026), SSRN, 8 págs., sin revisión [S] | perpetuos USDⓈ-M de Binance operables, 2020-2026 | J = K = 1 y J = K = 2 semanas | bruto ≈ 0,57 %/semana frente a costes ≈ 0,40 pp/semana: neto indistinguible de cero; con J = K = 2 el signo depende de la fase de rebalanceo | sí |
| Grobys et al. (2025), FMPM; Grobys, Sandretto y Äijö (2026), FRL [S] | 30 grandes; monedas que siguieron en el top 100, 2017-2024 | semanal | caídas severas; 0,90 %/semana (n. s.); sin momentum en las supervivientes; dependiente de la muestra | no |

- **Otros:**
  - Dobrynskaya (2023), JAI [S]: momentum hasta 2-4 semanas y reversión desde ≈ 1 mes
    (≈ 2.000 monedas, 2014-2020).
  - Castellanos Macias (SSRN, sin revisión) [S]: momentum neutral al mercado con Sharpe neto 0,54
    con costes minoristas, por debajo del mínimo que el propio autor fijó.
- **Decaimiento y fallos:** el efecto es menor desde 2020 y el neto ≈ 0 en perpetuos; hay caídas en
  los rebotes y depende de qué monedas entran.
  - Señal de fragilidad: la réplica corregida del factor de tendencia CTREND (Wang y Pang, 2026,
    arXiv [R]) cae de 4,07 a 0,05 %/semana en bruto y queda negativa en neto.
- **Para la rejilla:** L = 336 h (2 semanas) es la variante con más apoyo. L = 72 h con R = 24 h
  multiplica el coste sin respaldo.

### 1.2 M7_XS_REV — reversión transversal (L = 24 o 72 h)
**Mecanismo:** prima por proveer liquidez (riesgo de inventario y de selección adversa). La cobra
quien pone órdenes límite, no quien toma liquidez.

| Estudio | Muestra | Horizonte | Resultado | ¿Costes? |
|---|---|---|---|---|
| Zaremba et al. (2021), IRFA [S] | > 3.600 monedas, diario | 1 día | las perdedoras del día baten a las ganadoras, **pero las más grandes y líquidas muestran momentum diario** | no consta |
| Bianchi, Babiak y Dickerson (2022), Riksbank WP 413 [T] | pares en USD de varios exchanges, 2017-03…2022-03 | 1 día | pesos iguales: 2,2 %/día bruto; por capitalización: 0,6 %/día; concentrada en baja actividad; por capitalización con volumen alto: −0,18 %/día (n. s.) | lineales de 30/40 pb (largo/corto); «robusto» |
| Kozlowski, Puleo y Zhou (2021), AEL [S] | 200 monedas, 2015-2019 | día, semana o mes | reversión significativa, mayor en las pequeñas e ilíquidas | no consta |
| Kitron y Wengrowicz (2026), arXiv [R] | 183 pares de Binance desde 2021 | 15 min | reversión en ≈ 90 % de los pares; ventaja bruta ≈ 1,3 pb, menor que 5 pb de ida y vuelta | sí: no sobrevive |

- **Para ORACLE:** el universo son los 30 más líquidos y se paga como tomador. Lo esperable es un neto
  ≤ 0, o incluso momentum en los mayores.

### 1.3 M7_XS_CARRY — carry de funding (H = 24, 72 o 168 h; largo en funding bajo)
**Mecanismo:** demanda apalancada de los largos y capital de arbitraje escaso; el funding alto paga
a los cortos. La versión de ORACLE, solo con perpetuos, es una apuesta transversal **sin cobertura
de contado**.

| Estudio | Muestra | Resultado | ¿Costes? |
|---|---|---|---|
| Chi, Hao, Hu y Ran (2023), JFM [R] | 13 monedas mayores con futuros en OKEx, 2017-11…2021-03 | basis, momentum y basis-momentum significativos; **el basis es la señal transversal más fuerte**; lo diario ≫ lo semanal; lo mensual, n. s. | el documento de trabajo dice que lo diario sobrevive a los costes [S] |
| Schmeling, Schrimpf y Todorov (2023, rev. 2025), BIS WP 1087 / Management Science [R] | BTC y ETH | carry de hasta 60 % anual, > 10 % de media; el carry alto predice caídas | no aplica |
| Christin, Routledge, Soska y Zetlin-Jones (2022) [T] | Binance, 18 monedas, 2020-08-11…2022-06-20 | contado largo + perpetuo corto: Sharpe anual 7-10 dentro de muestra (BTC: 12,8 y 7,0) | **no**: abstrae costes, margen y apalancamiento |
| C. Liu (2026-11-21), SSRN [S] | 30 perpetuos más líquidos de Binance, 2020-2026 | **no hay evidencia de que los contratos con funding más negativo rindan peor en precio**; simula la liquidación aislada cada hora | incluye funding |

- **Decaimiento:**
  - Borri et al. [T], con BTC en Binance (2020-08…2025-05): Sharpe del carry 6,45 en todo el
    periodo, 4,06 desde 2024 y negativo en 2025.
  - Informes de BitMEX (2025 T2 y T3) [S, sector]: el funding quedó anclado en ≈ 0,01 %/8 h, y
    Ethena y el capital de arbitraje lo comprimen.
- **Para ORACLE:** el funding cobrado es modesto frente al riesgo de precio. La clave es que el
  precio no lo compense, y C. Liu sugiere que no lo hace. Con H = 168 h la rotación es baja.

### 1.4 M7_XS_PREMIUM — prima perpetuo/índice (H = 8, 24 o 72 h)
**Mecanismo:** convergencia del perpetuo a su índice. La prima de hoy es la entrada del funding
siguiente, así que es casi el mismo mecanismo que §1.3.

- **He, Manela, Ross y von Wachter** (arXiv 2212.06888, v7 de 2026-09-17) [R]:
  - cotas de no arbitraje con costes;
  - los desvíos de los perpetuos son mayores que en divisas, se mueven juntos entre monedas y **se
    reducen con el tiempo**;
  - la estrategia de arbitraje implícita da Sharpe alto;
  - según un extracto [S], en el rendimiento total domina la convergencia del precio, y el funding
    pesa poco y cada vez menos.
- **Chi et al. (2023)** [R]: el basis es el mejor predictor transversal (§1.3).
- **Gornall, Rinaldi y Xiao** (2025, preliminar, AEA 2026) [T, resumen e introducción]: los
  perpetuos reducen las dislocaciones extremas frente a los futuros trimestrales; el capital de
  arbitraje está restringido.
- **Para ORACLE:**
  - la fórmula de Binance (interés de 0,01 %/8 h con banda) deja muchas primas cerca de cero y
    produce empates, que el código ya reparte;
  - en la multiplicidad conviene leer carry y prima como **un solo mecanismo**.

### 1.5 M7_TS_TREND — tendencia por activo con pesos 1/vol (L = 168-1344 h; neutral 0 o 1)

| Estudio | Muestra | Resultado | ¿Costes? |
|---|---|---|---|
| Liu y Tsyvinski (2021), RFS [S] | BTC, ETH y XRP | fuerte momentum de serie temporal a horizontes semanales; la atención predice rendimientos | no |
| Han, Kang y Ryu (documento de trabajo; datos 2013-12…2023-08) [S] | cripto; ventana y mantenimiento de 1 a 56 días | con costes y precios intermedios, muchas carteras se liquidan; **TSMOM fuerte, momentum transversal débil; el TSMOM se concentra en mercados alcistas** | sí |
| Zarattini, Pagani y Barbon (2025), SFI RP 25-80 [R/S] | 20 monedas más líquidas, sin sesgo de supervivencia, 2015…2025-03 | conjunto de canales de Donchian **solo largo** con volatilidad objetivo: Sharpe neto > 1,5; CAGR neto 18 %; alfa de 10,8-11 % frente a BTC | 0,10 % por operación |
| Moskowitz, Ooi y Pedersen (2012), JFE [R] | 58 futuros (sin cripto) | persistencia a 1-12 meses | referencia |

- **Decaimiento y fallos:**
  - Arefev (2026, SSRN) titula su nota sobre TSMOM 2016-2023 como una ventaja publicada «que ha
    envejecido» [S, solo el título];
  - en M006, TSMOM, Donchian y H-023 fallaron en ETH y BTC;
  - según Han et al., la pata corta resta.
- **Para la rejilla:**
  - `neutral = 1` elimina la beta, pero convierte la familia en un momentum transversal por signo;
  - `neutral = 0` está siempre invertida al 100 %, en largo o en corto, porque `ts_weights` reparte
    el bruto entre las señales activas;
  - ninguna corresponde a la versión largo/fuera que tiene apoyo neto. De ahí M7-A1.

### 1.6 M7_XS_LOWVOL — baja volatilidad (H = 168 o 720 h; R = 168 h)

| Estudio | Muestra | Resultado | ¿Costes? |
|---|---|---|---|
| Burggraf y Rudolf (2021), FRL [S] | ≈ 1.000 monedas, 2013-2019 | la estrategia de baja volatilidad **pierde**: las volátiles rinden más | no |
| Kaya y Mostowfi (2022), FRL [T] | 35 monedas líquidas, 2017-01…2021-06 | baja volatilidad concentrada, con ventana y mantenimiento de 6-12 meses: excesos significativos, tanto solo largo como largo/corto | sí |
| Borri et al. (2025-26) [T] | CoinGecko, 2014-2025 | VOL (24 semanas) y beta: n. s. en todo el periodo y desde 2020 | no |
| C. Liu (2026-11), SSRN [S] | 30 perpetuos de Binance, 2020-2026 | el funding cuesta 0,24-0,32 pp/semana (t ≈ −4), casi todo en la pata corta; con liquidación aislada a 1× la prima deja de ser significativa | funding y liquidación |

- **Otro:** Leong, Kwok et al. (2023), JEF [S, nota de prensa]. Con más de 4.000 monedas
  (2015-2022), las de menor riesgo idiosincrático rinden más, pero explotarlo exige apalancamiento.
- **Para ORACLE:**
  - la evidencia es contradictoria y en perpetuos la penaliza el funding;
  - las ventanas de la familia (1 semana o 1 mes) son mucho más cortas que las de Kaya y Mostowfi
    (6-12 meses).

### 1.7 M7_XS_RESREV — reversión residual frente al mercado (beta de 30 días; H = 24 o 72 h)
- **Da, Liu y Schaumburg** (2014), Management Science [S], en acciones: la reversión viene del
  componente residual («no fundamental») del rendimiento.
- **Fischer, Krauss y Deinert** (2019), JRFM [S]:
  - 40 monedas en velas de 1 minuto; un bosque aleatorio elige el top 3 en largo y el último 3 en
    corto, con horizonte de 120 minutos;
  - 7,1 pb/día **tras 15 pb por media vuelta**, fuera de muestra entre 2018-06-18 y 2018-09-17,
    con límites de volumen.
- **Tadi y Kortchemski** (2021), SEF [S]: pares cointegrados en BitMEX; superan a comprar y
  mantener al simular con mejores precios de compra y venta.
- **Jung** (2025), SSRN, sin revisión [S]: carteras propias por PCA con residuo Ornstein-Uhlenbeck;
  en walk-forward, «puede no ser robusto».
- **Decaimiento:** la evidencia positiva es intradía y de 2018; la reciente es negativa o marginal.

### 1.8 M7_XS_TAKER — presión tomadora (H = 24 o 168 h; dir ±1)
- **Kim y Hansen** (2026), arXiv 2607.09426 v2 [T parcial]:
  - muestra: perpetuos de BTC, ETH, XRP, SOL, DOGE y ADA, 2021-01…2024-10;
  - el desequilibrio de órdenes al abrir cada cuarto de hora predice rendimientos negativos en los
    primeros 30 minutos y **positivos a 4-12 h**;
  - magnitud: ≈ 5-6 pb del flujo retardado y hasta 16,9 pb a 12 h del componente público;
  - el componente predecible medio (≈ 0,5 pb) es ≈ 1/10 de la comisión taker; no presentan
    estrategia neta;
  - el patrón no se debe a las horas de liquidación del funding.
- **Kitron y Wengrowicz** (2026) [R]: a 15 minutos, la reversión se concentra tras los movimientos
  impulsados por tomadores. El flujo medido no aporta fuera de muestra más allá de la secuencia de
  signos.
- **Para ORACLE:**
  - el signo a 24 h es ambiguo, y la familia prueba los dos (más multiplicidad);
  - M006 ya falló con el flujo tomador en ETH y BTC.

### 1.9 M7_XS_VOLSHOCK — choque de volumen por signo del movimiento (dir ±1)
- **Garfinkel, Hsiao y Hu** (2025), Financial Management [T parcial]:
  - pares de contado de Binance, 2018-08…2021-12, frecuencia diaria;
  - el volumen anormal (desacuerdo) predice rendimientos **menores** solo mientras no se puede
    vender en corto;
  - el efecto desaparece al activarse el margen;
  - en lo leído no se evalúan costes.
- **Bianchi, Babiak y Dickerson** (2022) [T]: la reversión se concentra en volumen bajo; con volumen
  alto no hay reversión en la cartera por capitalización.
- **Liu y Tsyvinski** (2021) [S]: la atención predice positivamente. Una desviación más de búsquedas
  en Google se asocia a +1,84 % en BTC la semana siguiente.
- **Llorente, Michaely, Saar y Wang** (2002), RFS [S]: el volumen especulativo continúa y el de
  cobertura revierte.
- **Para ORACLE:**
  - en perpetuos se puede vender en corto, así que el canal del desacuerdo predice ≈ 0;
  - la señal implementada (log del cociente de volumen 24 h/720 h por el signo del rendimiento de
    24 h) con `dir = +1` es la coherente con Llorente y con Bianchi: continúan los movimientos con
    volumen alto y revierten los de volumen bajo;
  - `dir = −1` no tiene apoyo teórico propio.

### 1.10 M7_FUND_TS — H-018 generalizada (z del funding frente a 90 días, contraria)
- **Schmeling et al.** [R]: el carry **agregado** alto predice caídas. Es un resultado de mercado,
  no de cada activo.
- **K33 Research**, vía The Block (2024) [S, analista]: en BTC desde 2018, tras un funding medio de
  30 días negativo, el rendimiento a 90 días fue de 79 % de media (mediana 55 %). Muestra pequeña.
- **C. Liu** (2026) [S]: no hay evidencia de que los contratos con funding más negativo rindan peor.
- **ORACLE M006:** H-018 pasó DEV (+70,8 pb en ETH) y falló la selección (−36,3 pb).
- **Observación de implementación:**
  - cuando el funding se queda en la tasa base durante semanas (BitMEX T3-2025 [S]),
    `roll_std(x, 2160)` puede ser ≈ 0, y el z explota o da ±inf;
  - sugerencia para el director, que es quien edita ese archivo: un suelo para la desviación (p. ej.
    1e-5 por 8 h) o exigir una varianza mínima.

## 2. Costes: la vara de ORACLE frente a la literatura
- **Coste en ORACLE:** ≈ 6 pb por unidad negociada (5 de comisión taker y 1 de deslizamiento).
- **Arrastre anual** ≈ 6 pb × Σ|Δw| por rebalanceo × número de rebalanceos al año. Ejemplos con
  rotaciones supuestas, no medidas:

| R | Σ\|Δw\| por rebalanceo | Arrastre anual |
|---|---|---|
| 8 h | 1,0 | ≈ 66 % |
| 24 h | 0,5 | ≈ 11 % |
| 72 h | 0,6 | ≈ 4,4 % |
| 168 h | 0,8 | ≈ 2,5 % |

- **Supuestos de la literatura:** Arefev, ≈ 0,40 pp/semana; Zarattini, 10 pb; Fischer, 15 pb por
  media vuelta; Bianchi, 30/40 pb.
- La mayoría de los estudios de momentum, reversión y baja volatilidad son **brutos**.

## 3. Hipótesis adicionales (como máximo 3, no redundantes)
**Notación:**
- `c`: cierre horario. `d`: vela de decisión, la que cierra a una hora múltiplo de R (UTC).
- Solo se usan datos hasta el cierre de `d`. Ejecución, costes y funding reales, como en el resto de
  familias.
- Elegibilidad como en `_elig`: ≥ 30 días cotizando.
- La rejilla de cada hipótesis es el producto cartesiano de `grid` por `rebalance_hours`, como en
  `MFamily.variants()`.

### M7-A1 — M7_TS_BREAKOUT_ENS: rupturas de Donchian con conjunto de horizontes, largo/fuera
- **Mecanismo:** las tendencias persisten, y en cripto la pata corta resta (Han et al.). El conjunto
  de horizontes evita elegir un parámetro, siguiendo la lección de M006 sobre los picos aislados.
- **Apoyo:**
  - Zarattini, Pagani y Barbon (2025) [R/S], neto de 10 pb;
  - Han, Kang y Ryu [S];
  - Liu y Tsyvinski (2021) [S];
  - Grobys, Ahmed y Sapkota (2020), FRL [S]: reglas de medias móviles con 8,76 % anual de exceso sin
    BTC;
  - Moskowitz, Ooi y Pedersen (2012) [R].
- **Por qué no es redundante con M7_TS_TREND:**
  - solo opera en largo o se queda fuera;
  - entra por ruptura y sale por un stop dinámico con estado, no por el signo de un rendimiento;
  - promedia horizontes dentro de cada variante;
  - el bruto es < 1 cuando hay pocas tendencias, y el resto queda sin invertir.
- **Señal exacta:**
  - **Cierre diario:** P_{i,τ} = `c` de la vela que cierra a las 00:00 UTC del día τ.
  - **Canal**, para cada n ∈ 𝒩 (en días):
    - Hi^n_{i,τ} = max_{k=1..n} P_{i,τ−k};
    - Mid^n_{i,τ} = (max_{k=0..n−1} P_{i,τ−k} + min_{k=0..n−1} P_{i,τ−k}) / 2.
  - **Estado** s^n ∈ {0, 1} y stop S^n:
    - si s^n_{τ−1} = 0: s^n_τ = 1 si P_τ > Hi^n_τ, y entonces S^n_τ = Mid^n_τ; si no, s^n_τ = 0;
    - si s^n_{τ−1} = 1: s^n_τ = 0 si P_τ < S^n_{τ−1}; si no, s^n_τ = 1 y
      S^n_τ = max(S^n_{τ−1}, Mid^n_τ).
  - **Conjunto:** E_{i,τ} = media_{n∈𝒩} s^n_{i,τ} ∈ [0, 1]. Si a un activo le falta historia para
    algún n, la media es solo sobre los n disponibles.
  - El estado se calcula cada día; los pesos se aplican solo en las decisiones `d`.
- **Cartera:**
  - w_{i,d} = E_{i,d} · (1/σ_{i,d}) / Σ_{j elegibles}(1/σ_{j,d}), con σ = `vol(mp, 720)`;
  - Σ w ≤ 1, **sin renormalizar entre las señales activas**: si nada está en tendencia, la cartera
    se queda fuera.
- **Rejilla (6 variantes):**
  - `set`: 1 = {5, 10, 20, 40}; 2 = {20, 40, 80, 160}; 3 = {5, 10, 20, 40, 80, 160} días;
  - R ∈ {24, 72} h.
- **Signo esperado:**
  - principal: PnL neto medio > 0;
  - secundario: menor caída máxima que B_MARKET_LONG.
- **Rotación esperada:** baja. Σ|Δw| ≈ 3-8 % del capital al día; arrastre ≈ 0,7-1,8 % al año.
- **Riesgos:**
  - beta de mercado (es solo largo);
  - funding que pagan los largos en mercados alcistas;
  - el lateral de 2023;
  - alta correlación entre monedas, que deja poca amplitud efectiva;
  - huecos de precio entre decisiones (no hay stops dentro de la vela);
  - la evidencia externa incluye 2015-2021 y mercado de contado.

### M7-A2 — M7_XS_MOM_VOLMAN: momentum transversal con gestión de volatilidad
- **Mecanismo:** el riesgo del momentum es predecible. Reducir la exposición cuando su volatilidad
  reciente es alta evita parte de las caídas por rebote.
- **Apoyo:**
  - Barroso y Santa-Clara (2015), JFE [S];
  - Daniel y Moskowitz (2016), JFE [S];
  - Grobys, Kolari, Sandretto, Shahzad y Äijö (2025), FMPM [S]: en cripto, la gestión de
    volatilidad mitiga las caídas del momentum y los interceptos gestionados son significativos al
    5 %, aunque la cola no cambia;
  - Stivers y Sun (2010), JFQA [R]: en acciones, más dispersión precede a menos prima de momentum.
- **Por qué no es redundante:** M7_XS_MOM tiene un bruto fijo de 1×. Aquí la exposición varía en el
  tiempo, y la hipótesis nula es distinta: si escalar por el riesgo propio mejora el resultado.
- **Señal exacta:**
  - **Base:** w^b_d = `xs_weights(ret(L), q=1/3, +1)`.
  - **Rendimiento sombra diario**, sin costes y solo con decisiones pasadas:
    R^b_τ = Σ_i w^b_{d(τ),i} · r_{i,τ}.
  - **Volatilidad:** σ̂_d = desviación típica de los últimos W días de R^b × √365.
  - **Capa de volatilidad:** λ_d = min(1, σ*_d / σ̂_d), donde σ*_d es la mediana expansiva de σ̂
    hasta d−1, con al menos 90 días de historia; antes de eso, λ = 1.
  - **Capa de dispersión:** D_d = desviación transversal de `ret(168)` en d; G_d = 1 si D_d ≤ la
    mediana expansiva de D hasta d−1, y 0 si no.
- **Cartera:** w_d = λ_d · w^b_d, o G_d · w^b_d en la capa de dispersión. El bruto es ≤ 1.
- **Rejilla (6 variantes):**
  - L ∈ {168, 336} h;
  - capa ∈ {volatilidad con W = 30 días, volatilidad con W = 90 días, dispersión};
  - R = 168 h.
  - La base sin capa ya está en M7_XS_MOM (mismo L, q = 1/3 y R = 168), así que la comparación es
    directa.
- **Signo esperado:** PnL neto medio > 0, y mejor Sharpe y menor caída máxima que la base
  emparejada.
- **Rotación esperada:** la de la base (Σ|Δw| ≈ 0,5-1,0 por semana) por λ, más los cambios de λ.
  Arrastre ≈ 1,5-3 % al año.
- **Riesgos:**
  - si la base no tiene prima (Arefev), escalar no la crea;
  - λ llega tarde al primer día de un choque;
  - hay pocos episodios de caída en 2022-2025, así que la potencia es baja;
  - el efecto de la dispersión no está verificado en cripto, y su signo podría ser otro.

### M7-A3 — M7_MKT_CARRY_GATE: cesta larga condicionada por el carry agregado
- **Mecanismo:** un carry agregado alto refleja largos apalancados que persiguen la tendencia y poco
  capital de arbitraje, y precede a caídas (Schmeling et al.).
- **Apoyo:**
  - Schmeling, Schrimpf y Todorov (2023, rev. 2025) [R];
  - He et al. [R]: los desvíos se mueven juntos entre monedas;
  - Christin et al. (2022) [T]: el volumen de derivados lo impulsa el lado largo.
- **Por qué no es redundante:**
  - M7_FUND_TS usa el z de cada activo frente a su propia historia, en largo o en corto;
  - M7_XS_CARRY ordena los activos entre sí;
  - A3 usa el carry **agregado** para decidir la exposición de la cesta de referencia
    (B_MARKET_LONG).
- **Señal exacta:**
  - **Carry anualizado de cada activo:** c_{i,d} = `funding_sum(mp, H)`_{i,d} × 8760 / H. Es
    positivo cuando pagan los largos.
  - **Carry agregado:** K_d = mediana transversal de c_{i,d} entre los activos elegibles.
  - **Umbral θ_d**, en una de dos formas:
    - `gate` = 1: fijo en 0,25 (25 % anual, ≈ 2,3 veces la tasa base de 0,01 %/8 h);
    - `gate` = 2: cuantil 0,8 expansivo de K hasta d−1, con al menos 90 días de historia.
  - **Exposición:** λ_d = 1 si K_d < θ_d; si no, λ_d = `low`.
- **Cartera:** w_{i,d} = λ_d / M_d, con pesos iguales sobre los M_d activos elegibles, como en
  B_MARKET_LONG.
- **Rejilla (8 variantes):** H ∈ {72, 168} h × `gate` ∈ {1, 2} × `low` ∈ {0; 0,5}, con R = 24 h.
- **Signo esperado:**
  - el rendimiento de la cesta tras un K alto es menor que tras un K normal;
  - prueba principal propuesta: la media diaria de (cesta condicionada − cesta sin condicionar) es
    > 0. Se informa también la media absoluta.
- **Rotación esperada:** baja. Pocos cambios de régimen al año, más la deriva de los pesos iguales
  (≈ 3 % al día). Arrastre < 1-2 % al año.
- **Riesgos:**
  - caídas exógenas sin carry alto, como el colapso de un emisor;
  - desde 2024 el funding está anclado a la tasa base, así que el filtro casi no se activará en
    selección y la potencia será baja;
  - coste de oportunidad en las subidas fuertes con funding alto;
  - beta de mercado.

## 4. No verificado
- **Textos completos** en SSRN, Wiley, Springer, ScienceDirect e INFORMS (Arefev, C. Liu,
  Castellanos Macias, Grobys et al., Chi et al., Zarattini et al. y la versión publicada de
  Schmeling et al.). Sus cifras son [S] o [R].
- **Han, Kang y Ryu:** el estado de publicación y las cifras netas.
- **He et al.:** una cifra sobre el ritmo al que se reducen los desvíos, vista solo en un extracto.
  No se usa.
- **Huecos en la literatura:** no encontré ningún estudio que pruebe en cripto la dispersión como
  filtro del momentum, ni la presión tomadora diaria en sección cruzada.

## 5. Referencias
- Arefev (2026): https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7404139
- Barroso y Santa-Clara (2015), JFE 116(1): https://econpapers.repec.org/RePEc:eee:jfinec:v:116:y:2015:i:1:p:111-120
- Bianchi, Babiak y Dickerson (2022), Riksbank WP 413: https://www.riksbank.se/globalassets/media/rapporter/working-papers/2022/no.-413-trading-volume-and-liquidity-provision-in-cryptocurreny-markets.pdf
- BitMEX, informes de derivados 2025 T2 y T3: https://blog.bitmex.com/2025q2-derivatives-report y https://www.bitmex.com/blog/2025q3-derivatives-report
- Borri, Liu, Tsyvinski y Wu (2025-26): https://arxiv.org/abs/2510.14435
- Burggraf y Rudolf (2021), FRL 40: https://ideas.repec.org/a/eee/finlet/v40y2021ics154461232030667x.html
- Castellanos Macias: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7085378
- Chi, Hao, Hu y Ran (2023), JFM 43(8): https://ideas.repec.org/a/wly/jfutmk/v43y2023i8p1161-1180.html
- Christin, Routledge, Soska y Zetlin-Jones (2022): https://www.andrew.cmu.edu/user/azj/files/CarryTrade.v1.0.pdf
- Da, Liu y Schaumburg (2014), Management Science 60(3): https://econpapers.repec.org/RePEc:inm:ormnsc:v:60:y:2014:i:3:p:658-674
- Daniel y Moskowitz (2016), «Momentum crashes»: https://www.nber.org/papers/w20439
- Dobrynskaya (2023), JAI 26(1): https://publications.hse.ru/en/articles/811744977
- Fieberg et al. (2025), JFQA 60(7), CTREND: https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/trend-factor-for-the-cross-section-of-cryptocurrency-returns/4C1509ACBA33D5DCAF0AC24379148178
- Fischer, Krauss y Deinert (2019), JRFM 12(1): https://www.mdpi.com/1911-8074/12/1/31
- Garfinkel, Hsiao y Hu (2025), Financial Management (doi 10.1111/fima.12491): https://biz.uiowa.edu/faculty/jgarfinkel/pubs/crypto_divop.pdf
- Gornall, Rinaldi y Xiao (2025): https://www.aeaweb.org/conference/2026/program/paper/ByyFEfr4
- Grobys, Ahmed y Sapkota (2020), FRL 32: https://ideas.repec.org/a/eee/finlet/v32y2020ics1544612319308852.html
- Grobys, Kolari, Sandretto, Shahzad y Äijö (2025), FMPM: https://link.springer.com/article/10.1007/s11408-025-00474-9 (repositorio: https://osuva.uwasa.fi/handle/10024/20018)
- Grobys, Sandretto y Äijö (2026), FRL 92: https://osuva.uwasa.fi/handle/11111/20040
- Han, Kang y Ryu: https://acfr.aut.ac.nz/__data/assets/pdf_file/0009/918729/Time_Series_and_Cross_Sectional_Momentum_in_the_Cryptocurrency_Market_with_IA.pdf
- He, Manela, Ross y von Wachter: https://arxiv.org/abs/2212.06888
- K33 Research, vía The Block: https://www.theblock.co/post/315831/perp-signal-bitcoin-bottom-bullish-year-end-k33
- Kaya y Mostowfi (2022), FRL 46: https://digitalcollection.zhaw.ch/bitstream/11475/23853/3/2022_Kaya-Mostowfi_Low-volatility-strategies-cryptocurrencies_frl.pdf
- Kim y Hansen (2026): https://arxiv.org/abs/2607.09426
- Kitron y Wengrowicz (2026): https://arxiv.org/abs/2608.21888
- Kozlowski, Puleo y Zhou (2021), AEL 28(11): https://ideas.repec.org/a/taf/apeclt/v28y2021i11p887-893.html
- Leong, Kwok et al. (2023), JEF, nota de prensa: https://www.sydney.edu.au/news-opinion/news/2023/11/01/huge-crypto-study-finds-high-risk-doesnt-equal-reward.html
- C. Liu (2026): https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7736138
- Liu y Tsyvinski (2021), RFS 34(6): https://www.nber.org/papers/w24877
- Liu, Tsyvinski y Wu (2022), JF 77(2): https://www.nber.org/papers/w25882
- Llorente, Michaely, Saar y Wang (2002), RFS 15(4): https://www.nber.org/papers/w8312
- Moskowitz, Ooi y Pedersen (2012), JFE 104(2): https://econpapers.repec.org/RePEc:eee:jfinec:v:104:y:2012:i:2:p:228-250
- Jung (2025): https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5263475
- Schmeling, Schrimpf y Todorov: https://www.bis.org/publ/work1087.htm y https://pubsonline.informs.org/doi/10.1287/mnsc.2024.05069
- Stivers y Sun (2010), JFQA 45(4): https://ideas.repec.org/a/cup/jfinqa/v45y2010i04p987-1014_00.html
- Tadi y Kortchemski (2021), SEF 38(5): https://arxiv.org/abs/2109.10662
- Wang y Pang (2026), réplica de CTREND: https://arxiv.org/abs/2611.01951
- Zaremba, Bilgin, Long, Mercik y Szczygielski (2021), IRFA 78: https://ideas.repec.org/a/eee/finana/v78y2021ics1057521921002349.html
- Zarattini, Pagani y Barbon (2025): https://abarbon.com/papers/catching-crypto-trends y https://www.cxoadvisory.com/technical-trading/crypto-asset-trend-following-strategies/

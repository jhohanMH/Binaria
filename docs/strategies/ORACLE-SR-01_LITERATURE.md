# ORACLE-SR-01 — Revisión de literatura (previa al congelamiento)

**Fecha:** 2026-12-05.
**Elaboración:** el subagente investigador A recopiló las fuentes con acceso web y declaró verificadas las que figuran como tales. La sesión principal comprobó de forma independiente una muestra:
- los tres preprints de 2026 vía la API de arXiv (título, autores y fecha coinciden);
- siete DOI vía la API de handles de doi.org (todos existen);
- la URL del working paper de Dai, Jia y Yu (responde con un PDF).

El resto de referencias no se volvió a comprobar en la sesión principal.

**Etiquetas:** [RP] revisado por pares · [WP] working paper o preprint · [REG] regulador o documentación técnica. "Cálculo propio" indica que el dato no procede de la fuente.

Esta revisión se terminó **antes** de ejecutar EXP-0004 y no se ha visto ningún resultado de SR-01. Lo que se cambió en el diseño por ella está en la §6.

## 1. ¿Reversión o continuación entre minutos y horas?
**A favor de la reversión**
- **Acciones, datos por minuto.** Zawadowski, Andor y Kertész (2006) [RP] encuentran reversión significativa tras cambios intradía extremos, en ambos sentidos. El ensanchamiento del spread elimina gran parte del beneficio contrario en NYSE.
- **Futuros.**
  - Christensen, Oomen y Renò (2022) [RP]: los "drift bursts" (ráfagas de deriva explosiva) aparecen aproximadamente una vez por semana. Cerca de 2/3 van seguidos de reversión, más fuerte en los episodios negativos con mucho volumen.
  - Grant, Wolf y Yu (2005) [RP]: reversiones intradía tras grandes movimientos en la apertura del S&P. Pierden significancia al descontar costes bid-ask.
- **Criptoactivos.**
  - Corbet y Katsiampa (2020) [RP]: reversión **asimétrica**; los retornos negativos revierten antes y más que los positivos.
  - De Nicola (2021) [RP]: autocorrelación negativa a 1–4 h, mayor cuanto mayor es el movimiento.
  - Miralles-Quirós y Miralles-Quirós (2022) [RP]: sobrerreacción tras shocks horarios negativos.
  - Borgards y Czudaj (2020) [RP]: sobrerreacciones frecuentes en todas las frecuencias.
- **Binance, 15 min.** Kitron y Wengrowicz (2026) [WP, arXiv:2608.21888] encuentran reversión significativa en la mayoría de pares. El margen bruto máximo es de ≈1,3 pb por operación, inferior a un coste de ida y vuelta de 5 pb.

**A favor de la continuación o de la falta de rentabilidad**
- **Momentum intradía.** Gao et al. (2018) [RP] en SPY; Elaut, Frömmel y Lampaert (2018) [RP] en RUB-USD; Shen, Urquhart y Wang (2022) [RP] en BTC.
- **Cascadas de órdenes stop-loss** en divisas: Osler (2005) [RP].
- **Criptoactivos.**
  - Wen et al. (2022) [RP]: momentum y reversión coexisten, y los patrones cambian con saltos grandes, anuncios del FOMC y liquidez.
  - Caporale y Plastun (2019, 2020) [RP]: la estrategia contraria tras sobrerreacciones diarias no es rentable.
- **Shocks con y sin información.** Savor (2012) [RP]: los shocks con información van seguidos de deriva y los shocks sin información, de reversión.

**Lectura:** la evidencia es mixta. Predomina la reversión tras shocks de liquidez y la continuación tras noticias o cascadas, con asimetrías cuyo sentido depende del mercado.

## 2. Volatilidad y normalización
- **La reversión depende de la volatilidad.** La rentabilidad de la reversión, como pago por proveer liquidez, crece en periodos de turbulencia (Nagel, 2012 [RP]). El momentum intradía también se intensifica con la volatilidad (Gao et al.; Shen et al.).
- **La normalización por volatilidad local es práctica estándar:**
  - Lee y Mykland (2008) [RP] usan bipower variation, robusta a saltos previos.
  - El test de drift burst divide una deriva de 5 min por una volatilidad local de 25 min: es el análogo más cercano al z de SR-01.
- **No se encontró** ningún estudio revisado por pares que evalúe exactamente z ≤ −2 con σ de 60 retornos de 1 min en BTC o ETH.

## 3. Microestructura
- **Rebote bid-ask.** Genera autocorrelación negativa espuria en precios de transacción (Roll, 1984 [RP]). Atkins y Dyl (1990) [RP] encuentran sobrerreacciones menores que el spread.
- **Tamaño del efecto en Binance spot.**
  - tickSize = 0,01 en BTCUSDT y ETHUSDT (API de Binance, consultada el 5-dic-2026 por el subagente).
  - En una instantánea, el spread de 1 tick equivale a ≈0,002 pb en BTC y ≈0,08 pb en ETH (cálculo propio).
  - Conclusión: rebote y discretización son despreciables en BTC y pequeños en ETH, siempre que el spread se mantenga en 1 tick durante los shocks. Eso no está verificado, y por eso existe la sensibilidad VWAP de 5 s.
- **Mecanismos que sí pueden producir reversión mecánica:**
  - impacto transitorio de las órdenes (Bouchaud et al., 2004 [RP]);
  - presión de inventario (Hendershott y Menkveld, 2014 [RP]);
  - barridos del libro: el mínimo de una vela puede ser una impresión extrema aislada. Por eso existe el diagnóstico con extremos de los cierres de 1 s.
- **Ráfagas periódicas.**
  - Kim y Hansen (2026) [WP, arXiv:2607.09426] documentan ráfagas de volatilidad y volumen en las marcas de 1, 5 y 15 min en los perpetuos de Binance.
  - Dai, Jia y Yu (2026) [WP]: desde el 12-feb-2026, los contratos de Polymarket "BTC sube o baja en 5 min" coinciden con picos de flujo en Binance en los últimos 10 s de cada ciclo, seguidos de una reversión parcial en unos 10 s.
  - Este régimen es **posterior** a los datos históricos de EXP-0004 (2022 … 2025-02-18), pero afecta a la prueba prospectiva (desde 2026-12-06).

## 4. Trampas del backtest y cómo las trata SR-01
| Trampa | Tratamiento en SR-01 |
|---|---|
| Look-ahead por el timestamp de apertura de las velas | Señal en el cierre (ts_open + 60 s), entrada desde cierre + L; pruebas de invariancia de prefijo, de perturbación del futuro y de mutación |
| σ que incluye el shock | σ_pre = r_{t−64..t−5}; excluye las 5 velas del shock |
| Mínimo intrabarra frente a σ de cierre a cierre | Bajo un browniano sin deriva, P(mín ≤ −2σ√5) = 2Φ(−2) ≈ 4,6 % por ventana y dirección, el doble del 2,3 % de una normal (principio de reflexión; cálculo propio comprobado). Es una propiedad de la definición fijada por la directiva, no un error. Se documenta en las limitaciones |
| Señales solapadas del mismo episodio | Selección sin solapes por activo y horizonte; frecuencia completa solo como análisis secundario con bootstrap por días |
| Dependencia temporal | Intervalos por bootstrap de días (bloques) |
| Pruebas múltiples | Una sola regla prefijada (sin búsqueda de parámetros); familia de 6 contrastes con Holm; todo lo demás es descriptivo. Reality Check, SPA, PBO y Deflated Sharpe sirven para búsquedas de especificaciones; aquí no se hace búsqueda (documentado) |
| Cambio de régimen | Resultados por periodo, trimestre y régimen de volatilidad; ahora también por fase del reloj |
| Referencia de liquidación distinta a la de la plataforma | Se declara siempre: los precios son referencias de Binance spot, no el precio contractual de ninguna plataforma |

## 5. Opciones binarias y contratos de cuota fija para minoristas
- **ESMA (2018) [REG]:** rendimiento esperado estructuralmente negativo y gran mayoría de cuentas minoristas con pérdidas. Con un pago neto de 0,80, el acierto de equilibrio es 55,6 %.
- **FCA (2019, PS19/11) [REG]:** prohibición permanente para minoristas.
- **ASIC (2021) [REG]:** ≈80 % de los minoristas perdió dinero.
- **Polymarket.** Dai, Jia y Yu (2026) [WP] documentan manipulación de la liquidación en los contratos de 5 min, con pérdidas concentradas en minoristas.
- **No se encontró** evidencia revisada por pares de rentabilidad minorista sistemática en estos contratos.

**Expectativa previa, registrada antes de ver resultados:**
- La reversión de corto plazo en Binance existe pero es pequeña en magnitud: ≈1,3 pb brutos a 15 min, frente a una mediana del |retorno a 5 min| de ≈6,6 pb.
- Convertir un sesgo tan pequeño en un acierto por encima del 55,6 % es exigente.
- El resultado más probable de EXP-0004 es **no** superar el equilibrio. La hipótesis nula es el resultado por defecto.

## 6. Efecto sobre el diseño (antes del congelamiento)
**Cambiado (solo descriptivo; no altera la regla ni la familia confirmatoria):**
- desglose por **dirección** (CALL / PUT), por la asimetría documentada;
- desglose por **fase del reloj** de la señal: múltiplo de 15 min, de 5 min u otra. Responde a las ráfagas periódicas.

**No cambiado (la directiva fija la definición; un cambio sería una hipótesis nueva):**
- bipower variation en lugar de la desviación típica;
- ajuste de σ por estacionalidad horaria;
- contrastes separados por dirección como confirmatorios.

**Para la prueba prospectiva:** se tendrá en cuenta el régimen posterior al 12-feb-2026 (ráfagas en marcas de 5 min) al interpretar los resultados. La regla no se modifica.

## Referencias
**Revisadas por pares**
- Atkins & Dyl (1990), JFQA 25(4):535–547, doi:10.2307/2331015
- Bailey, Borwein, López de Prado & Zhu (2014), Notices AMS 61(5):458–471, doi:10.1090/noti1105
- Bailey, Borwein, López de Prado & Zhu (2017), J. Computational Finance 20(4), doi:10.21314/JCF.2016.322
- Bailey & López de Prado (2014), JPM 40(5):94–107, doi:10.3905/jpm.2014.40.5.094
- Bajgrowicz, Scaillet & Treccani (2016), Management Science 62(8):2198–2217, doi:10.1287/mnsc.2015.2234 (DOI comprobado)
- Borgards & Czudaj (2020), JIFMIM 65:101194, doi:10.1016/j.intfin.2020.101194
- Bouchaud, Gefen, Potters & Wyart (2004), Quantitative Finance 4(2):176–190, doi:10.1088/1469-7688/4/2/007
- Caporale & Plastun (2019), J. Economic Studies 46(5):1137–1155, doi:10.1108/JES-09-2018-0310
- Caporale & Plastun (2020), FMPM 34:251–266, doi:10.1007/s11408-020-00357-1
- Christensen, Oomen & Renò (2022), J. Econometrics 227(2):461–497, doi:10.1016/j.jeconom.2020.11.004 (DOI comprobado; versión arXiv:2601.08974 comprobada)
- Corbet & Katsiampa (2020), IRFA 71, doi:10.1016/j.irfa.2018.10.004 (DOI comprobado)
- De Nicola (2021), Ledger 6, doi:10.5195/ledger.2021.213 (DOI comprobado)
- Elaut, Frömmel & Lampaert (2018), J. Financial Markets 37:35–51, doi:10.1016/j.finmar.2016.09.002
- Gao, Han, Li & Zhou (2018), JFE 129(2):394–414, doi:10.1016/j.jfineco.2018.05.009
- Grant, Wolf & Yu (2005), JBF 29(5):1311–1327, doi:10.1016/j.jbankfin.2004.04.006
- Hansen (2005), JBES 23(4):365–380, doi:10.1198/073500105000000063
- Harvey, Liu & Zhu (2016), RFS 29(1):5–68, doi:10.1093/rfs/hhv059
- Hendershott & Menkveld (2014), JFE 114(3):405–423, doi:10.1016/j.jfineco.2014.08.001
- Lee & Mykland (2008), RFS 21(6):2535–2563, doi:10.1093/rfs/hhm056
- Miralles-Quirós & Miralles-Quirós (2022), J. Applied Economics 25(1):1294–1313, doi:10.1080/15140326.2022.2151253
- Nagel (2012), RFS 25(7):2005–2039, doi:10.1093/rfs/hhs066 (DOI comprobado)
- Newey & West (1987), Econometrica 55(3):703–708
- Osler (2005), JIMF 24(2):219–241, doi:10.1016/j.jimonfin.2004.12.002
- Parkinson (1980), J. Business 53(1):61–65, doi:10.1086/296071
- Roll (1984), JF 39(4):1127–1139, doi:10.1111/j.1540-6261.1984.tb03897.x
- Romano & Wolf (2005), Econometrica 73(4):1237–1282, doi:10.1111/j.1468-0262.2005.00615.x
- Savor (2012), JFE 106(3):635–659, doi:10.1016/j.jfineco.2012.06.011
- Sensoy (2019), FRL 28:68–73, doi:10.1016/j.frl.2018.04.002
- Shen, Urquhart & Wang (2022), Financial Review 57(2):319–344, doi:10.1111/fire.12290 (DOI comprobado)
- Sullivan, Timmermann & White (1999), JF 54(5):1647–1691, doi:10.1111/0022-1082.00163
- Wen, Bouri, Xu & Zhao (2022), NAJEF 62:101733, doi:10.1016/j.najef.2022.101733
- White (2000), Econometrica 68(5):1097–1126, doi:10.1111/1468-0262.00152
- Zawadowski, Andor & Kertész (2006), Quantitative Finance 6(4):283–295, doi:10.1080/14697680600699894 (DOI comprobado)
- López de Prado (2018), *Advances in Financial Machine Learning*, Wiley, ISBN 9781119482086 (libro)

**Working papers y preprints**
- Bürgi, Deng & Whelan (2025), UCD WP 202519
- Dai, Jia & Yu (2026), "Settlement Manipulation in Prediction Markets", Stern Microstructure Meeting 2026 (URL comprobada)
- Kim & Hansen (2026), "The Quarter-Hour Effect…", arXiv:2607.09426 (comprobado)
- Kitron & Wengrowicz (2026), "Short-horizon mean reversion in cryptocurrency markets…", arXiv:2608.21888 (comprobado)

**Reguladores**
- ESMA50-162-214 (2018)
- FCA PS19/11 (2019)
- ASIC 21-064MR (2021)

**Excluido por no verificable:** descuentos actuales de comisiones de Binance pagando con BNB; cifras de blogs sobre la rentabilidad de traders en Polymarket.

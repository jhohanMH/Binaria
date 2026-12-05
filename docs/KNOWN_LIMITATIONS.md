# Limitaciones conocidas

Actualizado: 2026-12-05.

## Entorno
- **No es Windows 11.** La sesión se ejecuta en un contenedor Linux en la nube. El código es portable, pero no se ha probado en Windows.
- **Contenedor efímero.** El repositorio git es local y no tiene remoto configurado; los datos descargados (`data/`) no se versionan. Si el contenedor se recicla, se pierde todo lo no publicado en un remoto.
- **Red.** La API REST de Binance responde HTTP 451 (restricción geográfica); Dukascopy respondió HTTP 429 a una petición automatizada; los dominios de Quotex devuelven un desafío de Cloudflare (403). Estas observaciones dependen de la ubicación del contenedor y pueden ser distintas en el equipo del usuario.

## Datos
- **Forex sin fuente verificada.** EUR/USD, GBP/USD y USD/JPY están en `PENDING`.
- **Binance spot no tiene bid/ask** en el archivo público: el precio es el último negociado. El volumen es el de Binance, no el global.
- **Volumen de muestra mínimo:** 1 semana de velas de 1 minuto (BTCUSDT, ETHUSDT) y 1 día de operaciones agregadas (BTCUSDT), de enero de 2024. Son pruebas de humo, no una base de investigación.
- **Sin datos OTC.** No existe vía legítima verificada (ver `FASE_0_VIABILIDAD.md`).

## Metodología
- **Latencia de 1 s supuesta**, no medida.
- **Contrato de referencia REAL** basado en el último precio negociado: sensible a operaciones de tamaño mínimo (DEC-007).
- **Etiquetas con velas** discrepan de las exactas en ~1–3 % (EXP-0001, un día, un activo: magnitud orientativa).
- **Intervalos de expectativa t-iid:** ignoran la dependencia temporal. El bootstrap por bloques y la purga llegan en la Fase 4.
- **`required_trades`** usa aproximación normal y operaciones independientes: es un mínimo optimista.
- **Umbrales de calidad heurísticos** (`jump_robust_z = 15`, `outlier_z = 10`, `γ = 5 pb`): marcan, no eliminan; documentados en `DATA_DICTIONARY.md`.

## Gobernanza
- **Cadena de hashes del registro de hipótesis:** detecta ediciones y borrados parciales, pero alguien con acceso podría reescribir toda la cadena. Mitigación: versionar en git y citar el hash de cabeza en los informes.
- **Guarda del holdout:** protege la ruta de lectura del paquete, no los archivos. Es una salvaguarda de proceso.
- **Bibliografía no consultada:** los libros citados no están disponibles en el entorno. Las referencias indican el origen conceptual, sin página (`section: null`).

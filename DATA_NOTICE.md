# Aviso sobre datos, atribución y licencias

## Este repositorio NO contiene datos de mercado
No se publican datos RAW, Parquet, CSV, bases de datos ni series de precios. Los directorios `data/` y `logs/` están excluidos (`.gitignore`) y nunca se han versionado. Para reproducir los resultados hay que descargar los datos desde la fuente original con los scripts del repositorio, aceptando sus términos.

## Resultados derivados de Binance Vision
Los archivos de `experiments/results/` y `audits/evidence/` contienen **estadísticos agregados** (recuentos, tasas, cuantiles, correlaciones, huellas SHA-256 y marcas de tiempo de cobertura). Se calcularon a partir de datasets públicos de **Binance Vision** (https://data.binance.vision, repositorio `binance/binance-public-data`).

- **Atribución:** datos fuente © Binance, distribuidos por Binance Vision.
- **Licencia de estos resultados derivados:** Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0). Es la misma licencia que la de los datos fuente, conforme a los Vision Dataset Terms §4.5.
- **Términos aplicables:** `TERMS_AND_CONDITIONS.md`, "Last Updated: August 26, 2026", SHA-256 del texto `99c4921dbe023cd68c1a447775707d621453cc78aec6ac0bfe2e6c06a5114ee0` (ver `config/licenses.yaml`).
- **Restricciones que se mantienen** (§4.2–4.3): prohibido el uso comercial, la ejecución de trading en vivo y la distribución de señales, y prohibido alojar o explotar los datos o feeds derivados.

## Fuera de alcance
- **Nada de este repositorio es asesoramiento financiero ni legal.** No contiene ni habilita ejecución con dinero real.
- **Ningún resultado** debe interpretarse como evidencia de una ventaja estadística: el proyecto no ha evaluado todavía ninguna hipótesis predictiva.
- **El código fuente** no tiene todavía una licencia explícita: la decisión corresponde al titular del repositorio.

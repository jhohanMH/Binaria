# Misión 009 — Informe final (ingeniería inversa del proyecto)

**Fecha:** 2026-12-07.

**Resumen:**
- **Línea A:** las tres estrategias binarias están recuperadas íntegras y en prueba prospectiva con
  registro verificable.
- **Línea B:** ETH TREND está reproducido de forma independiente: los números cuadran, pero la
  ventaja sigue solo dentro de muestra.
- **Línea C:** el motor forense v1 funciona e importa el linaje ETH.
- **No se declara ninguna ventaja económica nueva.** No hubo dinero real, transferencias ni gastos.

## 1. Línea A — ORACLE BINARY RECOVERY (`BINARY_RECOVERY.md`)
- **C13, C25 y C20:** reglas, modelos y umbrales recuperados. Los 8 modelos y los 2 HMM verifican
  por SHA-256 con la especificación congelada (`5bb57415…`).
- **Confirmación histórica 2025** (hipótesis de pago 0,80):
  - C13: 62,7 % (n 271);
  - C20: 60,9 % (n 481), con sesgo PUT del 86 %;
  - C25: 57,8 % (n 2.380).
- **Prospectiva instalada:**
  - addendum publicado antes de cargar datos (411be8e): monitor secuencial siempre válido y libro
    con cadena de hashes;
  - colector T+1 funcionando: C13 0 operaciones, C20 2 W / 1 L, C25 2 W / 2 L. Todas «en curso».
- **Panel Android** (https://claude.ai/artifact/5WYjEKCnRZ5fM7wnFAChb3):
  - señales en vivo registradas antes del resultado;
  - registro DEMO separado por tipo de precio;
  - exportación JSON.
  - Prueba de fidelidad JS = Python.
- **Plataformas** (`BINARY_PLATFORMS_CHILE.md`):
  - ninguna autorizada por la CMF en Chile (Ley 21.521);
  - las de cotización propia, excluidas;
  - OKX y Polymarket, solo como sombra de datos públicos, con prerregistro pendiente.

## 2. Línea B — ETH TREND (`ETH_TREND_AUDIT.md`, `ETH_TREND_LINEAGE.md`)
- **Linaje:**
  - v6.1 → diagnóstico de ejecución → v8 → autopsia → v8.1 → v8.3;
  - las 8 afirmaciones de la auditoría de ChatGPT, confirmadas con evidencia en los archivos;
  - 112 originales intactos, con hashes.
- **Reproducción independiente** (datos propios, funding real, stop hora a hora, 2020-02 → 2026-10):
  - v8: CAGR 47,3 %, Sharpe 1,38, caída 23,1 %, 156 operaciones (reportado: 46,6 %, 1,476, 23,1 %,
    153);
  - v8.1: 48,1 %, 1,41, 23,6 %, 115.
- **Robustez:**
  - costes ×2: 45,9 %;
  - spot real 2022-2026: 28-30 % (comprar y mantener: −9,8 %);
  - sin los 10 mejores episodios: 12,2 % con caída del 43,5 %.
- **Riesgo hasta el stop:** mediana 5,3 % (6,6 % con k = 1,25), por encima del techo ORACLE del 1,5 %
  en el 100 % de las operaciones.
- **Capital:** viable con 50 USDT en 114 de 115 operaciones.
- **Software v8.3:**
  - escribe en Binance producción sin modo global de solo lectura;
  - **no se ejecutó**;
  - los 67 chequeos y el «100 → 293,58» no se pueden reproducir (este último sin funding ni
    deslizamiento).
- **Estado:** PROMETEDORA_NO_CONFIRMADA. v8, v8.1 y v8.3 quedan como referencias congeladas; su
  prueba válida es la prospectiva en papel.

## 3. Línea C — ORACLE DISCOVERY (`DISCOVERY_ENGINE.md`, `TRADE_FORENSICS.md`)
- **Componentes:**
  - base forense con procedencia y bloqueo de variables retrospectivas;
  - autopsia;
  - filtros frente a azar equiparado (también por estratos);
  - motor contrafactual con episodios bloqueados.
- **Hallazgos (descriptivos):**
  - un tercio de las perdedoras de v8 nunca fue a favor;
  - el filtro «≤ 0,25 ATR» evita 35 perdedoras pero cuesta 5 ganadoras: neto −280, mejor que el
    azar pero peor que no filtrar;
  - la banda de v8.1, medida con reejecución, aporta +0,8 puntos.
- **H1-H5:** registradas como H-021…H-025 (PROPUESTA), cada una con su equivalente previo en ORACLE.

## 4. Protocolo y gobernanza
- **Protocolos publicados antes de abrir datos:**
  - addendum binario (411be8e);
  - auditoría ETH (283af8f).
- **Accesos:** todo en modo `allow_only` con motivo; la semana sandbox 2024-W01 queda excluida.
- **Datos ETH/BTC 2025-2026:** ya estaban usados (DEC-041). Nada de M009 es confirmatorio.

## 5. Paquete para ChatGPT
`exports/chatgpt_m009/`:
- resultados agregados, decisiones, rutas de código, incertidumbres y preguntas técnicas;
- sin secretos ni datos brutos.

## 6. Bloqueos y pendientes (exactos)
1. **Binarias con dinero real:** bloqueadas por regulación (ninguna plataforma autorizada por la
   CMF), no por técnica.
2. **Sombra OKX/Polymarket:** necesita su prerregistro y un recolector en vivo. Sin hacer.
3. **Selector anual de v8:** no reproducible, porque falta código del autor (`common.py` y las
   definiciones de los 96 diseños).
4. **Sensibilidad a la temporalidad (4 h, 12 h, 1 d):** pendiente; el motor fija 8 h.
5. **C4:** LightGBM, SHAP, supervivencia y reglas simbólicas sobre las operaciones; pendiente por
   tamaño de muestra.
6. **Emuladores v6.1:** preservados en `knowledge/eth_lineage/v61_emulators/` como `.txt`, sin
   integrar ni revisar.
7. **Registro maestro:** consolidado en tabla (DISCOVERY_ENGINE §1); falta unificar variantes y
   ventanas en un solo archivo.
8. **2026 de v8.3:** sin verificar contra la huella del autor (45 operaciones).

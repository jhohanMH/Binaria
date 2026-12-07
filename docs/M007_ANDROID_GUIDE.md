# Guía para Android (Misión 007)

> **Estado:** SIN VENTAJA DEMOSTRADA (resultado C). La candidata en observación, el carry de funding
> transversal, **no se confirmó** (`docs/research/M007_REPORT.md`). Úsela solo para observar o,
> como mucho, para practicar en Binance Demo. **No deposite dinero para ella.** Nada de esto es
> asesoramiento financiero.

## 1. El panel
- **Dónde:** https://claude.ai/artifact/2HGvoMi6VqqHtGu8XNndVq («ORACLE · panel M007»), en la app
  de Claude o en el navegador con su cuenta.
- **Qué muestra:**
  - el veredicto;
  - la **cartera simulada** de la última decisión: 14 posiciones (7 largas y 7 cortas), con peso,
    funding de 72 h, precio de referencia, precio en vivo, PnL simulado y cantidad con 500 USDT;
  - el capital necesario de 50 a 2000 USDT;
  - la validación histórica.
- **Permiso:** la primera vez, pulse «Permitir que el panel lea precios de Binance». Solo lee el
  precio de cada símbolo, en solo lectura y sin órdenes.
- **Etiquetas:**
  - **HISTÓRICO:** backtest y validación.
  - **SIMULADO:** la cartera de la regla con precios reales.
  - **DEMO:** nada todavía.
  - **REAL:** nada; la página no puede operar.

## 2. Actualizar la cartera (cada 72 h: 00:00 UTC de los días que marca el panel)
En una conversación de Claude Code con este repositorio, escriba: «actualiza la cartera M007 de
ORACLE». Claude:
1. lee el funding y los precios con el conector (solo lectura) y los guarda en
   `data/live/m007/snapshot_input.json`;
2. ejecuta `experiments/m007_paper.py`, que añade una línea al registro prospectivo
   `experiments/results/M007_paper_ledger.jsonl`;
3. ejecuta `experiments/m007_build_dashboard.py` y republica el panel (skill
   `oracle-update-dashboard`).

## 3. Practicar a mano en Binance Demo (nunca con dinero real mientras no esté validada)
1. **Configuración:** Futures → USDⓈ-M → para cada símbolo de la cartera, modo One-way, margen
   **Isolated** y apalancamiento **1x**.
2. **Abrir posiciones:**
   - para cada fila LARGO: orden a mercado «Buy/Long» con la cantidad del panel;
   - para cada fila CORTO: «Sell/Short»;
   - compruebe que cada orden supera el mínimo (5 USDT; 20 USDT en LINK y LTC).
3. **Mantener:** hasta el siguiente reequilibrio (72 h).
   - Cierre a mercado las posiciones que ya no estén en la nueva cartera.
   - Ajuste solo si el peso cambia más de un 25 %.
4. **Sin objetivo de precio.** La estrategia probada no lleva stop. Un stop amplio (15 × ATR) deja
   el riesgo dentro del 1-1,5 % por posición, pero en la historia anula el resultado.
5. **Anotar:** entradas, salidas, comisiones y funding, para comparar con la simulación.

## 4. Capital
- **50 USDT:** no abre ninguna posición (los mínimos del exchange lo impiden).
- **Mínimo técnico:** ≈ 281 USDT (LINK y LTC exigen 20 USDT con un peso de 1/14).
- **Recomendado si algún día se validara:** ≈ 500 USDT (cartera completa siempre y riesgo ≈ 1 %
  por posición).
- **Prohibido:** apalancamiento y martingala.

# Panel M008 en Android — guía de uso

**Enlace:** https://claude.ai/artifact/2HGvoMi6VqqHtGu8XNndVq. Es el mismo panel de antes, ahora
llamado «ORACLE · panel M008». Es privado: solo lo ve su cuenta.

## Qué muestra
- **Veredicto: C, sin ventaja demostrada.** No deposite dinero por este panel.
- **Etiquetas:**
  - HISTÓRICO = backtest y validación;
  - SIMULADO = libro de la regla con precios reales;
  - DEMO = nada todavía;
  - REAL = ninguna operación.
- **Libro de coberturas (SIMULADO):** para el capital que elija (100, 250, 500 o 1.000 USDT):
  - qué pares se cubrirían: LARGO spot + CORTO perpetuo 1×, la misma cantidad;
  - precios de entrada y actuales, la base y el último funding;
  - el PnL simulado de precio;
  - el precio de aviso para reponer margen (+25 %).
- **ABSTENERSE:** un par sale del libro si su base supera ±5 %, si no cotiza, si lleva menos de 30
  días o si su funding se desconoce. La cobertura no lleva stop de precio; el límite es la
  liquidación del corto, hacia +90-99 %.
- **Capital:** coberturas, nocional, margen, costes y riesgo de cola por nivel, junto con la
  diversificación histórica.
- **Validación:** desarrollo, confirmación, subperiodos y sensibilidad a comisiones.
- **Observaciones independientes:** M7_XS_CARRY y la descomposición de H-018, que no se mezclan con
  el libro.

## Precios en vivo
- **Primera apertura:** la app de Claude pide permiso para que el panel lea precios con su conector
  de Binance (`futures_usds_symbolPriceTicker` y `spot_tickerPrice`, solo lectura). Pulse
  «Permitir».
- **Actualización:** cada minuto, mientras la página esté abierta.
- **Si sale «Añade el conector Binance…»:** conéctelo en claude.ai → Ajustes → Conectores.
- **Lo que el panel no puede hacer:** enviar órdenes, cambiar apalancamiento o margen ni transferir
  fondos. No tiene esas herramientas.

## Actualizar el libro (funding y entradas)
Pida a Claude en Claude Code: «actualiza el libro M008 de ORACLE». Claude:
1. lee precios y funding con el conector (solo lectura) y los guarda en
   `data/live/m008/snapshot_input.json`;
2. ejecuta `experiments/m008_paper.py`, que añade una línea al registro prospectivo
   `M008_paper_ledger.jsonl`;
3. ejecuta `experiments/m008_build_dashboard.py` y republica el panel.

## Si algún día se operara (NO recomendado hoy)
- **Carteras separadas:** el spot y los futuros están en carteras distintas.
- **Reponer margen:** si el perpetuo sube un 25 % desde la última reposición, pase margen de Spot a
  Futuros USDⓈ-M con una transferencia interna. La hace usted; este sistema nunca transfiere.
- **Capital técnico:**
  - 50 USDT dan 3 coberturas, con un riesgo de cola por encima del techo del 1,5 %;
  - 150 USDT es el mínimo con riesgo de cola ≤ 1 %.
- **No hay capital recomendado** mientras el resultado sea C.

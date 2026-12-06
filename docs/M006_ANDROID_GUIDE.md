# Guía operativa para Android (Misión 006)

> **Estado de la estrategia:** consulte `docs/research/M006_REPORT.md` y la tabla de validación del
> panel. Mientras la estrategia no esté CONFIRMADA en el holdout 2026, úsela solo para observar o
> para operar en Demo. **No deposite dinero para ella.** Nada de esto es asesoramiento financiero.

## 1. Qué tiene en el teléfono
- **Panel ORACLE:** un artifact de claude.ai, abierto desde la app de Claude. Muestra la señal de
  la estrategia, la operación simulada abierta (entrada, stop, salida y tamaño para 50 USDT), el PnL
  estimado, la confianza calibrada, la conexión, el historial de operaciones simuladas y la
  validación.
- **Etiquetas:** HISTÓRICO (backtest y validación), SIMULADO (la regla aplicada a datos reales
  recientes) y REAL (nada: el panel no envía órdenes).
- **Datos:** el precio llega en vivo por **su** conector de Binance, en solo lectura y limitado a
  velas. La señal se calcula con el funding oficial de Binance y se guarda en el propio panel.

## 2. Primer uso
1. Abra el enlace del panel en la app de Claude.
2. La primera vez, Claude pide permiso para que el panel lea **velas** de su conector Binance.
   Concédalo: es solo lectura y el panel no tiene ninguna herramienta de órdenes.
3. Si el panel dice «Añade el conector Binance» o «Vuelve a conectar», vaya a claude.ai → Ajustes →
   Conectores.

## 3. Actualizar la señal
- **Cuándo cambia:** la señal depende del funding, que Binance liquida a las 00:00, 08:00 y 16:00
  UTC.
- **Cómo actualizarla:** en una conversación de Claude Code con este repositorio, escriba
  «actualiza la señal de ORACLE». Claude:
  1. lee el funding y las velas con el conector (solo lectura);
  2. ejecuta `experiments/m006_update_state.py`;
  3. guarda el resultado en el panel.
- **Actualización automática (opcional):** se puede programar una tarea en la nube cada 8 h. Consume
  uso de su plan en cada ejecución; pídala expresamente si la quiere.
- **Hora del cálculo:** el panel indica la hora de la última señal calculada. Si tiene más de 8 h,
  está desactualizada.

## 4. Si decide replicar una operación a mano (en Demo primero)
El panel no opera. Para seguir una señal en la app de Binance:
1. **Futures → USDⓈ-M → ETHUSDT perpetuo.** Compruebe que el modo de posición es **One-way**, el
   margen **Isolated** y el apalancamiento **1x**.
2. **Orden a mercado:** del lado de la señal (Buy/Long o Sell/Short), con la cantidad del panel
   (p. ej., 0,015 ETH; debe superar el mínimo de 20 USDT).
3. **Stop:** «Stop Market» al precio del panel, con **Close position** activado y disparo por
   **Mark price**.
4. **Alarma en el teléfono:** a la hora de salida programada. A esa hora cierre a mercado: sin
   objetivo de precio, la salida es por tiempo o por el stop.
5. **Anote** precio de entrada, salida, comisiones y funding: así se compara lo real con lo simulado.

## 5. Límites
- Con 50 USDT solo es viable ETHUSDT: la orden mínima de BTCUSDT (≈ 88 USDT) supera el capital.
- El riesgo por operación lo marca la distancia al stop. Si el panel dice «no compatible», el mínimo
  del exchange obligaría a arriesgar más del 1,5 % y la regla se abstiene.
- Un hueco de precio puede superar el stop; con 1x y margen aislado la pérdida queda limitada a la
  posición.

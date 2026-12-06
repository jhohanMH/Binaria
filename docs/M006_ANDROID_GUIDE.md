# Guía para Android (Misión 006)

> **Estado:** la candidata H-023 es **NO CONFIRMADA**. En su prueba única sobre 2026 perdió −42,8 pb
> por operación (`docs/research/M006_REPORT.md`). Úsela solo para observar o, como mucho, para
> practicar en Binance Demo. **No deposite dinero para ella.** Nada de esto es asesoramiento
> financiero.

## 1. Qué tiene en el teléfono
- **Panel ORACLE:** https://claude.ai/artifact/2HGvoMi6VqqHtGu8XNndVq. Es un artifact privado de
  claude.ai: ábralo en la app de Claude o en el navegador con su cuenta.
- **Qué muestra:**
  - la señal LARGO, CORTO o FUERA en la última vela de 1 h cerrada;
  - la operación simulada abierta: entrada, stop, hora de salida, PnL estimado;
  - el tamaño con 50 USDT y el riesgo en USDT;
  - la confianza calibrada (acierto real en 2026 por lado);
  - el estado de la conexión, el historial de operaciones simuladas y la validación histórica.
- **Etiquetas:**
  - **HISTÓRICO:** backtest y validación.
  - **SIMULADO:** la regla aplicada a velas reales recientes.
  - **REAL:** nada. La página no puede enviar órdenes.
- **Datos:**
  - El panel lee cada minuto las velas de 1 h de ETHUSDT con **su** conector de Binance. Solo
    tiene permiso para esa herramienta: lectura de velas, sin órdenes ni consultas de saldo.
  - La regla se calcula en el propio teléfono. No hace falta pedirle nada a Claude ni programar
    tareas.

## 2. Primer uso
1. Abra el enlace en la app de Claude.
2. Si aparece «El panel necesita tu permiso…», pulse **Permitir que el panel lea velas de
   Binance** y acepte. Es solo lectura.
3. Si dice «Añade el conector Binance» o «Vuelve a conectar Binance», vaya a claude.ai →
   Ajustes → Conectores.
4. La línea de estado verde indica la hora de las últimas velas recibidas. La segunda línea indica la
   última vela cerrada: la señal solo cambia al cierre de cada hora UTC.

## 3. Cómo leer el boleto
- **LARGO/CORTO abierta:**
  - hay una operación simulada en curso;
  - la salida es por tiempo, 48 h después de la entrada, y no hay objetivo de precio;
  - el stop está a 15 × ATR, normalmente a un 10-15 % del precio.
- **LARGO/CORTO** sin «abierta»: la regla acaba de dar señal en la última vela cerrada. La entrada
  simulada es la apertura de la vela siguiente.
- **FUERA:** no hay señal. El boleto muestra el rendimiento y la eficiencia de 24 h. Hay señal si la
  eficiencia es ≥ 0,40.
- **Tamaño con 50 USDT: «no compatible»:**
  - la orden mínima de ETH (≈ 21 USDT) arriesgaría ≈ 6 % del capital hasta el stop, y el máximo
    permitido es 1,5 %;
  - el panel indica el capital que haría falta, ≈ 200 USDT.
  - Por eso, con 50 USDT, el motor no abriría esta operación.

## 4. Si quiere practicar una operación a mano (solo en Demo)
1. En la app de Binance, entre en el modo **Demo** de Futures → USDⓈ-M → ETHUSDT perpetuo.
2. Configure modo **One-way**, margen **Isolated** y apalancamiento **1x**.
3. Abra una orden a mercado del lado de la señal, con la cantidad mínima (≈ 0,015 ETH).
4. Ponga un **Stop Market** al precio del panel, con **Close position** y disparo por
   **Mark price**.
5. Ponga una alarma a la hora de salida del panel y cierre a mercado a esa hora.
6. Anote la entrada, la salida, las comisiones y el funding para compararlos con lo simulado.

## 5. Límites
- Con 50 USDT, BTCUSDT no es operable (orden mínima ≈ 88 USDT). ETHUSDT tampoco lo es con esta
  regla de riesgo.
- El PnL simulado del panel no incluye el funding: ≈ 0-2 pb por operación en el backtest.
- El historial del panel cubre ≈ 20 días. Las cifras de validación son las publicadas en el
  repositorio.
- Un hueco de precio puede superar el stop. A 1× y con margen aislado, la pérdida queda limitada a
  la posición.

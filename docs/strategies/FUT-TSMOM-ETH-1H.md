# FUT-TSMOM-ETH-1H — Definición operativa (estrategia principal, NO habilitada para capital)

**Estado:** principal del sistema de futuros solo para paper, testnet o Demo Trading. **No tiene una
expectativa neta positiva demostrada** (EXP-0008, `docs/research/EXP-0008_FUTURES.md`). El modo
`live` está bloqueado por código (`src/oracle/live/gate.py`) mientras la decisión vigente sea
NOT READY.

**Por qué es la principal.** Entre las 20 configuraciones de futuros es la mejor de ETH en DEV dentro
de la muestra (Sharpe 0,68), y TSMOM es la familia menos negativa en el walk-forward (Sharpe OOF
−0,17). Además:
- es simple, determinista y fácil de ejecutar: una decisión al día y órdenes a mercado;
- su stop es compatible con los 50 USDT en ETH (§5).

Ninguna configuración cumplió la regla de candidata.

**Alternativa: ninguna habilitada.**
- La variante BTC (TSMOM[L=72, H=24, z0=0,5]) es incompatible con 50 USDT, porque el nocional mínimo de
  50 USDT es el 100 % del capital, y en 2024 fue negativa.
- Las señales C13/C20/C25 solo tienen ventaja como binarias, y esa ruta no está habilitada
  (`docs/LAUNCH_DECISION.md` §2).

## 1. Instrumento y cuenta
- **Contrato:** Binance USDⓈ-M, **ETHUSDT perpetuo**, liquidado en USDT.
- **Configuración que el motor fija al arrancar:**
  - modo de posición único (one-way): si la cuenta está en modo cobertura, el motor se detiene;
  - apalancamiento 1×;
  - margen aislado (si no hay posición).
- **Capital de dimensionamiento:** min(saldo disponible en USDT, 50 USDT).

## 2. Datos y variables (velas de 1 h, UTC, solo cerradas)
- **Rendimiento de 72 h:** R_72(t) = ln(C_t / C_{t−72}).
- **Volatilidad horaria:** σ(t), desviación típica de los rendimientos logarítmicos horarios de las
  últimas 168 h. Solo se usa si z0 > 0; aquí z0 = 0.
- **ATR relativo de 24 h:** ATR24(t) = media de (H − L)/C de las últimas 24 velas.

## 3. Señal: LARGO / CORTO / FUERA
- **Momento de decisión:** el cierre de la vela de las **23:00–23:59 UTC**, una vez al día (H = 24). El
  objetivo se mantiene hasta la decisión siguiente.
- **Objetivo:**
  - si R_72 > 0 → **LARGO** (+1); si R_72 < 0 → **CORTO** (−1);
  - si R_72 = 0 o falta historia → **FUERA** (0).
- **Abstención (FUERA de hecho):**
  - el dimensionamiento no es compatible con el capital (§5);
  - la vela llega con más de 120 s de retraso;
  - la deriva del reloj supera 1 s;
  - el motor está detenido por un interruptor;
  - tras un stop, hasta que el objetivo cambie de signo.

## 4. Ejecución
| Paso | Regla |
|---|---|
| Entrada | Orden **MARKET** en cuanto se valida la vela de decisión (~00:00:01–00:00:05 UTC). `clientOrderId` = `ORC{L|S}{apertura de la vela}`; `newOrderRespType=RESULT` |
| Precio esperado | Cierre de la vela de decisión ± deslizamiento (medido y registrado como `slippage_bps`) |
| Stop | **STOP_MARKET closePosition** (orden algorítmica `CONDITIONAL`), disparo por **precio de marca** con `priceProtect`. Precio = entrada × (1 − lado × 3 × ATR24), redondeado al tick |
| Objetivo de beneficio | **Ninguno**: la salida es por cambio de señal o por stop. Es una estrategia de tendencia: las ganancias grandes compensan muchas pérdidas pequeñas |
| Salida por señal | Si en la decisión diaria cambia el objetivo: cierre **MARKET reduce-only**, cancelación del stop y, si el nuevo objetivo no es FUERA, entrada en el lado contrario |
| Duración máxima | Sin límite fijo: la posición dura mientras la señal no cambie y el stop no se dispare. En DEV: media de 66 h, mediana de 42 h y máximo de 384 h. El 53 % de las salidas fueron por stop (108 de 204) y estuvo en el mercado el 77 % del tiempo |
| Conciliación | Cada vela: la posición del exchange es la fuente de verdad. Un stop ejecutado se registra, un stop que falta se restaura y una posición desconocida o de lado contrario detiene el motor |

## 5. Tamaño y riesgo (50 USDT)
- **Regla:** nocional deseado = capital × 1 % / distancia del stop, redondeado hacia abajo al paso.
  - Si queda por debajo del mínimo (20 USDT en testnet), se sube al mínimo.
  - Si entonces el riesgo, incluidas las comisiones, supera el **1,5 %** del capital, se abstiene.
  - El nocional nunca pasa del 50 % del capital.
- **Con 50 USDT y stops de 2,7–3,5 %:** se opera el mínimo (20–25 USDT), con un riesgo del 1,1–1,5 %
  (0,56–0,74 USDT). Con stops > ~3,5 %, se abstiene.
- **Pérdida máxima esperada por operación:** el riesgo calculado más el deslizamiento del stop. Un
  hueco de precio puede superarla; con 1× y margen aislado, la pérdida queda limitada a la posición.
- **Prohibido:** martingala (el tamaño nunca depende de resultados anteriores), apalancamiento > 1× y
  usar todo el capital en una posición.

## 6. Interruptores (suspensión)
| Condición | Acción |
|---|---|
| Pérdida realizada del día > 3 % del capital | Detener (requiere `resume` manual) |
| 4 pérdidas consecutivas | Detener |
| 5 errores de API seguidos | Detener |
| Deriva de reloj > 1 s | No opera en esa vela; al arrancar, detiene |
| Rechazo estructural (precisión, mínimo, margen) | Detener |
| Entrada parcial | Proteger con stop y detener |
| Stop ajeno en el exchange | Detener sin cerrar a ciegas |

Con el motor detenido, se sigue registrando el cierre de una posición conocida y se restaura su stop.

## 7. Reproducibilidad
- **Misma función de señal en backtest y motor:** `oracle.futures.strategies.tsmom`. La prueba
  `test_engine_reproduces_backtest_trades` comprueba operación a operación que el motor reproduce el
  backtest.
- **Configuración:** `config/live/oracle_live.example.yaml`.
- **Sin modelo de aprendizaje automático:** no hay versión de modelo ni calibración que publicar.

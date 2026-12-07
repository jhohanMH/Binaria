# Panel M009 en Android — guía de uso

**Enlace:** https://claude.ai/artifact/5WYjEKCnRZ5fM7wnFAChb3 («ORACLE · panel M009»). Es privado.
El panel M008 sigue en su enlace de siempre.

## Primera vez
1. Ábralo en la app de Claude.
2. Pulse «Permitir» cuando pida leer velas de Binance: solo `spot_klines`, lectura.
3. Acepte el almacenamiento del panel. Solo su cuenta lee y escribe sus registros.

## Qué hace cada sección
- **Señal en vivo:**
  - lee velas de 1 min de ETHUSDT spot cada 30 s;
  - **C13** solo puede dar señal a las HH:00 UTC (CALL si z15 ≤ −2, PUT si z15 ≥ +2);
  - **C25** muestra eventos base (|z5| ≥ 2); el filtro de su meta-modelo se resuelve al día
    siguiente;
  - **C20** no se calcula en el teléfono: solo T+1.
  - Cada señal se guarda **antes** de su vencimiento (15 min), si la página está abierta.
- **Registrar una operación DEMO:**
  - anote estrategia, hora de la señal, plataforma, tipo de precio, dirección, pago, precios de la
    plataforma y resultado;
  - **Tipo de precio:** «Mercado real» si la plataforma cotiza con precios externos; «OTC» si usa
    los suyos;
  - nunca registre dinero real: está deshabilitado.
- **Libro prospectivo:** el resultado de referencia con precios de Binance, calculado al día
  siguiente, con el monitor secuencial. Los estados posibles:
  - «EN_CURSO»;
  - «VENTAJA_SECUENCIAL»: evidencia suficiente en cualquier momento de parada;
  - «SIN_VENTAJA_SECUENCIAL».
- **ETH TREND:** estado de la auditoría independiente.
- **Comparación:** estrategias e hipótesis con su evidencia real.
- **Exportar:** «Copiar JSON» copia sus señales, sus operaciones demo y el resumen del libro, para
  pegarlo en ChatGPT o enviarlo a Claude.

## Actualizar
Pida a Claude: «actualiza el libro prospectivo M009 de ORACLE». Claude:
1. ejecuta `experiments/m009_binary_prospective.py` (datos de Binance del día anterior);
2. reconstruye el panel con `experiments/m009_build_dashboard.py`;
3. lo republica y publica el libro en GitHub.

## Límites
- **Plataformas:** ninguna está autorizada por la CMF en Chile para binarias. Practique solo en DEMO.
- **Divergencias:** el resultado en una plataforma OTC puede diferir del de Binance; por eso se
  registra aparte.
- **Sin acciones:** la página no envía órdenes, no conecta con plataformas de opciones y no transfiere
  fondos.

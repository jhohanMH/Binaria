# Manual de despliegue — motor ORACLE para Binance USDⓈ-M

> **Decisión vigente: NOT READY** (`docs/LAUNCH_DECISION.md`). La estrategia configurada no tiene una
> expectativa neta positiva demostrada. Use este manual solo con **paper, Testnet o Demo Trading**.
> El modo con dinero real está bloqueado por código. **No deposite dinero para esta estrategia.**

## 1. Qué es y qué no es

| | |
|---|---|
| Producto | Binance **USDⓈ-M Futures**, contrato **ETHUSDT perpetuo** (liquidado en USDT). No son opciones binarias ni spot |
| Estrategia | `FUT-TSMOM-ETH-1H`: una decisión al día (00:00 UTC), entrada a mercado, stop de 3 × ATR(24 h) en el exchange, salida por señal o stop (`docs/strategies/FUT-TSMOM-ETH-1H.md`) |
| Riesgo | Pérdida variable. La posición mínima de ETHUSDT (~20 USDT) supone un riesgo de 1,0–1,5 % de 50 USDT por operación; un hueco de precio puede superarlo |
| Lo que NO hace | No promete rentabilidad, no usa martingala ni más de 1× y no retira fondos (las claves no deben permitirlo). Nunca se ejecuta con dinero real sin certificado y confirmación explícita |

**Modos:**

| Modo | Mercado | Órdenes | Claves |
|---|---|---|---|
| `paper` | Real (datos públicos de Binance) | **Simuladas** en tu ordenador | No |
| `testnet` | Testnet de Binance Futures | Reales en el testnet | Del testnet |
| `demo` | Binance Demo Trading | Reales en Demo (dinero ficticio) | De Demo Trading |
| `live` | Producción | **Dinero real**: BLOQUEADO | — |

## 2. Requisitos del equipo
1. Windows, macOS o Linux, con el **reloj sincronizado** (NTP activado en el sistema). Con una deriva
   de más de 1 s, el motor no arranca.
2. Python 3.12 y [uv](https://docs.astral.sh/uv/).
3. Conexión desde un país y una cuenta **elegibles para futuros de Binance**. Compruebe los términos de
   Binance, cláusula «Eligibility». Si la API responde «restricted location» (HTTP 451), **no lo
   intente sortear**: el servicio no está disponible para esa ubicación.
4. Instalación:

```bash
git clone https://github.com/jhohanMH/Binaria.git
```

```bash
cd Binaria
```

```bash
uv sync
```

5. Comprobación pública sin claves (conectividad, filtros reales del símbolo y deriva del reloj):

```bash
uv run oracle-live check --venue live --symbol ETHUSDT
```

Anote `MIN_NOTIONAL`, `LOT_SIZE` y `PRICE_FILTER`. El motor los vuelve a leer en cada arranque.

## 3. Configurar Binance Demo Trading (recomendado para probar)
Según la documentación de Binance consultada el 2026-12-06 (la interfaz puede cambiar):
1. Inicie sesión en Binance y abra **Demo Trading** (demo.binance.com) → **Futures**.
2. Abra **API Management** dentro de Demo Trading y cree una clave **HMAC**.
3. **Permisos mínimos:** lectura y futuros. **Nunca** active retiros ni transferencias. Restrinja la
   clave a la IP de su equipo si la interfaz lo permite.
4. Guarde la clave y el secreto en un gestor de contraseñas. **No los pegue nunca** en chats, correos,
   incidencias ni archivos del repositorio.
5. Cárguelos solo en la sesión de la terminal.

Linux o macOS (el secreto no queda en el historial):

```bash
read -rs ORACLE_BINANCE_API_KEY && export ORACLE_BINANCE_API_KEY
```

```bash
read -rs ORACLE_BINANCE_API_SECRET && export ORACLE_BINANCE_API_SECRET
```

Windows PowerShell:

```powershell
$env:ORACLE_BINANCE_API_KEY = Read-Host -MaskInput "API key"
$env:ORACLE_BINANCE_API_SECRET = Read-Host -MaskInput "API secret"
```

**Alternativa: Testnet de futuros** (testnet.binancefuture.com). Cree allí sus claves y use
`--mode testnet`. Los precios del testnet no son los del mercado real.

**URLs que usa el motor:**

| Venue | REST | WebSocket |
|---|---|---|
| Demo | `https://demo-fapi.binance.com` | `wss://demo-fstream.binance.com` |
| Testnet | `https://testnet.binancefuture.com` | `wss://fstream.binancefuture.com` |
| Producción | `https://fapi.binance.com` | `wss://fstream.binance.com` |

Si Binance cambia la ruta de un WebSocket, el motor sigue recibiendo velas por REST con unos 15 s de
retraso. Puede corregir la URL en `ws_urls` del archivo de configuración.

## 4. Valores a usar
`config/live/oracle_live.example.yaml`, sin secretos. Si quiere cambiar algo, cópielo a
`config/live/oracle_live.yaml` y páselo con `--config`.

| Parámetro | Valor | Motivo |
|---|---|---|
| `symbol` | ETHUSDT | BTCUSDT es incompatible con 50 USDT (mínimo de 50 USDT) |
| `capital_usdt` | 50 | Dimensiona con min(saldo, 50) aunque la cuenta tenga más |
| `sizing.risk_frac` / `max_risk_frac` | 0,01 / 0,015 | Riesgo objetivo del 1 %; se abstiene por encima del 1,5 % |
| `sizing.leverage` | 1 | El motor fija 1× y margen aislado al arrancar |
| `sizing.max_notional_frac` | 0,5 | Nunca más de la mitad del capital en una posición |
| `breakers.*` | 3 % diario, 4 pérdidas seguidas, 5 errores de API, 1 s de reloj, 120 s de retraso | Interruptores (§8) |

**Modo de posición:** la cuenta debe estar en **modo único (One-way)**, no en cobertura (Hedge). Si no,
el motor se detiene al arrancar.

## 5. Autoprueba en Demo (hágala antes de cualquier ejecución continua)
Con la cuenta Demo sin posición ni órdenes en ETHUSDT:

```bash
uv run oracle-live selftest --mode demo
```

**Qué hace:** abre y cierra una posición mínima de ETHUSDT (≈ 20 USDT de nocional, dinero de demo).
Recorre el ciclo completo con el mismo código del motor:
- señal, validación, dimensionamiento, orden, confirmación y stop;
- reinicio del proceso con restauración del stop;
- cierre, registro y conciliación del PnL con el historial de ingresos de Binance.

**Pruebas de fallo que deben ser rechazadas sin efectos:** precisión, nocional mínimo, reduce-only
sin posición, stop que se dispararía al instante, respuesta de orden perdida (sin duplicar la
posición) y vela duplicada.

El informe queda en `data/live/demo/selftest-<fecha>/selftest_report.json` y debe terminar en
«Resultado: SUPERADA». Si algo falla, la autoprueba cierra lo que abrió. Si no puede, lo indica
(«CIERRE MANUAL NECESARIO»).

## 6. Arrancar, observar y detener

```bash
uv run oracle-live run --mode demo
```

En otra terminal, abra el panel (solo lectura) en http://127.0.0.1:8765:

```bash
uv run oracle-live dashboard --mode demo
```

**Qué muestra el panel:**
- estrategia y señal actual (LARGO / CORTO / FUERA), con dirección, entrada, stop y objetivo (no hay:
  sale por señal o stop);
- cantidad, riesgo monetario y estado (conectado, desconectado o DETENIDO con su motivo);
- PnL realizado y no realizado, comisiones y funding;
- capital, drawdown e historial de operaciones con su curva;
- conexión (WebSocket, reconexiones, deriva del reloj) y eventos recientes.

Resumen en texto:

```bash
uv run oracle-live status --mode demo
```

**Detener:** Ctrl+C en la terminal del motor. **La posición, si la hay, sigue abierta y protegida por
su stop en Binance.** Al volver a arrancar, el motor la concilia y restaura el stop si falta.

**Cerrar todo de inmediato** (cancelar órdenes y cerrar la posición):

```bash
uv run oracle-live flatten --mode demo --yes
```

**Archivos locales (no versionados):**
- estado: `data/live/<modo>/state.json`;
- diario de eventos: `data/live/<modo>/journal.jsonl`;
- estado del feed: `data/live/<modo>/feed.json`.

## 7. Verificar una posición en Binance
En la web o la app (Demo Trading → Futures → ETHUSDT):
1. **Positions:** tamaño (p. ej., 0,015 ETH), precio de entrada, margen **Isolated** y apalancamiento
   **1x**. Deben coincidir con «Posición», «Entrada» y «Cantidad» del panel.
2. **Open Orders → Conditional (stop):** una orden **Stop Market** de cierre total («Close
   Position»), disparada por **Mark Price**, al precio de «Stop» del panel.
3. **Trade History / Transaction History:** comisiones, PnL realizado y funding. El motor calcula el
   resultado de cada operación con ese mismo historial.

Si no coinciden, ejecute `oracle-live status`. El motor se detiene solo ante una posición que no
reconoce.

## 8. Fallos y qué hacer

| Síntoma (panel o diario) | Causa | Acción |
|---|---|---|
| `DETENIDO: deriva de reloj` | Reloj del sistema desincronizado | Active la sincronización NTP y reinicie |
| `DETENIDO: posición desconocida` | Hay una posición que el motor no abrió | Ciérrela o revísela en Binance. Después: `oracle-live resume --mode demo --note "..."` |
| `DETENIDO: N pérdidas consecutivas` / `pérdida diaria` | Interruptor de riesgo | Revise el diario. Reanude solo si lo decide conscientemente (`resume`) |
| `DETENIDO: rechazo estructural -1111/-4164/-2019` | Precisión, mínimo o margen | Compare los filtros con `check` y revise el saldo |
| `DETENIDO: modo cobertura` | Cuenta en Hedge Mode | Cámbiela a One-way en Binance (sin posiciones abiertas) |
| `DETENIDO: stop ajeno` | Hay un stop manual en ETHUSDT | Cancélelo o gestiónelo a mano antes de reanudar |
| `DETENIDO: entrada parcial` | La orden a mercado no se completó | La parte ejecutada tiene stop: revise y decida |
| «WebSocket caído» | Red o URL | Reconexión automática con espera de hasta 60 s; mientras, las velas llegan por REST |
| `late_bar_no_trade` | La vela llegó tarde (> 120 s) | No opera en esa vela, por diseño |
| Error de clave inválida o sin permisos (p. ej., -2015) | Clave mal copiada, IP no autorizada o sin permiso de futuros | Revise la clave en API Management |
| HTTP 451 «restricted location» | Ubicación no elegible | **No usar VPN para sortearlo.** El servicio no está disponible allí |

## 9. Qué cambia con dinero real (hoy BLOQUEADO)
`oracle-live run --mode live` exige **todo** lo siguiente:
1. `config/live/READINESS_CERTIFICATE.json` con `READY_FOR_LIVE_PILOT` para **esta misma**
   estrategia. Hoy no existe: la decisión es NOT READY.
2. La variable `ORACLE_LIVE_CONFIRM` con la frase exacta de `src/oracle/live/gate.py`.
3. Claves de **producción** distintas de las de Demo: lectura y futuros, **sin retiros**, con
   restricción de IP.

Si algún día se emitiera el certificado, además:
- verifique en la app de producción:
  - sus comisiones reales (Fee Rate; con descuento BNB la comisión se paga en BNB);
  - el nocional mínimo de ETHUSDT;
  - el intervalo de funding;
- deposite solo el capital que esté dispuesto a perder entero (50 USDT);
- autorice la primera operación de forma manual.

El motor no puede retirar fondos ni aumentar el apalancamiento por sí mismo.

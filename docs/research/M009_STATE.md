# Misión 009 — Plan y punto de control (ingeniería inversa del proyecto)

**Inicio:** 2026-12-07.

**Estado (cierre de la misión, 2026-12-07):** entregables publicados (`M009_REPORT.md`, DEC-045).
- **Para retomar:**
  - actualizar el libro binario a diario (T+1) con `experiments/m009_binary_prospective.py`, luego
    `experiments/m009_build_dashboard.py`, republicar el panel 5WYjEKCnRZ5fM7wnFAChb3 y hacer commit;
  - puntos de control binarios: 2027-03-07 y 2027-06-07.
- **Pendientes exactos:** `M009_REPORT.md` §6.

## Paquetes recibidos (originales sin modificar; extraídos fuera del repo en `/home/user/m009_pkgs/`)

| Paquete | SHA-256 | Bytes |
|---|---|---|
| ETH_TREND_v8_3_binance_directo.zip | 7b778c5d10441f94ad721e88fb75e0bd0508d6a1f8ea3d13c42d6f0c22e0965e | 169.509 |
| ETH_GRID_v61_ajustes_en_codigo.zip | 9a7d6b7d4ac9c5dc2cdb5666901064ec27fa01826a42db8a7e2ab4a149f22222 | 39.999 |
| ETH_TREND_v8_entrega.zip | 263f5633e2adf27b1ce6718d5dbb890a75ee332e311066d9b9ddcc6c17942bf3 | 91.872 |
| ETH_TREND_v8_1_autopsia.zip | f5eefc37b2ddf927e31df90b20f99e6340f714f65dea381529e49ed3dd0cf97c | 79.975 |
| BTC_ETH_perpetuo_2022-2025.zip (subido antes; AUD-0006) | 744c4156b8573ecde0f432e24133c3f37c40d812736e09fbbe4968bf12a0eea6 | 18.260.109 |

- **Reglas de seguridad:**
  - no se ejecuta `INSTALAR.sh` ni ningún código con claves o red de órdenes;
  - no se hace la prueba de compraventa real;
  - las pruebas del paquete solo corren si son sin red y con simuladores.

## Líneas y orden
- **A — Recuperación binaria:**
  - C13, C25 y C20 desde `experiments/candidates/EXP-0006_candidates.json` y `src/oracle/lab/features.py`;
  - plataformas desde Chile;
  - recolector prospectivo con registro antes del resultado y análisis secuencial;
  - panel Android de señales y registro demo.
- **B — ETH TREND:**
  - linaje v6.1 → diagnóstico de ejecución → v8 → autopsia → v8.1 → v8.3;
  - reproducción independiente con datos autorizados, funding, comisiones y deslizamiento;
  - Spot real frente a Futuros;
  - auditoría del software (cero escrituras en Binance).
- **C — Discovery Engine:**
  - registro maestro de experimentos;
  - base forense de operaciones (esquema unificado);
  - importación de las 153 operaciones de v8 y de su autopsia;
  - controles aleatorios equiparados;
  - H1-H5 registradas como hipótesis de descubrimiento.

## Entregables
- `docs/research/M009_REPORT.md`
- `BINARY_RECOVERY.md`
- `ETH_TREND_AUDIT.md`
- `DISCOVERY_ENGINE.md`
- `TRADE_FORENSICS.md`
- `docs/M009_ANDROID_GUIDE.md`
- paquete para ChatGPT

## Próximo paso
- Oleada 1:
  - agente de inventario del linaje ETH;
  - agente de plataformas binarias en Chile;
  - el director recupera C13, C25 y C20.

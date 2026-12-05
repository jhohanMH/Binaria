# Política de riesgo

## Principios
1. **Sin dinero real.** No existe código de ejecución. `risk.yaml` con `live_trading_enabled: true` hace fallar la carga de la configuración. Activarla requerirá autorización explícita posterior del usuario, verificaciones técnicas, contractuales y regulatorias, y un cambio de código revisado.
2. **Controles externos y deterministas.** Los límites viven en `config/risk.yaml`, se validan al cargar y ningún modelo puede modificarlos.
3. **Prohibido:** martingala, duplicar tras pérdidas, recuperación forzada, señales obligatorias y aumentos automáticos de riesgo. Solo se admiten `stake_policy` `FIXED_UNIT` o `FIXED_FRACTION`; cualquier clave desconocida (p. ej. `martingale_multiplier`) es un error de configuración (probado en `tests/test_config.py`).
4. **La abstención es la salida por defecto** cuando falta evidencia, el pago es insuficiente, los datos son malos o el contrato no está verificado.
5. **Datos con calidad FAIL siempre bloquean** (`halt_on_data_quality` debe incluir FAIL).
6. **Contratos no verificados bloquean** el cálculo de expectativa (`TieRule.UNVERIFIED`).

## Parámetros actuales (`config/risk.yaml`)
| Parámetro | Valor | Nota |
|---|---|---|
| live_trading_enabled | false | No modificable en esta versión |
| stake_policy | FIXED_UNIT | Sin escalado tras pérdidas |
| stake_units | 1.0 | Unidad de simulación |
| max_daily_loss_units | 10 | Corte diario (aplicación en la Fase 6) |
| max_open_positions | 3 | Exposición simultánea |
| max_consecutive_losses_halt | 8 | Parada por racha (revisión, no recuperación) |
| min_payout_net | 0.70 | Por debajo no se evalúa ninguna señal |

## Aplicación
- **Hoy:** validación de configuración (Fase 1).
- **Fase 6:** módulo `risk/` determinista (límites, cortacircuitos por degradación del modelo, desconexión o datos defectuosos) con pruebas propias, aplicado también al paper trading.

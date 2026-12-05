# Borrador de especificación matemática — H-001 … H-014

**Estado:** BORRADOR v0 (2026-12-05). **No registrado**; puede cambiar sin coste metodológico hasta el registro. Al registrar, cada definición se congela con su hash en `registry.jsonl`. No se ha mirado ningún dato de desarrollo para redactarlo; las variables proceden de `src/oracle/features/`.

## Elementos comunes (aplican a todas)
- **Activos y segmentos:** BTCUSDT y ETHUSDT spot; horizontes h ∈ {60, 300, 900} s. Cada hipótesis × activo × horizonte es una prueba. Familia prevista m ≈ 90 (14 hipótesis + ablaciones).
- **Velas base de las variables:** 1 min (o 1 s agregadas a 1 min si se adopta DEC-027). Variables de la última vela **cerrada**: `available_at ≤ decision_ts`.
- **Decisión:** al cierre de cada vela en la que se cumple la condición (señal); sin señal, ABSTENERSE.
- **Contrato de referencia:** pendiente de DEC-027 (LAST_STRICT / FIRST_SECONDS) frente a DEC-007. Latencia nominal 1 s; puerta DEC-024 obligatoria (latencias {0,5; 1; 2; 5} s y referencias último negociado, mediana 1 s y VWAP 5 s).
- **Separación de señales:** se descartan las señales a menos de h segundos de la anterior del mismo segmento. Así las operaciones no se solapan (DEFF ≈ 1 por solapamiento) y la autocorrelación residual se estima en entrenamiento.
- **Estadístico y aceptación:**
  - prueba binomial exacta unilateral sobre operaciones no empatadas, H0: p ≤ 1/(1+r) con r = 0,80, nivel α/m;
  - límite inferior del IC al 95 % de la EV por bootstrap de bloques > 0;
  - superar la puerta DEC-024;
  - n efectivo ≥ n estable de EXP-0002 para su m.
- **Particiones:** desarrollo 2022-01-01 … 2025-12-31 (o hasta 2025-02-18 con velas de 1 s) excluyendo el sandbox; walk-forward con purga y embargo; holdout histórico y prueba prospectiva solo al final.
- **Dirección esperada:** se declara en cada una (prueba unilateral).

## Definiciones

| Id | Condición de señal en la vela t (todas con variables ≤ t) | Dirección | Parámetros a fijar |
|---|---|---|---|
| H-001 | `p_hammer_shape` ∧ `r_drop_depth` ≥ d₁ ∧ `r_drop_accel` < 0 ∧ `r_recovery_bars` ≤ 1 (el martillo es la vela del mínimo o la siguiente) | CALL | d₁, W, umbrales de forma |
| H-002 | `p_hammer_shape` ∧ `r_drop_depth` ≥ d₁ ∧ `r_speed_ratio` ≥ s₁ | CALL | d₁, s₁, W |
| H-003 | `p_bullish_engulfing` ∧ `low_{t−1}` < min(low en [t−k−1, t−2]) ∧ `close_t` > ese mínimo (falsa ruptura de soporte) | CALL | k |
| H-004 | `p_bearish_engulfing` ∧ `m_roc_n` en t−1 > 0 ∧ `m_accel_n` en t−1 < 0 (subida que se agota) | PUT | n |
| H-005 | `high_t` ≥ max(high en [t−k, t−1]) − ε·atr ∧ `close_t` < `open_t` ∧ `c_upper_wick` ≥ u·rango ∧ `m_macd_hist_t` < `m_macd_hist_{t−1}` | PUT | k, ε, u |
| H-006 | `low_t` ≤ min(low en [t−k, t−1]) + ε·atr ∧ `close_t` > `open_t` ∧ `v_vol_ratio` ≥ e₁ (expansión) | CALL | k, ε, e₁ |
| H-007 | `v_vol_ratio_{t−1}` ≤ c₁ (compresión) ∧ \|`f_logret_t`\| ≥ z·`v_rv_long`/√long (expansión) ; dirección = signo(`f_logret_t`) | según signo | c₁, z |
| H-008 | `close_t` > max(high en [t−k, t−1]) ∧ volumen relativo `volume_t`/media(volumen, n) ≥ v₁ (y simétrica bajista) | según ruptura | k, n, v₁ |
| H-009 | `f_logret_t` ≤ −z·`v_rv_long`/√long (caída anormal) | CALL | z |
| H-010 | Comparación de modelos: P(CALL_WIN) ~ `r_drop_depth` + `r_recovery_speed` frente a + `r_speed_ratio`; la hipótesis es que el término de cociente mejora la log-loss fuera de muestra | — (predictiva, no regla) | W; especificación del modelo |
| H-011 | H-001/H-002/H-009 condicionadas por régimen (tendencia, lateral, alta volatilidad) detectado sin información futura. **Requiere el módulo de regímenes**, aún no construido | según la hipótesis base | definición de régimen |
| H-012 | Comparación: patrones de 3 velas (`p_morning_star`, `p_three_white_soldiers` y simétricos) frente a su última vela aislada. La hipótesis es que la secuencia mejora la tasa de acierto con la misma vela final | según patrón | — |
| H-013 | Para una regla fija (p. ej. H-009), heterogeneidad de la tasa de acierto por franja UTC (`t_hour_utc` agrupada en 4 sesiones); prueba de homogeneidad χ² con corrección | — | agrupación horaria |
| H-014 | Ablación: modelo con variables de contexto (volatilidad, estructura, régimen) frente a solo patrones de vela; la hipótesis es que el contexto aporta más mejora de log-loss que los patrones | — | familia de modelos |
| H-015 | **Bloqueada** (OTC sin datos legítimos) | — | — |

## Pendiente antes de registrar
1. Decidir DEC-027 (contrato estricto) y publicarlo.
2. Fijar valores numéricos de los parámetros **por razonamiento previo o literatura, nunca mirando el desarrollo**. Si hace falta ajustarlos, solo en los pliegues de entrenamiento y contando cada configuración como prueba.
3. Construir el módulo de regímenes (H-011) y el de volumen relativo (H-008).
4. Calcular n requerido por segmento y frecuencia esperada de señales para descartar a priori las hipótesis inviables por potencia.

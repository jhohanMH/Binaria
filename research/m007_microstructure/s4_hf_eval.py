"""M007 · Agente 2 — Paso 4: poder predictivo de OFI, desequilibrio L1, microprecio y agresión
tomadora sobre el movimiento futuro del mid (rejilla de 1 s, 2023-10-02 … 2023-10-29).

Diseño (fijado antes de mirar resultados):
- Variables CAUSALES en el segundo s (solo eventos con t < s+1):
  OFI_w (w = 1, 10, 60, 300 s; CKS-2014 normalizado por la profundidad L1 media de 30 min),
  QI = (qb−qa)/(qb+qa), MPD = microprecio − mid (pb), TI_w (w = 10, 60, 300, 900 s; desequilibrio
  de volumen tomador), SVN_w (volumen firmado / volumen medio de 1 h), persistencia
  PERS_OFI / PERS_TI = media del signo de los 10 últimos minutos, y como control RET_w (pasado).
- Objetivo: R_h = 1e4·ln(mid_{s+h}/mid_s), h = 10, 60, 300, 900, 3600 s (latencia 0: cota
  superior de lo explotable; variante con 1 s de latencia para h = 10 s).
- División cronológica: AJUSTE 2023-10-02 … 10-15 / EVALUACIÓN 2023-10-16 … 10-29; se purgan del
  ajuste las filas cuyo objetivo entra en la evaluación.
- Métricas en EVALUACIÓN con coeficientes/umbrales del AJUSTE: R² fuera de muestra (referencia
  0), IC de Spearman, media condicionada del objetivo en el decil superior/inferior (y colas del
  1 % y 0,1 %), frente al umbral de coste. IC 95 % por bootstrap de días.
- Modelos combinados: MCO con todas las variables y LightGBM (control no lineal).

Salidas: data/derived/m007_microstructure/hf_eval_{SYM}.json y preds_{SYM}.parquet (evaluación).
Ejecutar: cd /home/user/ORACLE && uv run --no-sync python research/m007_microstructure/s4_hf_eval.py
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import lightgbm as lgb
import numpy as np
import polars as pl
from scipy.stats import norm, spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DERIVED  # noqa: E402

SYMBOLS = ["ETHUSDT", "SOLUSDT"]
D0, D1 = date(2023, 10, 2), date(2023, 10, 29)
SPLIT = date(2023, 10, 16)  # primer día de EVALUACIÓN
HORIZONS = [10, 60, 300, 900, 3600]
TAKER_FEE_BPS, MAKER_FEE_BPS, SLIP_BPS = 5.0, 2.0, 1.0
WARMUP = 3600
RNG = np.random.default_rng(20261206)
TAILS = {"d10": 0.10, "p1": 0.01, "p01": 0.001}


# ----------------------------------------------------------------------------- utilidades
def roll_sum(x: np.ndarray, w: int) -> np.ndarray:
    c = np.concatenate([[0.0], np.cumsum(x, dtype=np.float64)])
    out = np.full(x.shape[0], np.nan)
    out[w - 1:] = c[w:] - c[:-w]
    return out


def lag(x: np.ndarray, k: int) -> np.ndarray:
    out = np.full_like(x, np.nan, dtype=np.float64)
    if k == 0:
        return x.astype(np.float64)
    out[k:] = x[:-k]
    return out


def lead(x: np.ndarray, k: int) -> np.ndarray:
    out = np.full_like(x, np.nan, dtype=np.float64)
    out[:-k] = x[k:]
    return out


def load(sym: str) -> pl.DataFrame:
    parts = []
    d = D0
    while d <= D1:
        parts.append(pl.read_parquet(DERIVED / "hf" / f"grid_{sym}_{d.isoformat()}.parquet"))
        d += timedelta(days=1)
    df = pl.concat(parts).sort("sec")
    s = df["sec"].to_numpy()
    assert np.all(np.diff(s) == 1), "rejilla de 1 s no contigua"
    return df


def build(df: pl.DataFrame) -> tuple[dict[str, np.ndarray], dict[int, np.ndarray], dict[str, np.ndarray]]:
    bid, ask = df["bid"].to_numpy(), df["ask"].to_numpy()
    bq, aq = df["bq"].to_numpy(), df["aq"].to_numpy()
    ofi = df["ofi"].to_numpy().astype(np.float64)
    buy, sell = df["buy_qty"].to_numpy(), df["sell_qty"].to_numpy()
    valid = df["valid"].to_numpy()
    mid = (bid + ask) / 2.0
    lm = np.log(mid)
    spread_bps = (ask - bid) / mid * 1e4
    depth = (bq + aq) / 2.0
    depth30 = roll_sum(depth, 1800) / 1800.0
    vol1h = roll_sum(buy + sell, 3600) / 3600.0  # volumen medio por segundo, última hora
    F: dict[str, np.ndarray] = {}
    for w in (1, 10, 60, 300):
        F[f"OFI_{w}"] = roll_sum(ofi, w) / depth30
    F["QI"] = (bq - aq) / (bq + aq)
    micro = (ask * bq + bid * aq) / (bq + aq)
    F["MPD_bps"] = (micro - mid) / mid * 1e4
    for w in (10, 60, 300, 900):
        b_, s_ = roll_sum(buy, w), roll_sum(sell, w)
        tot = b_ + s_
        with np.errstate(invalid="ignore", divide="ignore"):
            F[f"TI_{w}"] = np.where(tot > 0, (b_ - s_) / tot, 0.0)
            F[f"SVN_{w}"] = (b_ - s_) / (w * vol1h)
    o60, t60 = roll_sum(ofi, 60), F["TI_60"]
    F["PERS_OFI"] = np.mean([np.sign(lag(o60, 60 * k)) for k in range(10)], axis=0)
    F["PERS_TI"] = np.mean([np.sign(lag(t60, 60 * k)) for k in range(10)], axis=0)
    for w in (10, 60, 300, 900):
        F[f"RET_{w}"] = (lm - lag(lm, w)) * 1e4
    Y = {h: (lead(lm, h) - lm) * 1e4 for h in HORIZONS}
    Y_lat1 = (lead(lm, 11) - lead(lm, 1)) * 1e4  # h = 10 s con 1 s de latencia
    inval = (~valid).astype(np.float64)
    aux = {"mid": mid, "spread_bps": spread_bps, "valid": valid, "inval": inval,
           "Y10_lat1": Y_lat1, "sec": df["sec"].to_numpy(), "bid": bid, "ask": ask,
           "bq": bq, "aq": aq, "ofi_raw": ofi, "buy": buy, "sell": sell}
    return F, Y, aux


def usable_mask(aux: dict[str, np.ndarray], h: int) -> np.ndarray:
    """Sin segundos inválidos en [s−1800, s+h] y con calentamiento."""
    inval = aux["inval"]
    back = roll_sum(inval, 1801)  # [s−1800, s]
    fwd = lead(roll_sum(inval, h + 1), h)  # [s, s+h]
    n = inval.shape[0]
    m = (back == 0) & (fwd == 0)
    m[:WARMUP] = False
    m[n - h:] = False
    return m


def oos_r2(y: np.ndarray, yhat: np.ndarray) -> float:
    return float(1.0 - np.sum((y - yhat) ** 2) / np.sum(y ** 2))


def tail_moves(sig_fit: np.ndarray, sig_ev: np.ndarray, y_ev: np.ndarray,
               day_ev: np.ndarray) -> dict[str, dict[str, float]]:
    """Movimiento medio del objetivo en las colas (umbrales del ajuste) y su IC por días."""
    out: dict[str, dict[str, float]] = {}
    for name, q in TAILS.items():
        hi, lo = np.quantile(sig_fit, 1 - q), np.quantile(sig_fit, q)
        top, bot = sig_ev >= hi, sig_ev <= lo
        if top.sum() < 20 or bot.sum() < 20 or hi == lo:
            out[name] = {"n_top": int(top.sum()), "n_bot": int(bot.sum())}
            continue
        mt, mb = float(y_ev[top].mean()), float(y_ev[bot].mean())
        g = np.where(top, y_ev, np.where(bot, -y_ev, np.nan))
        days = np.unique(day_ev)
        sums = np.array([np.nansum(g[day_ev == d]) for d in days])
        cnts = np.array([np.sum(np.isfinite(g[day_ev == d])) for d in days])
        boots = []
        for _ in range(2000):
            idx = RNG.integers(0, days.size, days.size)
            c = cnts[idx].sum()
            if c > 0:
                boots.append(sums[idx].sum() / c)
        lo95, hi95 = np.percentile(boots, [2.5, 97.5])
        out[name] = {
            "thr_lo": float(lo), "thr_hi": float(hi),
            "share_top": float(top.mean()), "share_bot": float(bot.mean()),
            "mean_top_bps": mt, "mean_bot_bps": mb,
            "gross_per_trade_bps": float(np.nanmean(g)),
            "gross_ci95": [float(lo95), float(hi95)],
            "hit_rate": float(np.nanmean(g > 0)),
        }
    return out


def main() -> None:
    syms = sys.argv[1:] or SYMBOLS
    for sym in syms:
        t_start = datetime.now(UTC)
        df = load(sym)
        F, Y, aux = build(df)
        sec = aux["sec"]
        day = (sec // 86400).astype(np.int64)
        split_sec = int(datetime(SPLIT.year, SPLIT.month, SPLIT.day, tzinfo=UTC).timestamp())
        masks = {h: usable_mask(aux, h) for h in HORIZONS}
        ev = sec >= split_sec
        fit_base = sec < split_sec
        fits = {h: fit_base & (sec + h < split_sec) for h in HORIZONS}  # purga
        names = list(F)
        out: dict[str, object] = {"symbol": sym, "fit": [D0.isoformat(), (SPLIT - timedelta(days=1)).isoformat()],
                                  "eval": [SPLIT.isoformat(), D1.isoformat()]}
        # ---------------------------------------------------------------- descriptivos
        desc: dict[str, object] = {
            "seconds": int(sec.size),
            "seconds_invalid": int(aux["inval"].sum()),
            "mean_spread_bps": float(np.nanmean(aux["spread_bps"])),
            "median_spread_bps": float(np.nanmedian(aux["spread_bps"])),
            "share_seconds_spread_1tick": None,
            "mid_first": float(aux["mid"][0]), "mid_last": float(aux["mid"][-1]),
        }
        tick = np.nanmin(np.diff(np.unique(np.round(aux["bid"][:200000], 8))))
        desc["tick_inferred"] = float(tick)
        desc["share_seconds_spread_1tick"] = float(np.nanmean((aux["ask"] - aux["bid"]) <= tick * 1.0001))
        sd = {}
        for h in HORIZONS:
            y = Y[h][masks[h]]
            sd[h] = {"std_bps": float(np.std(y)), "mean_abs_bps": float(np.mean(np.abs(y))),
                     "p90_abs_bps": float(np.percentile(np.abs(y), 90)),
                     "p99_abs_bps": float(np.percentile(np.abs(y), 99))}
        desc["target_dispersion"] = sd
        hurdle_min = 2 * TAKER_FEE_BPS + float(np.nanmean(aux["spread_bps"]))
        hurdle_std = 2 * TAKER_FEE_BPS + 2 * SLIP_BPS + float(np.nanmean(aux["spread_bps"]))
        desc["hurdle_taker_min_bps"] = hurdle_min
        desc["hurdle_taker_std_bps"] = hurdle_std
        desc["hurdle_maker_fees_bps"] = 2 * MAKER_FEE_BPS
        ez = float(norm.pdf(norm.ppf(0.9)) / 0.1)  # E[z | decil superior] normal ≈ 1,755
        desc["required_ic_taker_normal_approx"] = {
            h: hurdle_min / (ez * sd[h]["std_bps"]) for h in HORIZONS}
        desc["required_ic_maker_fees_normal_approx"] = {
            h: 2 * MAKER_FEE_BPS / (ez * sd[h]["std_bps"]) for h in HORIZONS}
        # contemporáneo (validación CKS)
        cont = {}
        for w in (10, 60, 300):
            r = F[f"RET_{w}"]
            x = F[f"OFI_{w}"]
            m = masks[10] & np.isfinite(r) & np.isfinite(x)
            cont[w] = {"r2_ofi": float(np.corrcoef(x[m], r[m])[0, 1] ** 2),
                       "r2_ti": float(np.corrcoef(F[f"TI_{w}"][m], r[m])[0, 1] ** 2)}
        desc["contemporaneous_r2"] = cont
        # persistencia (autocorrelación de OFI y TI por minuto)
        m1 = sec % 60 == 59
        ofi_min = F["OFI_60"][m1]
        ti_min = F["TI_60"][m1]
        ac = {}
        for name_, s_ in (("OFI_1min", ofi_min), ("TI_1min", ti_min)):
            s_ = s_[np.isfinite(s_)]
            ac[name_] = {k: float(np.corrcoef(s_[:-k], s_[k:])[0, 1]) for k in (1, 2, 5, 10, 30, 60)}
        desc["autocorr_by_lag_minutes"] = ac
        out["descriptive"] = desc
        # ---------------------------------------------------------------- univariante
        out["univariate"] = _univariate(F, Y, masks, fits, ev, day)
        out["univariate_lat1_h10"] = {
            nm: _one(F[nm], aux["Y10_lat1"], masks[10] & np.isfinite(aux["Y10_lat1"]), fits[10], ev, day)
            for nm in ("OFI_1", "OFI_10", "QI", "MPD_bps", "TI_10", "SVN_10")}
        # ---------------------------------------------------------------- combinados
        X = np.column_stack([F[nm] for nm in names])
        comb: dict[str, dict[int, object]] = {"OLS": {}, "LGBM": {}}
        preds = {"sec": sec[ev]}
        for h in HORIZONS:
            m = masks[h] & np.all(np.isfinite(X), axis=1) & np.isfinite(Y[h])
            mf, me = m & fits[h], m & ev
            mu, sdv = X[mf].mean(axis=0), X[mf].std(axis=0)
            sdv[sdv == 0] = 1.0
            Zf, Ze = (X[mf] - mu) / sdv, (X[me] - mu) / sdv
            A = np.column_stack([np.ones(Zf.shape[0]), Zf])
            coef, *_ = np.linalg.lstsq(A, Y[h][mf], rcond=None)
            pf = A @ coef
            pe = np.column_stack([np.ones(Ze.shape[0]), Ze]) @ coef
            comb["OLS"][h] = _metrics(pf, Y[h][mf], pe, Y[h][me], day[me])
            comb["OLS"][h]["coef_std_units"] = dict(zip(["const", *names], map(float, coef), strict=True))
            full = np.full(sec.size, np.nan)
            full[me] = pe
            preds[f"ols_{h}"] = full[ev]
            # LightGBM: submuestreo 1/5 del ajuste; parada temprana con los 3 últimos días del ajuste
            idx = np.where(mf)[0][::5]
            cut = split_sec - 3 * 86400
            tr, va = idx[sec[idx] < cut - h], idx[sec[idx] >= cut]
            params = {"objective": "regression", "learning_rate": 0.05, "num_leaves": 31,
                      "min_data_in_leaf": 500, "feature_fraction": 0.8, "bagging_fraction": 0.8,
                      "bagging_freq": 1, "lambda_l2": 10.0, "verbose": -1, "num_threads": 4,
                      "seed": 7}
            dtr = lgb.Dataset(X[tr], Y[h][tr])
            dva = lgb.Dataset(X[va], Y[h][va], reference=dtr)
            bst = lgb.train(params, dtr, num_boost_round=600, valid_sets=[dva],
                            callbacks=[lgb.early_stopping(50, verbose=False)])
            pf2 = bst.predict(X[mf], num_iteration=bst.best_iteration)
            pe2 = bst.predict(X[me], num_iteration=bst.best_iteration)
            comb["LGBM"][h] = _metrics(pf2, Y[h][mf], pe2, Y[h][me], day[me])
            comb["LGBM"][h]["best_iteration"] = int(bst.best_iteration)
            full2 = np.full(sec.size, np.nan)
            full2[me] = pe2
            preds[f"lgbm_{h}"] = full2[ev]
            print(sym, h, "OLS ic", round(comb["OLS"][h]["ic_eval"], 4), "LGBM ic",
                  round(comb["LGBM"][h]["ic_eval"], 4), flush=True)
        out["combined"] = comb
        out["feature_names"] = names
        out["runtime_s"] = (datetime.now(UTC) - t_start).total_seconds()
        # predicciones y estado L1 de la evaluación para la simulación maker
        pr = pl.DataFrame(preds).with_columns(
            pl.Series("bid", aux["bid"][ev]), pl.Series("ask", aux["ask"][ev]),
            pl.Series("bq", aux["bq"][ev]), pl.Series("aq", aux["aq"][ev]),
            pl.Series("valid", aux["valid"][ev]),
            pl.Series("OFI_10", F["OFI_10"][ev]), pl.Series("QI", F["QI"][ev]),
            pl.Series("TI_60", F["TI_60"][ev]),
        )
        pr.write_parquet(DERIVED / f"preds_{sym}.parquet")
        # umbrales del AJUSTE para las predicciones (colas), usados por la simulación maker
        thr = {}
        for h in HORIZONS:
            for mdl in ("OLS", "LGBM"):
                thr[f"{mdl}_{h}"] = comb[mdl][h]["fit_quantiles"]
        out["fit_prediction_quantiles"] = thr
        (DERIVED / f"hf_eval_{sym}.json").write_text(json.dumps(out, indent=1, default=float) + "\n", "utf-8")
        print(sym, "ok", out["runtime_s"], flush=True)


def _one(x: np.ndarray, y: np.ndarray, m: np.ndarray, fit: np.ndarray, ev: np.ndarray,
         day: np.ndarray) -> dict[str, object]:
    m = m & np.isfinite(x) & np.isfinite(y)
    mf, me = m & fit, m & ev
    xf, yf, xe, ye = x[mf], y[mf], x[me], y[me]
    if xf.size < 1000 or xe.size < 1000 or np.std(xf) == 0:
        return {"n_fit": int(xf.size), "n_eval": int(xe.size)}
    beta = np.polyfit(xf, yf, 1)
    ic_fit = float(spearmanr(xf[::5], yf[::5]).statistic)
    ic_ev = float(spearmanr(xe[::5], ye[::5]).statistic)
    sign = 1.0 if ic_fit >= 0 else -1.0
    return {
        "n_fit": int(xf.size), "n_eval": int(xe.size),
        "r2_fit": float(np.corrcoef(xf, yf)[0, 1] ** 2),
        "r2_oos": oos_r2(ye, np.polyval(beta, xe)),
        "ic_fit": ic_fit, "ic_eval": ic_ev, "orientation": sign,
        "tails": tail_moves(sign * xf, sign * xe, ye, day[me]),
    }


def _univariate(F: dict[str, np.ndarray], Y: dict[int, np.ndarray], masks: dict[int, np.ndarray],
                fits: dict[int, np.ndarray], ev: np.ndarray, day: np.ndarray) -> dict[str, dict[int, object]]:
    return {nm: {h: _one(F[nm], Y[h], masks[h], fits[h], ev, day) for h in HORIZONS} for nm in F}


def _metrics(pf: np.ndarray, yf: np.ndarray, pe: np.ndarray, ye: np.ndarray,
             day_e: np.ndarray) -> dict[str, object]:
    ic_fit = float(spearmanr(pf[::5], yf[::5]).statistic)
    return {
        "n_fit": int(pf.size), "n_eval": int(pe.size),
        "r2_fit": float(1 - np.sum((yf - pf) ** 2) / np.sum(yf ** 2)),
        "r2_oos": oos_r2(ye, pe),
        "ic_fit": ic_fit,
        "ic_eval": float(spearmanr(pe[::5], ye[::5]).statistic),
        "pred_std_eval_bps": float(np.std(pe)),
        "fit_quantiles": {k: [float(np.quantile(pf, q)), float(np.quantile(pf, 1 - q))]
                          for k, q in TAILS.items()},
        "tails": tail_moves(pf, pe, ye, day_e),
    }


if __name__ == "__main__":
    main()

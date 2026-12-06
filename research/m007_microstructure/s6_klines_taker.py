"""M007 · Agente 2 — Paso 6: agresión tomadora REAL de las velas de 1 min (volumen comprador
tomador publicado por Binance, no reconstruido desde OHLC) a 1 h, 4 h y 24 h. DEV 2022-2023.

- Decisión al cierre de cada hora (minuto HH:59 incluido). Variables causales (ventana L min):
  TI_L = (2·Σtaker_buy − Σvol)/Σvol, L = 60, 240, 1440; TIz_L (z frente a los 30 días previos);
  SVN_L (volumen firmado / volumen medio de 30 días); PERS_24 (media del signo de TI_60 en 24 h);
  RET_L (rendimiento pasado, control); FLOWRES_L (TI_L sin la parte explicada por RET_L, con el
  coeficiente del AJUSTE).
- Objetivo: R_h = 1e4·ln(close_{t+h}/close_t), h = 60, 240, 1440 min.
- AJUSTE 2022 / EVALUACIÓN 2023 (purga de h). Umbrales de colas del AJUSTE. IC 95 % por bootstrap
  de bloques semanales. Coste taker ida y vuelta: 12 pb (5 + 1 pb por lado; estándar ORACLE).

Salida: data/derived/m007_microstructure/klines_taker.json
Ejecutar: cd /home/user/ORACLE && uv run --no-sync python research/m007_microstructure/s6_klines_taker.py
"""

from __future__ import annotations

import io
import json
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import polars as pl
from scipy.stats import norm, spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DERIVED, RAW  # noqa: E402

SYMBOLS = ["ETHUSDT", "SOLUSDT"]
HORIZONS = [60, 240, 1440]
TAILS = {"d10": 0.10, "p5": 0.05, "p1": 0.01}
COST_STD, COST_MIN = 12.0, 10.0
T0 = int(datetime(2022, 1, 1, tzinfo=UTC).timestamp() * 1000)
T1 = int(datetime(2024, 1, 1, tzinfo=UTC).timestamp() * 1000)
SPLIT = int(datetime(2023, 1, 1, tzinfo=UTC).timestamp() * 1000)
RNG = np.random.default_rng(20261206)
COLS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume",
        "count", "taker_buy_volume", "taker_buy_quote_volume", "ignore"]


def load(sym: str) -> tuple[pl.DataFrame, dict[str, int]]:
    parts = []
    for y in (2022, 2023):
        for mo in range(1, 13):
            p = RAW / "monthly" / "klines" / sym / "1m" / f"{sym}-1m-{y}-{mo:02d}.zip"
            with zipfile.ZipFile(p) as z:
                raw = z.read(z.namelist()[0])
            skip = 0 if raw[:1].isdigit() else 1
            parts.append(pl.read_csv(io.BytesIO(raw), has_header=False, skip_rows=skip,
                                     new_columns=COLS, infer_schema_length=0))
    df = pl.concat(parts).select(
        pl.col("open_time").cast(pl.Int64), pl.col("close").cast(pl.Float64),
        pl.col("volume").cast(pl.Float64), pl.col("taker_buy_volume").cast(pl.Float64),
    )
    n0 = df.height
    df = df.unique(subset="open_time", keep="first").sort("open_time")
    grid = pl.DataFrame({"open_time": np.arange(T0, T1, 60000, dtype=np.int64)})
    full = grid.join(df, on="open_time", how="left")
    miss = full["close"].is_null()
    missing_days = sorted({datetime.fromtimestamp(t / 1000, UTC).date().isoformat()
                           for t in full.filter(miss)["open_time"].to_list()})
    qc = {"rows_raw": n0, "duplicates": n0 - df.height,
          "minutes_expected": grid.height, "minutes_missing": int(miss.sum()),
          "days_with_missing_minutes": missing_days}
    full = full.with_columns(miss.alias("missing"))
    full = full.with_columns(pl.col("close").fill_null(strategy="forward"),
                             pl.col(["volume", "taker_buy_volume"]).fill_null(0.0))
    return full, qc


def roll_sum(x: np.ndarray, w: int) -> np.ndarray:
    c = np.concatenate([[0.0], np.cumsum(x)])
    out = np.full(x.size, np.nan)
    out[w - 1:] = c[w:] - c[:-w]
    return out


def trailing_z(x: np.ndarray, n: int) -> np.ndarray:
    """z frente a los n valores ANTERIORES (excluye el actual)."""
    out = np.full(x.size, np.nan)
    for i in range(n, x.size):
        w = x[i - n:i]
        w = w[np.isfinite(w)]
        if w.size > n // 2 and np.std(w) > 0:
            out[i] = (x[i] - w.mean()) / w.std()
    return out


def tails(sf: np.ndarray, se: np.ndarray, ye: np.ndarray, week: np.ndarray) -> dict[str, object]:
    out: dict[str, object] = {}
    for name, q in TAILS.items():
        hi, lo = np.quantile(sf, 1 - q), np.quantile(sf, q)
        top, bot = se >= hi, se <= lo
        if top.sum() < 10 or bot.sum() < 10:
            out[name] = {"n_top": int(top.sum()), "n_bot": int(bot.sum())}
            continue
        g = np.where(top, ye, np.where(bot, -ye, np.nan))
        wk = np.unique(week)
        sums = np.array([np.nansum(g[week == w]) for w in wk])
        cnts = np.array([np.sum(np.isfinite(g[week == w])) for w in wk])
        bs = []
        for _ in range(2000):
            idx = RNG.integers(0, wk.size, wk.size)
            if cnts[idx].sum():
                bs.append(sums[idx].sum() / cnts[idx].sum())
        out[name] = {
            "n_top": int(top.sum()), "n_bot": int(bot.sum()),
            "mean_top_bps": float(ye[top].mean()), "mean_bot_bps": float(ye[bot].mean()),
            "gross_per_trade_bps": float(np.nanmean(g)),
            "gross_ci95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
            "net_std_cost_bps": float(np.nanmean(g) - COST_STD),
            "hit_rate": float(np.nanmean(g > 0)),
        }
    return out


def one(x: np.ndarray, y: np.ndarray, fit: np.ndarray, ev: np.ndarray,
        week: np.ndarray) -> dict[str, object]:
    m = np.isfinite(x) & np.isfinite(y)
    mf, me = m & fit, m & ev
    xf, yf, xe, ye = x[mf], y[mf], x[me], y[me]
    beta = np.polyfit(xf, yf, 1)
    icf = float(spearmanr(xf, yf).statistic)
    sign = 1.0 if icf >= 0 else -1.0
    return {
        "n_fit": int(xf.size), "n_eval": int(xe.size),
        "ic_fit": icf, "ic_eval": float(spearmanr(xe, ye).statistic),
        "r2_fit": float(np.corrcoef(xf, yf)[0, 1] ** 2),
        "r2_oos": float(1 - np.sum((ye - np.polyval(beta, xe)) ** 2) / np.sum(ye ** 2)),
        "orientation": sign,
        "tails": tails(sign * xf, sign * xe, ye, week[me]),
    }


def main() -> None:
    res: dict[str, object] = {"fit": "2022-01-01…2022-12-31", "eval": "2023-01-01…2023-12-31",
                              "cost_round_trip_std_bps": COST_STD}
    for sym in SYMBOLS:
        full, qc = load(sym)
        ot = full["open_time"].to_numpy()
        c = full["close"].to_numpy()
        v = full["volume"].to_numpy()
        tb = full["taker_buy_volume"].to_numpy()
        lc = np.log(c)
        miss = full["missing"].to_numpy().astype(np.float64)
        dec = np.where(((ot // 60000) % 60) == 59)[0]  # cierre de cada hora
        # minutos ausentes en el origen: se invalida toda ventana (pasada o futura) que los toque
        bad_back = roll_sum(miss, 1440)[dec] > 0
        fwd = np.concatenate([roll_sum(miss, 1440)[1440:], np.zeros(1440)])
        bad_fwd = fwd[dec] > 0
        F: dict[str, np.ndarray] = {}
        for L in (60, 240, 1440):
            sv = roll_sum(2 * tb - v, L)
            vv = roll_sum(v, L)
            with np.errstate(invalid="ignore", divide="ignore"):
                ti = np.where((vv > 0) & (roll_sum(miss, L) == 0), sv / vv, np.nan)
            F[f"TI_{L}"] = ti[dec]
            F[f"TIz_{L}"] = trailing_z(ti[dec], 720)
            vbar = np.array([np.nan] * dec.size)
            vd = vv[dec]
            for i in range(720, dec.size):
                vbar[i] = np.nanmean(vd[i - 720:i])
            F[f"SVN_{L}"] = sv[dec] / vbar
            F[f"RET_{L}"] = (lc[dec] - lc[np.maximum(dec - L, 0)]) * 1e4
            F[f"RET_{L}"][dec < L] = np.nan
        s60 = np.sign(F["TI_60"])
        F["PERS_24"] = np.array([np.nan if i < 23 else np.mean(s60[i - 23:i + 1])
                                 for i in range(dec.size)])
        Y = {}
        for h in HORIZONS:
            j = dec + h
            y = np.full(dec.size, np.nan)
            ok = j < lc.size
            y[ok] = (lc[j[ok]] - lc[dec[ok]]) * 1e4
            Y[h] = y
        t_dec = ot[dec] + 60000  # instante de decisión
        week = (t_dec - T0) // (7 * 86400 * 1000)
        ev = t_dec >= SPLIT
        fits = {h: (t_dec + h * 60000 <= SPLIT) for h in HORIZONS}
        warm = (np.arange(dec.size) >= 720) & ~bad_back & ~bad_fwd  # 30 d de calentamiento
        # FLOWRES: residuo de TI_L sobre RET_L con el coeficiente del AJUSTE
        for L in (60, 240, 1440):
            x, r = F[f"TI_{L}"], F[f"RET_{L}"]
            m = np.isfinite(x) & np.isfinite(r) & ~ev
            b = np.polyfit(r[m], x[m], 1)
            F[f"FLOWRES_{L}"] = x - np.polyval(b, r)
        names = list(F)
        out: dict[str, object] = {"qc": qc, "n_decisions": int(dec.size)}
        sd = {h: float(np.nanstd(Y[h])) for h in HORIZONS}
        ez = float(norm.pdf(norm.ppf(0.9)) / 0.1)
        out["target_std_bps"] = sd
        out["required_ic_decile_cost12_normal_approx"] = {h: COST_STD / (ez * sd[h]) for h in HORIZONS}
        uni: dict[str, dict[int, object]] = {}
        for nm in names:
            uni[nm] = {h: one(F[nm], Y[h], fits[h] & warm, ev & warm, week) for h in HORIZONS}
        out["univariate"] = uni
        comb: dict[str, dict[int, object]] = {}
        groups = {
            "OLS_flow": [n for n in names if not n.startswith("RET_")],
            "OLS_ret": [n for n in names if n.startswith("RET_")],
            "OLS_all": names,
        }
        for gname, cols in groups.items():
            comb[gname] = {}
            X = np.column_stack([F[n] for n in cols])
            for h in HORIZONS:
                m = np.all(np.isfinite(X), axis=1) & np.isfinite(Y[h]) & warm
                mf, me = m & fits[h], m & ev
                mu, s_ = X[mf].mean(0), X[mf].std(0)
                s_[s_ == 0] = 1
                A = np.column_stack([np.ones(mf.sum()), (X[mf] - mu) / s_])
                coef, *_ = np.linalg.lstsq(A, Y[h][mf], rcond=None)
                pf = A @ coef
                pe = np.column_stack([np.ones(me.sum()), (X[me] - mu) / s_]) @ coef
                ye = Y[h][me]
                comb[gname][h] = {
                    "n_fit": int(mf.sum()), "n_eval": int(me.sum()),
                    "ic_fit": float(spearmanr(pf, Y[h][mf]).statistic),
                    "ic_eval": float(spearmanr(pe, ye).statistic),
                    "r2_oos": float(1 - np.sum((ye - pe) ** 2) / np.sum(ye ** 2)),
                    "tails": tails(pf, pe, ye, week[me]),
                }
        out["combined"] = comb
        res[sym] = out
        print(sym, "ok", qc, flush=True)
    (DERIVED / "klines_taker.json").write_text(json.dumps(res, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    main()

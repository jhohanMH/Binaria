"""M007 · Agente 2 — Paso 3: construcción de la rejilla de 1 s desde bookTicker (L1) y aggTrades.

Para cada símbolo y día (2023-10-02 … 2023-10-29) y SIN reconstruir flujo desde velas:
- bookTicker: orden por update_id (DEC-020: se verifica que el tiempo quede no decreciente),
  duplicados exactos eliminados, OFI por evento (Cont-Kukanov-Stoikov 2014, L1):
      e_n = 1{b_n ≥ b_{n-1}} qb_n − 1{b_n ≤ b_{n-1}} qb_{n-1} − 1{a_n ≤ a_{n-1}} qa_n
            + 1{a_n ≥ a_{n-1}} qa_{n-1}
  (el estado previo del primer evento del día es el último del día anterior).
- Rejilla de 1 s (segundo s = [s, s+1) en transaction_time): OFI sumado, nº de eventos y estado
  L1 AL FINAL del segundo (último evento con t < s+1). Segundos sin eventos heredan el estado.
- aggTrades: volumen comprador/vendedor TOMADOR (is_buyer_maker = false → compra agresora).
- Huecos: un segundo es inválido si no hubo ningún evento L1 en los 30 s previos (corte de
  registro) o si el libro está cruzado/bloqueado (bid ≥ ask).

Salidas (data/derived/m007_microstructure/hf/):
  grid_{SYM}_{fecha}.parquet  · trades_{SYM}_{fecha}.parquet · qc_{SYM}.json
Ejecutar: cd /home/user/ORACLE && uv run --no-sync python research/m007_microstructure/s3_hf_build.py
"""

from __future__ import annotations

import io
import json
import sys
import zipfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DERIVED, RAW  # noqa: E402

SYMBOLS = ["ETHUSDT", "SOLUSDT"]
D0, D1 = date(2023, 10, 2), date(2023, 10, 29)
OUT = DERIVED / "hf"
GAP_INVALID_S = 30

BOOK_COLS = ["update_id", "best_bid_price", "best_bid_qty", "best_ask_price", "best_ask_qty",
             "transaction_time", "event_time"]
BOOK_SCHEMA = {"update_id": pl.Int64, "best_bid_price": pl.Float64, "best_bid_qty": pl.Float64,
               "best_ask_price": pl.Float64, "best_ask_qty": pl.Float64,
               "transaction_time": pl.Int64, "event_time": pl.Int64}
AGG_COLS = ["agg_trade_id", "price", "quantity", "first_trade_id", "last_trade_id",
            "transact_time", "is_buyer_maker"]
AGG_SCHEMA = {"agg_trade_id": pl.Int64, "price": pl.Float64, "quantity": pl.Float64,
              "first_trade_id": pl.Int64, "last_trade_id": pl.Int64, "transact_time": pl.Int64,
              "is_buyer_maker": pl.String}


def read_zip_csv(path: Path, schema: dict[str, pl.DataType]) -> pl.DataFrame:
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        assert len(names) == 1, names
        raw = z.read(names[0])
    first = raw[: raw.find(b"\n")]
    skip = 0 if first[:1].isdigit() else 1  # algunos archivos traen cabecera
    return pl.read_csv(io.BytesIO(raw), has_header=False, skip_rows=skip,
                       schema=pl.Schema(schema))


def build_day(sym: str, d: date, carry: dict[str, float] | None) -> tuple[pl.DataFrame,
                                                                          pl.DataFrame,
                                                                          dict[str, object],
                                                                          dict[str, float]]:
    ds = d.isoformat()
    bpath = RAW / "daily" / "bookTicker" / sym / f"{sym}-bookTicker-{ds}.zip"
    apath = RAW / "daily" / "aggTrades" / sym / f"{sym}-aggTrades-{ds}.zip"
    qc: dict[str, object] = {"date": ds}

    # ------------------------------------------------------------------ bookTicker
    bk = read_zip_csv(bpath, BOOK_SCHEMA)
    qc["book_rows_raw"] = bk.height
    qc["book_backward_steps_raw"] = int((bk["transaction_time"].diff().drop_nulls() < 0).sum())
    n0 = bk.height
    bk = bk.unique(maintain_order=True)
    qc["book_exact_duplicates"] = n0 - bk.height
    bk = bk.sort("update_id")
    dup_id = int(bk["update_id"].is_duplicated().sum())
    qc["book_conflicting_dup_update_id"] = dup_id
    if dup_id:
        bk = bk.unique(subset="update_id", keep="last", maintain_order=True)
    back = int((bk["transaction_time"].diff().drop_nulls() < 0).sum())
    qc["book_time_backward_after_sort_by_update_id"] = back
    if back:  # DEC-020: debe quedar no decreciente; si no, se ordena por tiempo y se informa
        bk = bk.sort(["transaction_time", "update_id"])
    t0 = int(datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp())
    tt = bk["transaction_time"]
    qc["book_time_unit_check_ms"] = bool(tt.min() // 1000 >= t0 - 5 and tt.max() // 1000 < t0 + 86400 + 5)
    qc["book_rows_outside_day"] = int(((tt // 1000) < t0).sum() + ((tt // 1000) >= t0 + 86400).sum())
    bk = bk.filter(((pl.col("transaction_time") // 1000) >= t0) &
                   ((pl.col("transaction_time") // 1000) < t0 + 86400))
    b = bk["best_bid_price"].to_numpy()
    a = bk["best_ask_price"].to_numpy()
    qb = bk["best_bid_qty"].to_numpy()
    qa = bk["best_ask_qty"].to_numpy()
    if carry is None:
        pb, pa, pqb, pqa = b[0], a[0], qb[0], qa[0]
    else:
        pb, pa, pqb, pqa = carry["b"], carry["a"], carry["qb"], carry["qa"]
    b_prev = np.concatenate([[pb], b[:-1]])
    a_prev = np.concatenate([[pa], a[:-1]])
    qb_prev = np.concatenate([[pqb], qb[:-1]])
    qa_prev = np.concatenate([[pqa], qa[:-1]])
    e = ((b >= b_prev) * qb - (b <= b_prev) * qb_prev
         - (a <= a_prev) * qa + (a >= a_prev) * qa_prev)
    if carry is None:
        e[0] = 0.0
    sec = (bk["transaction_time"].to_numpy() // 1000).astype(np.int64)
    ev = pl.DataFrame({"sec": sec, "ofi": e, "bid": b, "ask": a, "bq": qb, "aq": qa})
    g = ev.group_by("sec", maintain_order=True).agg(
        pl.col("ofi").sum(), pl.len().alias("n_upd"),
        pl.col("bid").last(), pl.col("ask").last(), pl.col("bq").last(), pl.col("aq").last(),
    )
    grid = pl.DataFrame({"sec": np.arange(t0, t0 + 86400, dtype=np.int64)})
    grid = grid.join(g, on="sec", how="left")
    # estado heredado (incluye el arrastre del día anterior para los primeros segundos)
    if carry is not None:
        first = pl.DataFrame({"sec": [t0 - 1], "ofi": [0.0], "n_upd": [None], "bid": [carry["b"]],
                              "ask": [carry["a"]], "bq": [carry["qb"]], "aq": [carry["qa"]]},
                             schema=grid.schema)
        grid = pl.concat([first, grid])
    last_upd_sec = pl.when(pl.col("n_upd").is_not_null()).then(pl.col("sec"))
    grid = grid.with_columns(
        last_upd_sec.alias("last_upd_sec"),
    ).with_columns(
        pl.col(["bid", "ask", "bq", "aq", "last_upd_sec"]).fill_null(strategy="forward"),
        pl.col("ofi").fill_null(0.0), pl.col("n_upd").fill_null(0),
    )
    if carry is not None:
        lu = carry["last_upd_sec"]
        grid = grid.with_columns(pl.col("last_upd_sec").fill_null(lu))
        grid = grid.slice(1)
    grid = grid.with_columns(
        ((pl.col("sec") - pl.col("last_upd_sec")) <= GAP_INVALID_S).fill_null(False).alias("fresh"),
        (pl.col("bid") < pl.col("ask")).fill_null(False).alias("uncrossed"),
    ).with_columns((pl.col("fresh") & pl.col("uncrossed")).alias("valid"))
    gaps = np.diff(bk["transaction_time"].to_numpy()) / 1000.0
    qc["book_rows_used"] = bk.height
    qc["book_max_gap_s"] = float(gaps.max()) if gaps.size else None
    qc["book_gaps_gt_10s"] = int((gaps > 10).sum())
    qc["book_gaps_gt_30s"] = int((gaps > 30).sum())
    qc["book_crossed_or_locked_events"] = int((b >= a).sum())
    qc["seconds_invalid"] = int((~grid["valid"]).sum())
    qc["event_minus_transaction_ms_p50_p99"] = [
        float(np.percentile(bk["event_time"].to_numpy() - bk["transaction_time"].to_numpy(), q))
        for q in (50, 99)
    ]
    new_carry = {"b": float(b[-1]), "a": float(a[-1]), "qb": float(qb[-1]), "qa": float(qa[-1]),
                 "last_upd_sec": float(sec[-1])}

    # ------------------------------------------------------------------ aggTrades
    ag = read_zip_csv(apath, AGG_SCHEMA)
    qc["agg_rows_raw"] = ag.height
    vals = set(ag["is_buyer_maker"].unique().to_list())
    assert vals <= {"true", "false", "True", "False"}, vals
    ag = ag.with_columns(pl.col("is_buyer_maker").str.to_lowercase().eq("true").alias("ibm"))
    ag = ag.unique(subset="agg_trade_id", keep="first").sort("agg_trade_id")
    ids = ag["agg_trade_id"].to_numpy()
    qc["agg_id_gaps"] = int((np.diff(ids) != 1).sum())
    qc["agg_time_backward"] = int((ag["transact_time"].diff().drop_nulls() < 0).sum())
    ag = ag.filter(((pl.col("transact_time") // 1000) >= t0) &
                   ((pl.col("transact_time") // 1000) < t0 + 86400))
    trades = ag.select(
        pl.col("transact_time").alias("t_ms"), pl.col("price"), pl.col("quantity").alias("qty"),
        pl.col("ibm"),
    )
    tg = ag.with_columns((pl.col("transact_time") // 1000).alias("sec")).group_by("sec").agg(
        pl.when(~pl.col("ibm")).then(pl.col("quantity")).otherwise(0.0).sum().alias("buy_qty"),
        pl.when(pl.col("ibm")).then(pl.col("quantity")).otherwise(0.0).sum().alias("sell_qty"),
        (~pl.col("ibm")).sum().alias("n_buy"), pl.col("ibm").sum().alias("n_sell"),
        pl.col("price").last().alias("last_px"),
    )
    grid = grid.join(tg, on="sec", how="left").with_columns(
        pl.col(["buy_qty", "sell_qty"]).fill_null(0.0),
        pl.col(["n_buy", "n_sell"]).fill_null(0),
    ).sort("sec")
    qc["agg_rows_used"] = ag.height
    qc["agg_buy_share_qty"] = float(grid["buy_qty"].sum() / (grid["buy_qty"].sum() + grid["sell_qty"].sum()))
    qc["mean_spread_bps"] = float(((grid["ask"] - grid["bid"]) / ((grid["ask"] + grid["bid"]) / 2) * 1e4).mean())
    return grid.drop("last_upd_sec"), trades, qc, new_carry


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    syms = sys.argv[1:] or SYMBOLS
    for sym in syms:
        carry = None
        qcs = []
        d = D0
        while d <= D1:
            gp = OUT / f"grid_{sym}_{d.isoformat()}.parquet"
            tp = OUT / f"trades_{sym}_{d.isoformat()}.parquet"
            grid, trades, qc, carry = build_day(sym, d, carry)
            grid.write_parquet(gp)
            trades.write_parquet(tp)
            qcs.append(qc)
            print(sym, d, {k: qc[k] for k in ("book_rows_used", "book_max_gap_s",
                                              "seconds_invalid", "agg_rows_used",
                                              "agg_id_gaps", "mean_spread_bps")}, flush=True)
            d += timedelta(days=1)
        (OUT / f"qc_{sym}.json").write_text(json.dumps(qcs, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    main()

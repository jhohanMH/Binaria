"""Auditoría de integridad de datasets: re-derivación desde RAW, recuentos y controles cruzados.

Nada aquí modifica datos. Las lecturas usan ``purpose="methodology"`` (las ventanas de holdout,
exclusión y prueba prospectiva siguen siendo vinculantes).
"""

from __future__ import annotations

import re
from calendar import monthrange
from collections.abc import Callable
from typing import Any

import polars as pl

from oracle.domain import PriceType, UseCase, VolumeType
from oracle.ingestion import binance_vision as bv
from oracle.schemas import REAL_BARS, REAL_FUNDING, REAL_TRADES
from oracle.storage.raw_store import RawRecord, sha256_file
from oracle.workspace import Workspace

_DAILY = re.compile(r"-(\d{4})-(\d{2})-(\d{2})\.zip$")
_MONTHLY = re.compile(r"-(\d{4})-(\d{2})\.zip$")


def _coverage_days(filename: str) -> int:
    if _DAILY.search(filename):
        return 1
    if m := _MONTHLY.search(filename):
        return monthrange(int(m.group(1)), int(m.group(2)))[1]
    raise ValueError(f"no se reconoce el periodo del archivo {filename}")


def _period(filename: str) -> str:
    m = _DAILY.search(filename) or _MONTHLY.search(filename)
    if m is None:
        raise ValueError(filename)
    return "-".join(m.groups())


def parser_for(record: RawRecord) -> Callable[[bytes], pl.DataFrame]:
    """Parser que corresponde a un archivo RAW de Binance Vision según su tipo."""
    a, t = record.asset, record.data_type
    if t.startswith("spot_klines_"):
        interval = t.removeprefix("spot_klines_")
        return lambda c: bv.parse_klines(c, a, interval)
    if t == "spot_aggTrades":
        return lambda c: bv.parse_aggtrades(c, a)
    if t.startswith("um_monthly_klines_"):
        interval = t.removeprefix("um_monthly_klines_")
        return lambda c: bv.parse_klines(c, a, interval, venue=bv.VENUE_UM)
    if t == "um_monthly_fundingRate":
        return lambda c: bv.parse_funding(c, a)
    if t in ("um_daily_indexPriceKlines_1m", "um_daily_markPriceKlines_1m"):
        return lambda c: bv.parse_klines(
            c,
            a,
            "1m",
            venue=bv.VENUE_UM,
            price_type=PriceType.REFERENCE,
            volume_type=VolumeType.NONE,
        )
    if t == "um_daily_bookTicker":
        return lambda c: bv.parse_book_ticker(c, a)
    raise ValueError(f"tipo RAW sin parser conocido: {t}")


def _raw_record(ws: Workspace, parent: str) -> RawRecord:
    _, sha, relpath = parent.split(":", 2)
    path = ws.raw.root / relpath
    rec = RawRecord.from_json(
        path.with_name(path.name + ".manifest.json").read_text(encoding="utf-8")
    )
    if rec.sha256 != sha:
        raise ValueError(f"el manifiesto RAW de {relpath} no coincide con el padre declarado")
    return rec


def audit_dataset(
    ws: Workspace, dataset_id: str, recheck_upstream: Callable[[RawRecord], str] | None = None
) -> dict[str, Any]:
    """Informe de integridad de un dataset.

    ``recheck_upstream`` (opcional) devuelve, para un registro RAW, la suma SHA-256 publicada HOY
    por la fuente; permite detectar archivos reemplazados aguas arriba.
    """
    m = ws.datasets.manifest(dataset_id)
    df = ws.datasets.load(dataset_id, purpose="methodology", use=UseCase.METHODOLOGY)
    ts = m.schema.time_column
    parents = [_raw_record(ws, p) for p in m.parents]
    raw_ok = [ws.raw.verify(r) for r in parents]
    rederived = pl.concat([parser_for(r)(ws.raw.read_bytes(r)) for r in parents], how="vertical")
    key = list(m.schema.key)
    dup = df.filter(pl.struct(key).is_duplicated()).height
    out: dict[str, Any] = {
        "dataset_id": dataset_id,
        "table": m.table,
        "asset": m.asset,
        "source": m.source,
        "venue": str(df.get_column("venue")[0]) if "venue" in df.columns else None,
        "actual_rows": df.height,
        "first_ts": m.time_start,
        "last_ts": m.time_end,
        "duplicates_on_key": dup,
        "sha256_manifest": m.sha256,
        "sha256_recomputed": sha256_file(ws.datasets.root / m.relpath),
        "raw_files": len(parents),
        "raw_files_hash_ok": sum(raw_ok),
        "raw_upstream_checksum_verified_at_download": sum(
            r.upstream_checksum_verified for r in parents
        ),
        "rederived_from_raw_equal": rederived.equals(df),
        "periods": [_period(r.relpath) for r in (parents[0], parents[-1])],
        "provenance_urls": [parents[0].source_url, parents[-1].source_url],
        "quality_at_ingestion": m.quality_status,
        "quality_latest": ws.datasets.latest_quality(dataset_id)[0],
        "quality_flags": {
            c["name"]: c["count"] for c in m.quality["checks"] if c["status"] != "PASS"
        },
        "code_version_at_ingestion": m.code_version,
    }
    if m.schema is REAL_BARS:
        interval = int(df.get_column("interval_seconds")[0])
        expected = sum(_coverage_days(r.relpath) for r in parents) * 86_400 // interval
        step = df.get_column(ts).dt.epoch("us").diff().drop_nulls() // (interval * 1_000_000)
        out.update(
            interval_seconds=interval,
            expected_rows=expected,
            missing_rows=expected - df.height + dup,
            gaps=int((step > 1).sum()),
        )
    elif m.schema is REAL_TRADES:
        ids = df.get_column("trade_id")
        expected = int(ids.max()) - int(ids.min()) + 1  # type: ignore[arg-type]
        out.update(
            expected_rows=expected,
            missing_rows=expected - df.height + dup,
            gaps=int((ids.diff().drop_nulls() > 1).sum()),
            individual_trades=int((df["last_trade_id"] - df["first_trade_id"] + 1).sum()),
        )
    elif m.schema is REAL_FUNDING:
        hours = int(df.get_column("funding_interval_hours").mode()[0])
        expected = sum(_coverage_days(r.relpath) for r in parents) * 24 // hours
        out.update(
            expected_rows=expected,
            missing_rows=expected - df.height + dup,
            funding_interval_hours=sorted(set(df["funding_interval_hours"].to_list())),
        )
    else:
        out.update(expected_rows=None, missing_rows=None)
    if recheck_upstream is not None:
        mismatches = [r.relpath for r in parents if recheck_upstream(r) != r.sha256]
        out.update(upstream_rechecked=len(parents), upstream_mismatches=mismatches)
    return out


def bars_from_trades(trades: pl.DataFrame, interval_seconds: int = 60) -> pl.DataFrame:
    """Reconstruye velas a partir de operaciones agregadas (mismo criterio que Binance)."""
    every = f"{interval_seconds}s"
    return (
        trades.sort(["ts", "trade_id"])
        .group_by_dynamic("ts", every=every, closed="left", label="left")
        .agg(
            pl.col("price").first().alias("open"),
            pl.col("price").max().alias("high"),
            pl.col("price").min().alias("low"),
            pl.col("price").last().alias("close"),
            pl.col("qty").sum().alias("volume_base"),
            (pl.col("last_trade_id") - pl.col("first_trade_id") + 1).sum().alias("n_trades"),
            pl.col("qty").filter(~pl.col("is_buyer_maker")).sum().alias("taker_buy_base"),
        )
        .rename({"ts": "ts_open"})
    )


def crosscheck_bars_vs_trades(
    bars: pl.DataFrame, trades: pl.DataFrame, rel_tol: float = 1e-9
) -> dict[str, Any]:
    """Compara velas publicadas con velas reconstruidas desde operaciones, minuto a minuto."""
    interval = int(bars.get_column("interval_seconds")[0])
    rec = bars_from_trades(trades, interval)
    t0, t1 = trades.get_column("ts").min(), trades.get_column("ts").max()
    b = bars.filter(
        (pl.col("ts_open") >= rec["ts_open"].min()) & (pl.col("ts_open") <= rec["ts_open"].max())
    )
    j = b.join(rec, on="ts_open", how="full", suffix="_rec", coalesce=True)
    both = j.filter(pl.col("open").is_not_null() & pl.col("open_rec").is_not_null())
    res: dict[str, Any] = {
        "trades_span": [str(t0), str(t1)],
        "bars_compared": both.height,
        "bars_without_trades": j.filter(pl.col("open_rec").is_null()).height,
        "trade_minutes_without_bar": j.filter(pl.col("open").is_null()).height,
    }
    for col in ("open", "high", "low", "close", "n_trades"):
        res[f"{col}_mismatches"] = both.filter(pl.col(col) != pl.col(f"{col}_rec")).height
    for col in ("volume_base", "taker_buy_base"):
        diff = (pl.col(col) - pl.col(f"{col}_rec")).abs() > rel_tol * pl.col(col).abs().clip(1e-12)
        res[f"{col}_mismatches_rel{rel_tol:g}"] = both.filter(diff).height
        res[f"{col}_max_abs_diff"] = float(
            both.select((pl.col(col) - pl.col(f"{col}_rec")).abs().max()).item() or 0.0
        )
    return res

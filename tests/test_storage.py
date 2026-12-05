from __future__ import annotations

import json
import os
import stat
from datetime import timedelta
from pathlib import Path

import polars as pl
import pytest

from oracle.config import HoldoutWindow
from oracle.domain import Market
from oracle.quality.validators import assess
from oracle.schemas import OTC_QUOTES, REAL_BARS, SchemaError
from oracle.storage.datasets import DatasetStore
from oracle.storage.holdout import HoldoutAccessError, HoldoutPolicy, HoldoutUndefinedError
from oracle.storage.raw_store import ImmutabilityError, IntegrityError, RawStore, sha256_bytes
from tests.conftest import make_bars, make_otc_quotes, utc

REAL_WINDOW = HoldoutWindow(start=utc(2026, 1, 1), end=utc(2026, 12, 1))


def _policy(tmp: Path, otc: HoldoutWindow | None = None) -> HoldoutPolicy:
    return HoldoutPolicy(
        {Market.REAL: REAL_WINDOW, Market.OTC: otc}, tmp / "logs" / "holdout.jsonl"
    )


def _put(store: RawStore, content: bytes, **kw: object):  # type: ignore[no-untyped-def]
    args = dict(
        market=Market.REAL,
        source="test_fixture",
        asset="BTCUSDT",
        data_type="klines",
        filename="day.zip",
    )
    args.update(kw)
    return store.put_bytes(content, **args)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------------- RAW
def test_raw_put_is_idempotent_and_read_only(tmp_path: Path) -> None:
    store = RawStore(tmp_path / "raw")
    rec = _put(store, b"abc", upstream_sha256=sha256_bytes(b"abc"))
    assert rec.upstream_checksum_verified
    again = _put(store, b"abc")
    assert again.sha256 == rec.sha256
    path = store.path_of(rec)
    assert "real_market" in path.parts
    assert not os.stat(path).st_mode & stat.S_IWUSR
    assert store.read_bytes(rec) == b"abc"


def test_raw_refuses_different_content(tmp_path: Path) -> None:
    store = RawStore(tmp_path / "raw")
    _put(store, b"abc")
    with pytest.raises(ImmutabilityError):
        _put(store, b"abd")


def test_raw_refuses_bad_upstream_checksum(tmp_path: Path) -> None:
    store = RawStore(tmp_path / "raw")
    with pytest.raises(IntegrityError):
        _put(store, b"abc", upstream_sha256="0" * 64)
    assert store.records() == []


def test_raw_detects_tampering(tmp_path: Path) -> None:
    store = RawStore(tmp_path / "raw")
    rec = _put(store, b"abc")
    path = store.path_of(rec)
    os.chmod(path, stat.S_IWUSR | stat.S_IRUSR)
    path.write_bytes(b"xyz")
    assert not store.verify(rec)
    with pytest.raises(IntegrityError):
        store.read_bytes(rec)


def test_raw_domains_are_separate_trees(tmp_path: Path) -> None:
    store = RawStore(tmp_path / "raw")
    _put(store, b"r")
    _put(store, b"o", market=Market.OTC, asset="EURUSD_OTC")
    assert [r.asset for r in store.records(Market.REAL)] == ["BTCUSDT"]
    assert [r.asset for r in store.records(Market.OTC)] == ["EURUSD_OTC"]


@pytest.mark.parametrize("bad", ["../x", "a/b", "..", ""])
def test_raw_rejects_path_traversal(tmp_path: Path, bad: str) -> None:
    with pytest.raises(ValueError):
        _put(RawStore(tmp_path / "raw"), b"x", filename=bad)


# ---------------------------------------------------------------------------- datasets
def _write(store: DatasetStore, df: pl.DataFrame, schema=REAL_BARS):  # type: ignore[no-untyped-def]
    return store.write(
        df, schema, parents=["raw:test"], transform="test", quality=assess(df, schema)
    )


def test_dataset_roundtrip_and_determinism(tmp_path: Path) -> None:
    store = DatasetStore(tmp_path / "data", _policy(tmp_path))
    df = make_bars(30)
    m1 = _write(store, df)
    m2 = _write(store, df)
    assert m1.dataset_id == m2.dataset_id  # mismo contenido => misma versión
    assert m1.market is Market.REAL and m1.n_rows == 30
    assert store.load(m1.dataset_id).equals(df)
    assert store.verify(m1.dataset_id)
    manifest_file = next((tmp_path / "data").rglob("*.manifest.json"))
    meta = json.loads(manifest_file.read_text())
    for key in (
        "dataset_id",
        "created_at",
        "source",
        "time_start",
        "time_end",
        "n_rows",
        "sha256",
        "schema_version",
        "quality",
        "parents",
        "code_version",
    ):
        assert key in meta


def test_dataset_tamper_detected(tmp_path: Path) -> None:
    store = DatasetStore(tmp_path / "data", _policy(tmp_path))
    m = _write(store, make_bars(10))
    path = store.root / m.relpath
    os.chmod(path, stat.S_IWUSR | stat.S_IRUSR)
    _write_other = make_bars(10, price0=500.0)
    _write_other.write_parquet(path)
    assert not store.verify(m.dataset_id)
    with pytest.raises(IntegrityError):
        store.load(m.dataset_id)


def test_failed_quality_not_registered(tmp_path: Path) -> None:
    store = DatasetStore(tmp_path / "data", _policy(tmp_path))
    df = make_bars(10)
    with pytest.raises(ValueError, match="FAIL"):
        _write(store, pl.concat([df, df]).sort("ts_open"))


def test_otc_rows_cannot_enter_real_schema(tmp_path: Path) -> None:
    store = DatasetStore(tmp_path / "data", _policy(tmp_path))
    with pytest.raises(SchemaError):
        _write(store, make_bars(5).with_columns(pl.lit("OTC").alias("market")))


def test_domain_connection_isolation(tmp_path: Path) -> None:
    otc_window = HoldoutWindow(start=utc(2030, 1, 1), end=utc(2031, 1, 1))
    store = DatasetStore(tmp_path / "data", _policy(tmp_path, otc=otc_window))
    real = _write(store, make_bars(10))
    otc = _write(store, make_otc_quotes(5), OTC_QUOTES)
    con_real = store.domain_connection(Market.REAL)
    views_real = {
        r[0]
        for r in con_real.execute(
            "SELECT view_name FROM duckdb_views() WHERE NOT internal"
        ).fetchall()
    }
    con_otc = store.domain_connection(Market.OTC)
    views_otc = {
        r[0]
        for r in con_otc.execute(
            "SELECT view_name FROM duckdb_views() WHERE NOT internal"
        ).fetchall()
    }
    assert views_real == {real.dataset_id.replace(".", "_")}
    assert views_otc == {otc.dataset_id.replace(".", "_")}
    n = con_real.execute(f"SELECT count(*) FROM {real.dataset_id.replace('.', '_')}").fetchone()
    assert n == (10,)


def test_otc_research_blocked_until_holdout_defined(tmp_path: Path) -> None:
    store = DatasetStore(tmp_path / "data", _policy(tmp_path, otc=None))
    m = _write(store, make_otc_quotes(5), OTC_QUOTES)
    with pytest.raises(HoldoutUndefinedError):
        store.load(m.dataset_id)
    with pytest.raises(HoldoutUndefinedError):
        store.domain_connection(Market.OTC)


# ----------------------------------------------------------------------------- holdout
def test_holdout_forbid_exclude_allow(tmp_path: Path) -> None:
    policy = _policy(tmp_path)
    store = DatasetStore(tmp_path / "data", policy)
    start = REAL_WINDOW.start - timedelta(minutes=5)  # 5 velas antes, 5 dentro
    m = _write(store, make_bars(10, start=start))
    with pytest.raises(HoldoutAccessError):
        store.load(m.dataset_id)
    trimmed = store.load(m.dataset_id, holdout="exclude")
    assert trimmed.height == 5
    assert trimmed.get_column("ts_open").max() < REAL_WINDOW.start  # type: ignore[operator]
    with pytest.raises(HoldoutAccessError, match="motivo"):
        store.load(m.dataset_id, holdout="allow")
    assert policy.access_count() == 0
    full = store.load(m.dataset_id, holdout="allow", reason="auditoría final de la Fase 7")
    assert full.height == 10
    assert policy.access_count() == 1  # el acceso queda registrado


def test_domain_connection_hides_holdout_rows(tmp_path: Path) -> None:
    store = DatasetStore(tmp_path / "data", _policy(tmp_path))
    m = _write(store, make_bars(10, start=REAL_WINDOW.start - timedelta(minutes=3)))
    con = store.domain_connection(Market.REAL)
    (n,) = con.execute(f"SELECT count(*) FROM {m.dataset_id.replace('.', '_')}").fetchone()  # type: ignore[misc]
    assert n == 3


def test_quality_history_is_appended_not_rewritten(tmp_path: Path) -> None:
    store = DatasetStore(tmp_path / "data", _policy(tmp_path))
    df = make_bars(10)
    m = _write(store, df)
    assert store.latest_quality(m.dataset_id) == ("PASS", "ingesta")
    store.add_quality_assessment(
        m.dataset_id, assess(df, REAL_BARS), "validador corregido (DEF-001)"
    )
    status, origin = store.latest_quality(m.dataset_id)
    assert status == "PASS" and origin.startswith("reevaluación")
    assert store.manifest(m.dataset_id).quality_status == "PASS"  # el manifiesto no cambia
    with pytest.raises(ValueError):
        store.add_quality_assessment(m.dataset_id, assess(make_bars(5), REAL_BARS), "otro dataset")

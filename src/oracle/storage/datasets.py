"""Conjuntos de datos normalizados, versionados e inmutables (Parquet + manifiesto JSON).

Cada escritura produce una versión nueva identificada por su huella de contenido. Un manifiesto
registra procedencia (padres RAW), transformación, versión de código, versión de esquema,
rango temporal, número de filas e informe de calidad.

Separación de dominios: la ruta incluye el dominio, el esquema impone ``market`` por fila, y
``domain_connection`` expone en DuckDB únicamente los conjuntos de UN dominio.
"""

from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import duckdb
import polars as pl

from oracle.domain import Market, QualityStatus, UseCase
from oracle.licensing import LicenseRegistry
from oracle.logging_setup import get_logger
from oracle.quality.validators import QualityReport
from oracle.schemas import ALL_SCHEMAS, SCHEMA_VERSION, TableSchema, validate_frame
from oracle.storage.holdout import HoldoutMode, HoldoutPolicy, Purpose
from oracle.storage.raw_store import (
    ImmutabilityError,
    IntegrityError,
    atomic_write,
    make_read_only,
    sha256_bytes,
    sha256_file,
)

log = get_logger("storage.datasets")


def code_version(repo: Path | None = None) -> str:
    """Commit de git actual y marca ``+dirty`` si hay cambios sin confirmar."""
    try:
        cwd = str(repo) if repo else None
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            cwd=cwd,
            check=True,
            timeout=10,
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain"],
            capture_output=True,
            text=True,
            cwd=cwd,
            check=True,
            timeout=10,
        ).stdout.strip()
        return head + ("+dirty" if dirty else "")
    except (OSError, subprocess.SubprocessError):
        return "unknown"


@dataclass(frozen=True)
class DatasetManifest:
    dataset_id: str
    table: str
    schema_version: str
    market: Market
    source: str
    asset: str
    created_at: str
    time_start: str
    time_end: str
    n_rows: int
    sha256: str
    relpath: str
    parents: list[str]
    transform: str
    code_version: str
    quality_status: str
    quality: dict[str, Any] = field(repr=False)

    def to_json(self) -> str:
        d = asdict(self)
        d["market"] = self.market.value
        return json.dumps(d, indent=2, ensure_ascii=False, sort_keys=True, default=str)

    @classmethod
    def from_json(cls, text: str) -> DatasetManifest:
        d = json.loads(text)
        d["market"] = Market(d["market"])
        return cls(**d)

    @property
    def schema(self) -> TableSchema:
        return ALL_SCHEMAS[self.table]


class DatasetStore:
    def __init__(
        self,
        data_root: Path,
        holdout: HoldoutPolicy,
        licenses: LicenseRegistry,
        repo_root: Path | None = None,
    ) -> None:
        self.root = Path(data_root) / "normalized"
        self.holdout = holdout
        self.licenses = licenses
        self.repo_root = repo_root

    # ------------------------------------------------------------------ escritura
    def write(
        self,
        df: pl.DataFrame,
        schema: TableSchema,
        *,
        parents: list[str],
        transform: str,
        quality: QualityReport,
        allow_failed_quality: bool = False,
    ) -> DatasetManifest:
        validate_frame(df, schema)
        if df.height == 0:
            raise ValueError("no se guardan conjuntos vacíos")
        if quality.status is QualityStatus.FAIL and not allow_failed_quality:
            raise ValueError(
                f"calidad FAIL: no se registra como dataset de investigación "
                f"({[c.name for c in quality.checks if c.status is QualityStatus.FAIL]})"
            )
        if not parents:
            raise ValueError("todo dataset debe declarar su procedencia (parents)")
        source_col = "source" if "source" in df.columns else "platform"
        source = str(df.get_column(source_col)[0])
        asset = str(df.get_column("asset")[0])
        ts = df.get_column(schema.time_column)
        t0, t1 = ts.min(), ts.max()
        assert isinstance(t0, datetime) and isinstance(t1, datetime)

        tmp_dir = self.root / ".tmp"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        tmp = tmp_dir / f"{schema.name}-{asset}-{datetime.now(UTC).timestamp():.6f}.parquet"
        df.write_parquet(tmp, compression="zstd", statistics=True)
        digest = sha256_file(tmp)
        dataset_id = f"{schema.name}.{asset}.{digest[:16]}"
        final = (
            self.root / schema.market.storage_dir / schema.name / asset / f"{dataset_id}.parquet"
        )
        mpath = final.with_suffix(".manifest.json")
        if final.exists():
            tmp.unlink()
            if sha256_file(final) != digest:
                raise ImmutabilityError(f"{final} existe con otro contenido")
            return DatasetManifest.from_json(mpath.read_text(encoding="utf-8"))
        final.parent.mkdir(parents=True, exist_ok=True)
        tmp.replace(final)
        make_read_only(final)
        manifest = DatasetManifest(
            dataset_id=dataset_id,
            table=schema.name,
            schema_version=SCHEMA_VERSION,
            market=schema.market,
            source=source,
            asset=asset,
            created_at=datetime.now(UTC).isoformat(),
            time_start=t0.isoformat(),
            time_end=t1.isoformat(),
            n_rows=df.height,
            sha256=digest,
            relpath=final.relative_to(self.root).as_posix(),
            parents=list(parents),
            transform=transform,
            code_version=code_version(self.repo_root),
            quality_status=quality.status.value,
            quality=quality.to_dict(),
        )
        atomic_write(mpath, manifest.to_json().encode("utf-8"))
        make_read_only(mpath)
        log.info(
            "dataset_written",
            extra={"dataset_id": dataset_id, "rows": df.height, "quality": quality.status.value},
        )
        return manifest

    # -------------------------------------------------------------------- lectura
    def manifests(
        self, market: Market | None = None, table: str | None = None
    ) -> list[DatasetManifest]:
        base = self.root / market.storage_dir if market else self.root
        out = []
        for p in sorted(base.rglob("*.manifest.json")):
            m = DatasetManifest.from_json(p.read_text(encoding="utf-8"))
            if table is None or m.table == table:
                out.append(m)
        return out

    def manifest(self, dataset_id: str) -> DatasetManifest:
        if not re.fullmatch(r"[a-z_]+\.[A-Z0-9_]+\.[0-9a-f]{16}", dataset_id):
            raise ValueError(f"identificador de dataset no válido: {dataset_id!r}")
        found = list(self.root.rglob(f"{dataset_id}.manifest.json"))
        if len(found) != 1:
            raise FileNotFoundError(f"dataset {dataset_id}: {len(found)} manifiestos encontrados")
        return DatasetManifest.from_json(found[0].read_text(encoding="utf-8"))

    def _quality_history_path(self, dataset_id: str) -> Path:
        m = self.manifest(dataset_id)
        return (self.root / m.relpath).with_suffix(".quality_history.jsonl")

    def add_quality_assessment(self, dataset_id: str, report: QualityReport, reason: str) -> None:
        """Anexa una reevaluación de calidad (p. ej. tras corregir un validador).

        El manifiesto conserva el informe original de la ingesta; las reevaluaciones se anexan
        con su versión de código y motivo, sin reescribir nada.
        """
        m = self.manifest(dataset_id)
        if report.table != m.table or report.n_rows != m.n_rows:
            raise ValueError("el informe no corresponde a este dataset")
        entry = {
            "ts": datetime.now(UTC).isoformat(),
            "reason": reason,
            "code_version": code_version(self.repo_root),
            "quality_status": report.status.value,
            "quality": report.to_dict(),
        }
        with self._quality_history_path(dataset_id).open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")

    def latest_quality(self, dataset_id: str) -> tuple[str, str]:
        """(estado, origen) de la evaluación de calidad más reciente."""
        path = self._quality_history_path(dataset_id)
        if path.exists():
            lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
            if lines:
                last = json.loads(lines[-1])
                return str(last["quality_status"]), f"reevaluación {last['ts']}"
        return self.manifest(dataset_id).quality_status, "ingesta"

    def verify(self, dataset_id: str) -> bool:
        m = self.manifest(dataset_id)
        return sha256_file(self.root / m.relpath) == m.sha256

    def load(
        self,
        dataset_id: str,
        *,
        holdout: HoldoutMode = "forbid",
        reason: str | None = None,
        purpose: Purpose = "research",
        allow_windows: Sequence[str] = (),
        use: UseCase = UseCase.HISTORICAL_RESEARCH,
    ) -> pl.DataFrame:
        """Carga verificando licencia, huella, esquema, dominio y ventanas protegidas."""
        m = self.manifest(dataset_id)
        self.licenses.check(m.source, use)
        path = self.root / m.relpath
        raw = path.read_bytes()
        if sha256_bytes(raw) != m.sha256:
            raise IntegrityError(f"{dataset_id}: el archivo Parquet fue alterado")
        df = pl.read_parquet(path)
        validate_frame(df, m.schema)
        return self.holdout.apply(
            df,
            market=m.market,
            ts_col=m.schema.time_column,
            mode=holdout,
            dataset_id=dataset_id,
            reason=reason,
            purpose=purpose,
            allow_windows=allow_windows,
        )

    def domain_connection(
        self, market: Market, purpose: Purpose = "research"
    ) -> duckdb.DuckDBPyConnection:
        """Conexión DuckDB en memoria con vistas SOLO del dominio indicado.

        Las filas dentro de ventanas vinculantes para el propósito indicado no se exponen.
        """
        con = duckdb.connect(":memory:")
        for m in self.manifests(market):
            if m.market is not market:  # defensa adicional
                raise IntegrityError(
                    f"{m.dataset_id} está en el árbol de {market.value} con otro dominio"
                )
            path = (self.root / m.relpath).as_posix()
            view = re.sub(r"[^A-Za-z0-9_]", "_", m.dataset_id)
            where = self.holdout.outside_sql(m.schema.time_column, market, purpose)
            con.execute(f"CREATE VIEW {view} AS SELECT * FROM read_parquet('{path}') WHERE {where}")
        # Un dominio sin ventanas declaradas no expone nada.
        self.holdout.windows_for(market)
        return con

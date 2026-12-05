"""Capa RAW inmutable.

Guarda los bytes originales tal como se obtuvieron de la fuente, con un manifiesto que registra
procedencia y huella SHA-256. Reglas:

* Escribir el mismo contenido dos veces es idempotente.
* Escribir contenido distinto en una ruta existente es un error (``ImmutabilityError``).
* Si la fuente publica una suma de verificación y no coincide, el archivo NO se guarda.
* Los archivos se marcan como solo lectura; ``verify`` detecta cualquier alteración posterior.
* REAL y OTC viven en árboles de directorios distintos.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from oracle.domain import Market
from oracle.logging_setup import get_logger

log = get_logger("storage.raw")

_SAFE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-]*$")


class IntegrityError(RuntimeError):
    """El contenido no coincide con su huella declarada o almacenada."""


class ImmutabilityError(RuntimeError):
    """Intento de sobrescribir un archivo RAW con contenido diferente."""


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while block := fh.read(chunk):
            h.update(block)
    return h.hexdigest()


def make_read_only(path: Path) -> None:
    os.chmod(path, stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)


def atomic_write(path: Path, content: bytes) -> None:
    """Escribe en un temporal del mismo directorio y lo renombra (atómico en Windows y POSIX)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=path.suffix)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def _safe_component(value: str, what: str) -> str:
    if not _SAFE.match(value) or ".." in value:
        raise ValueError(f"{what} no válido para una ruta: {value!r}")
    return value


@dataclass(frozen=True)
class RawRecord:
    relpath: str
    sha256: str
    size_bytes: int
    market: Market
    source: str
    asset: str
    data_type: str
    source_url: str | None
    upstream_checksum: str | None
    upstream_checksum_verified: bool
    retrieved_at: str

    def to_json(self) -> str:
        d = asdict(self)
        d["market"] = self.market.value
        return json.dumps(d, indent=2, ensure_ascii=False, sort_keys=True)

    @classmethod
    def from_json(cls, text: str) -> RawRecord:
        d = json.loads(text)
        d["market"] = Market(d["market"])
        return cls(**d)


class RawStore:
    def __init__(self, raw_root: Path) -> None:
        self.root = Path(raw_root)

    def _path_for(
        self, market: Market, source: str, asset: str, data_type: str, filename: str
    ) -> Path:
        parts = [
            _safe_component(source, "source"),
            _safe_component(asset, "asset"),
            _safe_component(data_type, "data_type"),
            _safe_component(filename, "filename"),
        ]
        return self.root / market.storage_dir / Path(*parts)

    @staticmethod
    def _manifest_path(path: Path) -> Path:
        return path.with_name(path.name + ".manifest.json")

    def put_bytes(
        self,
        content: bytes,
        *,
        market: Market,
        source: str,
        asset: str,
        data_type: str,
        filename: str,
        source_url: str | None = None,
        upstream_sha256: str | None = None,
    ) -> RawRecord:
        digest = sha256_bytes(content)
        if upstream_sha256 is not None and upstream_sha256.lower() != digest:
            raise IntegrityError(
                f"{filename}: SHA-256 {digest} no coincide con la suma publicada {upstream_sha256}"
            )
        path = self._path_for(market, source, asset, data_type, filename)
        mpath = self._manifest_path(path)
        if path.exists():
            existing = sha256_file(path)
            if existing != digest:
                raise ImmutabilityError(f"{path} ya existe con otro contenido ({existing})")
            log.info("raw_idempotent", extra={"path": str(path), "sha256": digest})
            return RawRecord.from_json(mpath.read_text(encoding="utf-8"))

        record = RawRecord(
            relpath=path.relative_to(self.root).as_posix(),
            sha256=digest,
            size_bytes=len(content),
            market=market,
            source=source,
            asset=asset,
            data_type=data_type,
            source_url=source_url,
            upstream_checksum=upstream_sha256,
            upstream_checksum_verified=upstream_sha256 is not None,
            retrieved_at=datetime.now(UTC).isoformat(),
        )
        atomic_write(path, content)
        make_read_only(path)
        atomic_write(mpath, record.to_json().encode("utf-8"))
        make_read_only(mpath)
        log.info(
            "raw_stored", extra={"path": record.relpath, "sha256": digest, "bytes": len(content)}
        )
        return record

    def find(
        self, *, market: Market, source: str, asset: str, data_type: str, filename: str
    ) -> RawRecord | None:
        """Devuelve el registro existente (verificando su huella) o ``None``."""
        path = self._path_for(market, source, asset, data_type, filename)
        mpath = self._manifest_path(path)
        if not mpath.is_file():
            return None
        record = RawRecord.from_json(mpath.read_text(encoding="utf-8"))
        if not self.verify(record):
            raise IntegrityError(f"{record.relpath}: el archivo RAW no coincide con su manifiesto")
        return record

    def path_of(self, record: RawRecord) -> Path:
        return self.root / record.relpath

    def verify(self, record: RawRecord) -> bool:
        path = self.path_of(record)
        return path.is_file() and sha256_file(path) == record.sha256

    def read_bytes(self, record: RawRecord) -> bytes:
        data = self.path_of(record).read_bytes()
        if sha256_bytes(data) != record.sha256:
            raise IntegrityError(f"{record.relpath}: el contenido RAW fue alterado")
        return data

    def records(self, market: Market | None = None) -> list[RawRecord]:
        base = self.root / market.storage_dir if market else self.root
        out = [
            RawRecord.from_json(p.read_text(encoding="utf-8"))
            for p in sorted(base.rglob("*.manifest.json"))
        ]
        return out

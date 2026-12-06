"""M007 · Agente 2 (microestructura) — utilidades comunes.

- Descarga cortés desde Binance Vision (≥ 1 s entre peticiones, User-Agent «ORACLE-research/0.1»).
- Guarda los archivos SIN MODIFICAR en data/raw/m007_microstructure/ y registra URL, SHA-256 y
  tamaño en data/raw/m007_microstructure/manifest.json.
- GUARDA DEV: solo se descargan archivos de datos cuyo periodo esté dentro de
  [2022-01-01, 2023-12-31]. Los listados del bucket (solo nombres) se permiten para comprobar la
  cobertura de fechas posterior, pero nunca se descarga un archivo de datos de 2024-2026.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "m007_microstructure"
DERIVED = ROOT / "data" / "derived" / "m007_microstructure"
MANIFEST = RAW / "manifest.json"
RESULTS_JSON = ROOT / "experiments" / "results" / "M007_microstructure.json"

LIST_URL = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
FILE_BASE = "https://data.binance.vision/"
UA = "ORACLE-research/0.1"
MIN_GAP_S = 1.0
DEV_START = date(2022, 1, 1)
DEV_END = date(2023, 12, 31)
BUDGET_BYTES = 6 * 1024**3  # tope total de descarga de la misión para este agente

_last_request = 0.0


def _polite_wait() -> None:
    global _last_request
    dt = time.monotonic() - _last_request
    if dt < MIN_GAP_S:
        time.sleep(MIN_GAP_S - dt)
    _last_request = time.monotonic()


def http_get(url: str, *, retries: int = 5) -> bytes | None:
    """GET con cortesía y reintentos. Devuelve None si 404."""
    for attempt in range(retries):
        _polite_wait()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                data: bytes = r.read()
                return data
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code in (418, 429):
                raise SystemExit(f"límite de peticiones ({e.code}): {url}") from e
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            pass
        time.sleep(2**attempt)
    raise SystemExit(f"no se pudo descargar {url}")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ----------------------------------------------------------------------------- manifiesto
def load_manifest() -> dict[str, Any]:
    if MANIFEST.exists():
        m: dict[str, Any] = json.loads(MANIFEST.read_text(encoding="utf-8"))
        return m
    return {
        "description": (
            "M007 agente 2 (microestructura). Archivos de Binance Vision guardados sin modificar. "
            "Licencia: Vision Dataset Terms (CC BY-NC-SA 4.0), uso de investigación histórica "
            "personal no productiva (§4.1). Solo periodo DEV 2022-01-01…2023-12-31 para datos; "
            "los listados del bucket solo aportan nombres/fechas."
        ),
        "user_agent": UA,
        "min_seconds_between_requests": MIN_GAP_S,
        "files": [],
    }


def save_manifest(m: dict[str, Any]) -> None:
    m["n_files"] = len(m["files"])
    m["total_bytes"] = int(sum(f["size"] for f in m["files"]))
    m["data_bytes"] = int(sum(f["size"] for f in m["files"] if f["kind"] == "data"))
    tmp = MANIFEST.with_suffix(".tmp")
    tmp.write_text(json.dumps(m, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(MANIFEST)


def record(m: dict[str, Any], url: str, path: Path, data: bytes, kind: str, **extra: Any) -> None:
    rel = str(path.relative_to(ROOT))
    m["files"] = [f for f in m["files"] if f["path"] != rel]
    m["files"].append(
        {
            "url": url,
            "path": rel,
            "sha256": sha256(data),
            "size": len(data),
            "kind": kind,
            "downloaded_at": datetime.now(UTC).isoformat(timespec="seconds"),
            **extra,
        }
    )


# ----------------------------------------------------------------------------- guarda DEV
_DATE_RE = re.compile(r"(\d{4})-(\d{2})(?:-(\d{2}))?\.zip$")


def file_period(name: str) -> tuple[date, date]:
    """Periodo [inicio, fin] cubierto por un archivo diario (AAAA-MM-DD) o mensual (AAAA-MM)."""
    mt = _DATE_RE.search(name)
    if not mt:
        raise ValueError(f"nombre sin fecha: {name}")
    y, mo = int(mt.group(1)), int(mt.group(2))
    if mt.group(3):
        d = date(y, mo, int(mt.group(3)))
        return d, d
    nxt = date(y + (mo == 12), mo % 12 + 1, 1)
    return date(y, mo, 1), date.fromordinal(nxt.toordinal() - 1)


def assert_dev(name: str) -> None:
    a, b = file_period(name)
    if a < DEV_START or b > DEV_END:
        raise PermissionError(f"GUARDA DEV: {name} cae fuera de 2022-01-01…2023-12-31")


def download_data_file(m: dict[str, Any], key: str, *, verify_checksum: bool = True) -> Path:
    """Descarga un archivo de datos de Vision (clave S3 «data/futures/...zip») si no existe.

    Verifica el SHA-256 contra el «.CHECKSUM» publicado por Binance.
    """
    name = key.rsplit("/", 1)[-1]
    assert_dev(name)
    path = RAW / key.removeprefix("data/futures/um/")
    if path.exists():
        return path
    used = sum(f["size"] for f in m["files"])
    url = FILE_BASE + key
    data = http_get(url)
    if data is None:
        raise FileNotFoundError(url)
    if used + len(data) > BUDGET_BYTES:
        raise SystemExit("se superaría el presupuesto de 6 GB")
    extra: dict[str, Any] = {}
    if verify_checksum:
        chk = http_get(url + ".CHECKSUM")
        if chk is not None:
            published = chk.decode().split()[0].strip().lower()
            if published != sha256(data):
                raise SystemExit(f"SHA-256 no coincide con .CHECKSUM: {url}")
            extra["binance_checksum_verified"] = True
        else:
            extra["binance_checksum_verified"] = False
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_bytes(data)
    tmp.replace(path)
    record(m, url, path, data, "data", **extra)
    save_manifest(m)
    return path


# ----------------------------------------------------------------------------- listados S3
_KEY_RE = re.compile(
    r"<Contents><Key>([^<]+)</Key><LastModified>([^<]+)</LastModified>"
    r"<ETag>[^<]*</ETag><Size>(\d+)</Size>"
)
_PREFIX_RE = re.compile(r"<CommonPrefixes><Prefix>([^<]+)</Prefix></CommonPrefixes>")


def list_prefix(
    m: dict[str, Any], prefix: str, *, delimiter: str | None = "/", store_as: str | None = None
) -> tuple[list[tuple[str, str, int]], list[str]]:
    """Lista un prefijo del bucket (paginado). Devuelve (objetos, subprefijos).

    Las páginas XML se guardan sin modificar en data/raw/m007_microstructure/listings/.
    """
    objs: list[tuple[str, str, int]] = []
    prefs: list[str] = []
    marker = ""
    page = 0
    while True:
        q = {"prefix": prefix}
        if delimiter:
            q["delimiter"] = delimiter
        if marker:
            q["marker"] = marker
        url = LIST_URL + "?" + urllib.parse.urlencode(q)
        body = http_get(url)
        assert body is not None
        if store_as:
            p = RAW / "listings" / f"{store_as}__p{page:02d}.xml"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(body)
            record(m, url, p, body, "listing")
        text = body.decode()
        found = [(k, lm, int(s)) for k, lm, s in _KEY_RE.findall(text)]
        fprefs = _PREFIX_RE.findall(text)
        objs += found
        prefs += fprefs
        page += 1
        if "<IsTruncated>true</IsTruncated>" not in text:
            break
        nm = re.search(r"<NextMarker>([^<]+)</NextMarker>", text)
        if nm:
            marker = nm.group(1)
        else:
            cands = [o[0] for o in found] + fprefs
            if not cands:
                break
            marker = max(cands)
    if store_as:
        save_manifest(m)
    return objs, prefs

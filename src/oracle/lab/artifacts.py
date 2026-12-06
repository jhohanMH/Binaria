"""Artefactos congelados de modelos: guardado local, huella del archivo y huella de predicciones.

Los modelos entrenados con datos de Binance Vision NO se publican (la licencia no autoriza
MODEL_DISTRIBUTION; ``config/licenses.yaml``). Se publican:
- el SHA-256 del archivo local (ancla: el archivo usado en el cribado es el prerregistrado);
- una huella de predicciones: SHA-256 de las probabilidades calibradas, redondeadas a 1e-9, sobre
  filas fijas del descubrimiento. Quien reentrene de forma determinista con los mismos datos y
  versiones puede verificarla sin acceder al archivo.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import joblib
import numpy as np

ARTIFACT_DIR = Path("data") / "derived" / "models"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prediction_fingerprint(p: np.ndarray) -> str:
    q = np.round(np.asarray(p, dtype=float), 9)
    q = np.where(np.isfinite(q), q, -1.0)
    return hashlib.sha256(q.tobytes()).hexdigest()


def save(obj: Any, root: Path, name: str) -> tuple[Path, str]:
    path = root / ARTIFACT_DIR / f"{name}.joblib"
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(obj, path, compress=3)
    return path, sha256_file(path)


def load_verified(root: Path, name: str, expected_sha256: str) -> Any:
    path = root / ARTIFACT_DIR / f"{name}.joblib"
    got = sha256_file(path)
    if got != expected_sha256:
        raise RuntimeError(f"artefacto {name}: SHA-256 {got} ≠ prerregistrado {expected_sha256}")
    return joblib.load(path)

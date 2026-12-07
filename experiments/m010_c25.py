"""M010.1 — Evaluador de C25 con el meta-modelo LightGBM CONGELADO de EXP-0006.

C25 = META[REV_Z[k=5, θ=2]] sobre ETHUSDT, vencimiento 900 s, τ = 0,57.

Reutiliza sin copiar el canal congelado:
- `oracle.lab.features.build`;
- `exp_0006_screening.apply_hmm`;
- la regla REV_Z de `oracle.lab.rules`;
- los artefactos verificados por SHA-256 con `load_verified`.

La decisión es idéntica a `exp_0007_confirmation.direction`.

Estados por minuto de decisión t (cierre de la vela t):
- **EVENTO_BASE**: |z5| ≥ 2 con datos válidos. Termina en ACEPTADA (p ≥ τ) o RECHAZADA (p < τ).
- **DATOS_INSUFICIENTES**: |z5| ≥ 2, pero la ventana de 305 velas consecutivas o los datos del
  otro activo no son válidos (`feat_ok` falso). El canal congelado no opera.
- **SIN_EVENTO**: el resto.

Solo usa información ≤ t: las variables y el filtro HMM son causales (invariancia de prefijo en
las pruebas).

Licencia: el meta-modelo se entrenó con Binance Vision. Solo se usa aquí, en local, con datos
publicados (investigación histórica): no se aloja, no se distribuye y no se ejecuta en vivo
(config/licenses.yaml; DEC-039).
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exp_0005_discovery as X  # noqa: N812
import exp_0006_screening as S  # noqa: N812
import exp_0007_confirmation as C7  # noqa: N812

from oracle.lab import features as F  # noqa: N812
from oracle.lab.artifacts import load_verified
from oracle.lab.rules import all_rules

ROOT = X.ROOT
CANDS_SHA256 = "5bb574152de6517b14ef03ab11899d8a68edd3103e3353f0523afe3d9e65e86d"
C25_INDEX = 24  # candidates[24] = C25
STATES = ("ACEPTADA", "RECHAZADA", "DATOS_INSUFICIENTES", "SIN_EVENTO")


class C25Evaluator:
    def __init__(self, cands_path: Path = C7.CANDS, expected_sha256: str = CANDS_SHA256) -> None:
        raw = cands_path.read_bytes()
        got = hashlib.sha256(raw).hexdigest()
        if got != expected_sha256:
            raise RuntimeError(f"candidatas: SHA-256 {got} ≠ congelado {expected_sha256}")
        self.spec: dict[str, Any] = json.loads(raw)
        c = self.spec["candidates"][C25_INDEX]
        if not (
            c["kind"] == "meta"
            and c["base"] == "REV_Z[k=5,theta=2]"
            and c["asset"] == "ETHUSDT"
            and int(c["horizon"]) == 900
            and float(c["tau"]) == 0.57
        ):
            raise RuntimeError(f"la candidata 25 no es C25: {c}")
        self.c = c
        self.tau = float(c["tau"])
        art = self.spec["model_artifacts"][f"META_{c['base']}_900"]
        self.model_sha256 = art["sha256"]
        self.model = load_verified(ROOT, Path(art["file"]).stem, art["sha256"])
        self.hmm = {
            a: load_verified(ROOT, f"EXP-0006_HMM_{a}", self.spec["hmm_artifacts"][a]["sha256"])
            for a in X.ASSETS
        }
        self.rule = {r.key: r for r in all_rules()}[c["base"]]

    def frames(self, eth: pl.DataFrame, btc: pl.DataFrame) -> dict[str, pl.DataFrame]:
        """Variables y régimen HMM exactamente como en EXP-0006/0007 (otro activo = cruce)."""
        raw = {"ETHUSDT": eth, "BTCUSDT": btc}
        out = {}
        for a in X.ASSETS:
            other = raw["ETHUSDT" if a == "BTCUSDT" else "BTCUSDT"]
            out[a] = S.apply_hmm(F.build(raw[a], other), self.hmm[a])
        return out

    def matrix(self, fs: dict[str, pl.DataFrame]) -> tuple[np.ndarray, list[str]]:
        cols = F.feature_columns(fs["BTCUSDT"])
        names = [*cols, "asset_eth"]
        if self.model["features"] != names:
            raise RuntimeError("variables distintas de las congeladas")
        xm = fs["ETHUSDT"].select(cols).to_numpy().astype(np.float32)
        k = X.ASSETS.index("ETHUSDT")
        return np.column_stack([xm, np.full(xm.shape[0], float(k), dtype=np.float32)]), names

    def decide(self, fs: dict[str, pl.DataFrame]) -> pl.DataFrame:
        f = fs["ETHUSDT"]
        x, _ = self.matrix(fs)
        ok = f.get_column("feat_ok").to_numpy()
        p = np.full(f.height, np.nan)
        if ok.any():
            p[ok] = np.mean([mm.predict(x[ok]) for mm in self.model["models"].values()], axis=0)
        base = self.rule.direction(f)
        z5 = f.get_column("z_r5").to_numpy().astype(float)
        cand = np.isfinite(z5) & (np.abs(z5) >= float(self.c["base_params"]["theta"]))
        decision = np.where(np.isfinite(p) & (p >= self.tau), base, 0).astype(np.int8)
        status = np.full(f.height, "SIN_EVENTO", dtype=object)
        status[cand & ~ok] = "DATOS_INSUFICIENTES"
        status[(base != 0) & (decision != 0)] = "ACEPTADA"
        status[(base != 0) & (decision == 0)] = "RECHAZADA"
        return pl.DataFrame(
            {
                "signal_ts": (f.get_column("ts_open").dt.epoch("s") + 60).to_numpy(),
                "z5": z5,
                "base": base.astype(np.int8),
                "p": p,
                "decision": decision,
                "status": status.astype(str),
            }
        )

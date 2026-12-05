"""Punto único de construcción de los componentes a partir de la configuración."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from oracle.config import OracleConfig, find_project_root, load_config
from oracle.research.hypothesis_registry import HypothesisRegistry
from oracle.storage.datasets import DatasetStore
from oracle.storage.holdout import HoldoutPolicy
from oracle.storage.raw_store import RawStore


@dataclass(frozen=True)
class Workspace:
    cfg: OracleConfig
    raw: RawStore
    holdout: HoldoutPolicy
    datasets: DatasetStore
    hypotheses: HypothesisRegistry

    @classmethod
    def open(cls, root: Path | str | None = None) -> Workspace:
        cfg = load_config(root if root is not None else find_project_root())
        data = cfg.path("data_dir")
        holdout = HoldoutPolicy(
            cfg.settings.protected_windows, cfg.path("logs_dir") / "holdout_access.jsonl"
        )
        return cls(
            cfg=cfg,
            raw=RawStore(data / "raw"),
            holdout=holdout,
            datasets=DatasetStore(data, holdout, cfg.licenses, repo_root=cfg.root),
            hypotheses=HypothesisRegistry(
                cfg.path("knowledge_dir") / "hypotheses" / "registry.jsonl"
            ),
        )

"""AUD-0003 — Auditoría de integridad de todos los datasets normalizados.

Para cada dataset: filas esperadas y reales, primer/último instante, duplicados, huecos, marcas de
calidad, hash (manifiesto y recalculado), procedencia, re-derivación desde RAW y re-verificación
HOY de la suma SHA-256 publicada por Binance para cada archivo RAW (detecta reemplazos aguas
arriba). Además: cruce minuto a minuto de velas spot de 1 min con velas reconstruidas desde
operaciones agregadas (BTCUSDT y ETHUSDT, 2024-01-01..07).

Uso: uv run python audits/scripts/data_integrity_audit.py
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from oracle.audit.integrity import audit_dataset, crosscheck_bars_vs_trades
from oracle.domain import UseCase
from oracle.ingestion import binance_vision as bv
from oracle.storage.datasets import code_version
from oracle.storage.raw_store import RawRecord
from oracle.workspace import Workspace

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "audits" / "evidence" / "AUD-0003_data_integrity.json"
DATASETS = json.loads((ROOT / "audits/evidence/AUD-0002_datasets.json").read_text(encoding="utf-8"))
ORIGINAL_V1 = [
    "real_bars.BTCUSDT.a8b84e2188a27755",
    "real_bars.ETHUSDT.68b1e788548817c8",
    "real_trades.BTCUSDT.a3c8b28bad6f70d9",
]


def main() -> None:
    ws = Workspace.open(ROOT)
    client = bv.HttpClient(ws.cfg.settings.network)
    cache: dict[str, str] = {}

    def upstream(r: RawRecord) -> str:
        if r.relpath not in cache:
            assert r.source_url is not None
            name = r.source_url.rsplit("/", 1)[1]
            cache[r.relpath] = bv.parse_checksum(
                client.get(r.source_url + ".CHECKSUM").decode("ascii"), name
            )
        return cache[r.relpath]

    series = {}
    for m in ws.datasets.manifests():
        series[m.dataset_id] = audit_dataset(ws, m.dataset_id, recheck_upstream=upstream)
        print(m.dataset_id, "ok", flush=True)
    cross = {}
    for sym in ("BTCUSDT", "ETHUSDT"):
        bars = ws.datasets.load(
            DATASETS[f"spot_klines_1m_{sym}_2024W01"]["dataset_id"],
            purpose="methodology",
            use=UseCase.METHODOLOGY,
        )
        trades = ws.datasets.load(
            DATASETS[f"spot_aggTrades_{sym}_2024W01"]["dataset_id"],
            purpose="methodology",
            use=UseCase.METHODOLOGY,
        )
        cross[sym] = crosscheck_bars_vs_trades(bars, trades)
    payload = {
        "audit": "AUD-0003",
        "run_at": datetime.now(UTC).isoformat(),
        "code_version": code_version(ROOT),
        "v1_datasets_still_present_and_identical": {
            d: (d in series and series[d]["sha256_manifest"] == series[d]["sha256_recomputed"])
            for d in ORIGINAL_V1
        },
        "v1_klines_rebuild_same_id": {
            "BTCUSDT": DATASETS["spot_klines_1m_BTCUSDT_2024W01"]["dataset_id"] == ORIGINAL_V1[0],
            "ETHUSDT": DATASETS["spot_klines_1m_ETHUSDT_2024W01"]["dataset_id"] == ORIGINAL_V1[1],
        },
        "upstream_checksums_rechecked": len(cache),
        "series": series,
        "crosscheck_klines_vs_aggTrades": cross,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()

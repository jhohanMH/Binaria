"""Interfaz de línea de comandos de ORACLE.

Ejemplos::

    oracle doctor
    oracle fetch-binance --symbol BTCUSDT --type klines --start 2024-01-01 --end 2024-01-07
    oracle datasets --market REAL
    oracle label-summary --dataset <id> --horizon 60 --every 60
    oracle hypotheses verify
    oracle sample-size --payout 0.80 --edge 0.02 --tests 100
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
from datetime import date, datetime, time, timedelta
from importlib import metadata
from pathlib import Path

import yaml

from oracle.decision.expected_value import PayoffSpec, breakeven_win_probability, required_trades
from oracle.domain import Market, TieRule, UseCase
from oracle.ingestion.pipeline import ingest_binance
from oracle.labels.contract import (
    ContractSpec,
    decision_grid,
    label_contracts,
    outcome_counts,
    price_series,
)
from oracle.logging_setup import configure_logging
from oracle.quality.validators import QualityParams, assess
from oracle.research.hypothesis_registry import HypothesisSpec
from oracle.workspace import Workspace


def _cmd_doctor(args: argparse.Namespace) -> int:

    ws = Workspace.open(args.root)
    pkgs = {
        p: metadata.version(p) for p in ("polars", "duckdb", "numpy", "scipy", "pydantic", "pyyaml")
    }
    report = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "packages": pkgs,
        "project_root": str(ws.cfg.root),
        "live_trading_enabled": ws.cfg.risk.live_trading_enabled,
        "protected_windows": {
            k.value: (
                None
                if v is None
                else {
                    w.name: [
                        w.kind.value,
                        w.start.isoformat(),
                        w.end.isoformat() if w.end else None,
                        ws.holdout.access_count(w.name),
                    ]
                    for w in v
                }
            )
            for k, v in ws.cfg.settings.protected_windows.items()
        },
        "protected_window_accesses_logged": ws.holdout.access_count(),
        "licensed_sources": {
            k: [u.value for u in t.permitted_uses] for k, t in ws.cfg.licenses.sources.items()
        },
        "assets": {
            m.value: {a.asset: a.verification.value for a in getattr(ws.cfg.markets, m.value)}
            for m in Market
        },
        "raw_files": len(ws.raw.records()),
        "datasets": len(ws.datasets.manifests()),
        "hypotheses_ledger_head": ws.hypotheses.verify(),
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


def _cmd_fetch_binance(args: argparse.Namespace) -> int:

    ws = Workspace.open(args.root)
    m = ingest_binance(
        ws,
        symbol=args.symbol,
        data_type=args.type,
        start=date.fromisoformat(args.start),
        end=date.fromisoformat(args.end),
        interval=args.interval,
        allow_windows=args.allow_window,
        reason=args.reason,
    )
    print(
        json.dumps(
            {
                "dataset_id": m.dataset_id,
                "rows": m.n_rows,
                "time": [m.time_start, m.time_end],
                "quality": m.quality_status,
                "checks": {
                    c["name"]: [c["status"], c["count"], c["detail"]] for c in m.quality["checks"]
                },
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def _cmd_datasets(args: argparse.Namespace) -> int:

    ws = Workspace.open(args.root)
    market = Market(args.market) if args.market else None
    for m in ws.datasets.manifests(market):
        ok = ws.datasets.verify(m.dataset_id)
        q, origin = ws.datasets.latest_quality(m.dataset_id)
        print(
            f"{m.dataset_id}\t{m.market.value}\t{m.n_rows}\t{m.time_start} → {m.time_end}\t"
            f"calidad={q} ({origin})\thuella={'OK' if ok else 'ALTERADA'}"
        )
    return 0


def _cmd_reassess(args: argparse.Namespace) -> int:

    ws = Workspace.open(args.root)
    m = ws.datasets.manifest(args.dataset)
    # Lectura de auditoría de calidad: no es análisis predictivo, pero se registra igualmente.
    # Auditoría de calidad: propósito metodológico; las ventanas protegidas siguen vinculando.
    df = ws.datasets.load(args.dataset, purpose="methodology", use=UseCase.METHODOLOGY)
    params = QualityParams(stale_seconds=60.0) if m.table == "real_trades" else QualityParams()
    report = assess(df, m.schema, params)
    ws.datasets.add_quality_assessment(args.dataset, report, args.reason)
    print(
        json.dumps(
            {
                "dataset_id": m.dataset_id,
                "quality": report.status.value,
                "checks": {c.name: [c.status.value, c.count, c.detail] for c in report.checks},
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def _cmd_label_summary(args: argparse.Namespace) -> int:

    ws = Workspace.open(args.root)
    man = ws.datasets.manifest(args.dataset)
    # Recuento descriptivo: propósito metodológico (las ventanas protegidas siguen vinculando).
    df = ws.datasets.load(args.dataset, purpose="methodology", use=UseCase.METHODOLOGY)
    series = price_series(df, man.schema)
    asset_cfg = ws.cfg.markets.get(man.market, man.asset)
    exp = ws.cfg.expirations
    spec = ContractSpec(
        market=man.market,
        horizon_seconds=args.horizon,
        entry_latency_seconds=exp.decision_to_entry_latency_seconds,
        max_staleness_seconds=exp.max_staleness_seconds[args.horizon],
        price_decimals=asset_cfg.price_decimals,
    )
    t0 = series.frame.get_column("ts").min()
    t1 = series.frame.get_column("ts").max()
    assert isinstance(t0, datetime) and isinstance(t1, datetime)
    # Primera decisión: primer múltiplo de `every` posterior a la primera observación.
    epoch = datetime.combine(t0.date(), time(), t0.tzinfo)
    steps = int((t0 - epoch).total_seconds() // args.every) + 1
    start = epoch + timedelta(seconds=steps * args.every)
    end = t1 - timedelta(seconds=args.horizon + exp.decision_to_entry_latency_seconds)
    labels = label_contracts(series, decision_grid(start, end, args.every), spec)
    counts = outcome_counts(labels)
    n = labels.height
    print(
        json.dumps(
            {
                "dataset": args.dataset,
                "resolution": series.resolution.value,
                "price_description": series.description,
                "horizon_seconds": args.horizon,
                "decisions": n,
                "counts": counts,
                "fractions": {k: round(v / n, 6) for k, v in counts.items()} if n else {},
                "nota": "Estadística descriptiva de etiquetas; NO es una validación predictiva.",
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def _cmd_hypotheses(args: argparse.Namespace) -> int:

    ws = Workspace.open(args.root)
    reg = ws.hypotheses
    if args.action == "seed":
        seed = Path(args.file)
        specs = yaml.safe_load(seed.read_text(encoding="utf-8"))["hypotheses"]
        existing = reg.states()
        added = 0
        for raw in specs:
            spec = HypothesisSpec.model_validate(raw)
            if spec.id in existing:
                continue
            reg.propose(spec)
            added += 1
        print(f"propuestas añadidas: {added}; cabeza del registro: {reg.verify()}")
    elif args.action == "verify":
        print(f"registro íntegro; cabeza: {reg.verify()}")
    else:
        for hid, st in sorted(reg.states().items()):
            print(f"{hid}\t{st.status.value}\t{st.spec.title}")
    return 0


def _cmd_sample_size(args: argparse.Namespace) -> int:

    payoff = PayoffSpec(payout_net=args.payout, tie_rule=TieRule.REFUND)
    p0 = breakeven_win_probability(payoff)
    n = required_trades(p0, args.edge, alpha=args.alpha, power=args.power, n_tests=args.tests)
    print(
        json.dumps(
            {
                "payout_net": args.payout,
                "breakeven_win_probability": round(p0, 6),
                "target_win_probability": round(p0 + args.edge, 6),
                "alpha": args.alpha,
                "power": args.power,
                "hypotheses_tested": args.tests,
                "independent_trades_required": n,
                "supuestos": (
                    "operaciones independientes, sin empates, prueba binomial unilateral, "
                    "Bonferroni"
                ),
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="oracle", description="ORACLE — investigación cuantitativa")
    p.add_argument("--root", default=None, help="raíz del proyecto (por defecto se busca config/)")
    p.add_argument("--log-level", default="WARNING")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="diagnóstico de entorno y configuración").set_defaults(
        fn=_cmd_doctor
    )

    f = sub.add_parser(
        "fetch-binance", help="ingesta desde data.binance.vision (solo investigación)"
    )
    f.add_argument("--symbol", required=True)
    f.add_argument("--type", choices=["klines", "aggTrades"], required=True)
    f.add_argument("--start", required=True)
    f.add_argument("--end", required=True)
    f.add_argument("--interval", default="1m")
    f.add_argument(
        "--allow-window",
        action="append",
        default=[],
        help="autoriza explícitamente una ventana protegida (repetible; queda registrado)",
    )
    f.add_argument("--reason", default=None, help="motivo obligatorio si se autoriza una ventana")
    f.set_defaults(fn=_cmd_fetch_binance)

    d = sub.add_parser("datasets", help="lista datasets y verifica su huella")
    d.add_argument("--market", choices=[m.value for m in Market])
    d.set_defaults(fn=_cmd_datasets)

    ra = sub.add_parser("reassess", help="reevalúa la calidad de un dataset (historial anexo)")
    ra.add_argument("--dataset", required=True)
    ra.add_argument("--reason", required=True)
    ra.set_defaults(fn=_cmd_reassess)

    lab = sub.add_parser("label-summary", help="recuento descriptivo de etiquetas contractuales")
    lab.add_argument("--dataset", required=True)
    lab.add_argument("--horizon", type=int, choices=[60, 300, 900], required=True)
    lab.add_argument("--every", type=int, default=60, help="segundos entre decisiones")
    lab.set_defaults(fn=_cmd_label_summary)

    h = sub.add_parser("hypotheses", help="registro de hipótesis")
    h.add_argument("action", choices=["list", "verify", "seed"])
    h.add_argument("--file", default="knowledge/hypotheses/initial_hypotheses.yaml")
    h.set_defaults(fn=_cmd_hypotheses)

    s = sub.add_parser("sample-size", help="operaciones necesarias para detectar una ventaja")
    s.add_argument("--payout", type=float, required=True, help="pago neto, p. ej. 0.80")
    s.add_argument(
        "--edge", type=float, required=True, help="ventaja sobre el equilibrio, p. ej. 0.02"
    )
    s.add_argument("--alpha", type=float, default=0.05)
    s.add_argument("--power", type=float, default=0.80)
    s.add_argument("--tests", type=int, default=1, help="nº de hipótesis evaluadas (Bonferroni)")
    s.set_defaults(fn=_cmd_sample_size)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    configure_logging(args.log_level)
    return int(args.fn(args))


if __name__ == "__main__":
    raise SystemExit(main())

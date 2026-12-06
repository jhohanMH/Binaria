from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from oracle.config import ConfigError, load_config
from oracle.domain import Market, VerificationStatus


def _patch(project: Path, name: str, mutate) -> None:  # type: ignore[no-untyped-def]
    path = project / "config" / name
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    mutate(data)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def test_repository_config_is_valid(project: Path) -> None:
    cfg = load_config(project)
    assert cfg.risk.live_trading_enabled is False
    real = {a.asset for a in cfg.markets.REAL}
    otc = {a.asset for a in cfg.markets.OTC}
    assert real.isdisjoint(otc)
    assert cfg.expirations.horizons_seconds == [60, 300, 900]
    assert cfg.settings.protected_windows[Market.OTC] is None
    windows = {w.name: w for w in cfg.settings.protected_windows[Market.REAL] or []}
    holdout = windows["HISTORICAL_BLIND_HOLDOUT"]
    # La reserva original (v1.0) se conserva con las mismas fechas.
    assert (holdout.start.isoformat(), holdout.end.isoformat() if holdout.end else None) == (
        "2026-01-01T00:00:00+00:00",
        "2026-12-01T00:00:00+00:00",
    )
    prospective = windows["PROSPECTIVE_TEST"]
    assert prospective.end is None and prospective.registered_at < prospective.start
    assert set(cfg.licenses.sources) == {"binance_vision"}
    # Ninguna fuente OTC está verificada: no existe vía legítima comprobada.
    assert all(a.verification is not VerificationStatus.VERIFIED for a in cfg.markets.OTC)


def test_live_trading_cannot_be_enabled(project: Path) -> None:
    _patch(project, "risk.yaml", lambda d: d.update(live_trading_enabled=True))
    with pytest.raises(ConfigError, match="dinero real"):
        load_config(project)


@pytest.mark.parametrize("key,value", [("martingale_multiplier", 2.0), ("recover_losses", True)])
def test_unknown_risk_keys_are_rejected(project: Path, key: str, value: object) -> None:
    _patch(project, "risk.yaml", lambda d: d.update({key: value}))
    with pytest.raises(ConfigError):
        load_config(project)


def test_martingale_stake_policy_rejected(project: Path) -> None:
    _patch(project, "risk.yaml", lambda d: d.update(stake_policy="MARTINGALE"))
    with pytest.raises(ConfigError):
        load_config(project)


def test_fail_quality_must_halt(project: Path) -> None:
    _patch(project, "risk.yaml", lambda d: d.update(halt_on_data_quality=["WARN"]))
    with pytest.raises(ConfigError, match="FAIL"):
        load_config(project)


def test_otc_asset_requires_suffix_and_platform_quote(project: Path) -> None:
    _patch(project, "markets.yaml", lambda d: d["OTC"][0].update(asset="EURUSD"))
    with pytest.raises(ConfigError):
        load_config(project)


def test_asset_in_both_domains_rejected(project: Path) -> None:
    def mutate(d: dict) -> None:  # type: ignore[type-arg]
        clone = dict(d["OTC"][0])
        clone.update(asset="BTCUSDT")
        d["OTC"].append(clone)

    _patch(project, "markets.yaml", mutate)
    with pytest.raises(ConfigError):
        load_config(project)


def test_verified_source_requires_license(project: Path) -> None:
    _patch(project, "markets.yaml", lambda d: d["REAL"][0].update(license=None))
    with pytest.raises(ConfigError, match="license"):
        load_config(project)


def test_windows_require_explicit_utc(project: Path) -> None:
    _patch(
        project,
        "settings.yaml",
        lambda d: d["protected_windows"]["REAL"][1].update(start="2026-01-01T00:00:00"),
    )
    with pytest.raises(ConfigError):
        load_config(project)


def _win(d: dict[str, Any], name: str) -> dict[str, Any]:
    """Ventana protegida REAL por nombre (las pruebas no dependen del orden del YAML)."""
    (w,) = [x for x in d["protected_windows"]["REAL"] if x["name"] == name]
    return w  # type: ignore[no-any-return]


def test_overlapping_windows_rejected(project: Path) -> None:
    _patch(
        project,
        "settings.yaml",
        lambda d: _win(d, "EXCLUSION_2026_12_01_TO_06").update(start="2026-11-15T00:00:00Z"),
    )
    with pytest.raises(ConfigError, match="solapan"):
        load_config(project)


def test_prospective_window_must_be_registered_before_its_data(project: Path) -> None:
    _patch(
        project,
        "settings.yaml",
        lambda d: _win(d, "PROSPECTIVE_TEST").update(registered_at="2026-12-07T00:00:00Z"),
    )
    with pytest.raises(ConfigError, match="antes de su primer dato"):
        load_config(project)


def test_only_prospective_window_may_be_open(project: Path) -> None:
    _patch(
        project,
        "settings.yaml",
        lambda d: _win(d, "HISTORICAL_BLIND_HOLDOUT").update(end=None),
    )
    with pytest.raises(ConfigError, match="abierta"):
        load_config(project)


def test_license_cannot_permit_live_execution(project: Path) -> None:
    _patch(
        project,
        "licenses.yaml",
        lambda d: d["sources"]["binance_vision"]["permitted_uses"].append("LIVE_EXECUTION"),
    )
    with pytest.raises(ConfigError):
        load_config(project)


def test_verified_source_must_be_licensed(project: Path) -> None:
    _patch(project, "licenses.yaml", lambda d: d.update(sources={}))
    with pytest.raises(ConfigError, match="licencia"):
        load_config(project)


def test_staleness_must_be_shorter_than_horizon(project: Path) -> None:
    _patch(project, "expirations.yaml", lambda d: d["max_staleness_seconds"].update({60: 60}))
    with pytest.raises(ConfigError):
        load_config(project)

from __future__ import annotations

from pathlib import Path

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
    assert cfg.settings.holdout[Market.OTC] is None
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


def test_holdout_requires_explicit_utc(project: Path) -> None:
    _patch(
        project, "settings.yaml", lambda d: d["holdout"]["REAL"].update(start="2026-01-01T00:00:00")
    )
    with pytest.raises(ConfigError):
        load_config(project)


def test_staleness_must_be_shorter_than_horizon(project: Path) -> None:
    _patch(project, "expirations.yaml", lambda d: d["max_staleness_seconds"].update({60: 60}))
    with pytest.raises(ConfigError):
        load_config(project)

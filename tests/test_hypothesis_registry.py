from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from oracle.domain import Market
from oracle.research.hypothesis_registry import (
    HypothesisRegistry,
    HypothesisSpec,
    HypothesisStatus,
    LedgerCorruptError,
    RegistryError,
)
from tests.conftest import PROJECT_ROOT

S = HypothesisStatus


def draft(hid: str = "H-100", **kw: object) -> HypothesisSpec:
    base: dict[str, object] = dict(
        id=hid,
        title="Hipótesis de prueba",
        description="Descripción suficientemente larga.",
        sources=[{"kind": "RESEARCHER", "title": "prueba"}],
        rationale="r",
        markets=[Market.REAL],
    )
    base.update(kw)
    return HypothesisSpec.model_validate(base)


def full(hid: str = "H-100", **kw: object) -> HypothesisSpec:
    return draft(
        hid,
        math_definition="x_t > 0",
        expected_result="P(CALL_WIN) > breakeven",
        proposed_test="binomial unilateral en walk-forward",
        data_requirements="aggTrades",
        horizons_seconds=[60],
        variables=["x"],
        **kw,
    )


@pytest.fixture
def reg(tmp_path: Path) -> HypothesisRegistry:
    return HypothesisRegistry(tmp_path / "registry.jsonl")


def test_seed_file_loads_as_proposals(reg: HypothesisRegistry) -> None:
    seed = yaml.safe_load(
        (PROJECT_ROOT / "knowledge/hypotheses/initial_hypotheses.yaml").read_text()
    )
    for raw in seed["hypotheses"]:
        reg.propose(HypothesisSpec.model_validate(raw))
    states = reg.states()
    assert len(states) == 15
    assert {s.status for s in states.values()} == {S.PROPUESTA}
    assert states["H-015"].spec.markets == [Market.OTC]
    assert len(reg.verify()) == 64


def test_cannot_investigate_before_registration(reg: HypothesisRegistry) -> None:
    reg.propose(draft())
    with pytest.raises(RegistryError, match="no permitida"):
        reg.transition("H-100", S.EN_INVESTIGACION, "empezamos a mirar los datos")


def test_registration_requires_complete_spec(reg: HypothesisRegistry) -> None:
    reg.propose(draft())
    with pytest.raises(RegistryError, match="faltan"):
        reg.register(draft())


def test_spec_is_frozen_after_registration(reg: HypothesisRegistry) -> None:
    reg.propose(draft())
    reg.register(full())
    assert reg.get("H-100").status is S.REGISTRADA
    with pytest.raises(RegistryError, match="congelada"):
        reg.register(full(parameters={"umbral": 3}))
    # La única vía de cambio es una hipótesis nueva que la sustituye.
    reg.propose(draft("H-101", supersedes="H-100"))
    assert reg.get("H-100").spec.parameters == {}


def test_full_lifecycle_requires_evidence(reg: HypothesisRegistry) -> None:
    reg.propose(draft())
    reg.register(full())
    reg.transition("H-100", S.EN_INVESTIGACION, "inicio del experimento EXP-0001")
    with pytest.raises(RegistryError, match="evidencia"):
        reg.transition("H-100", S.VALIDADA_INTERNAMENTE, "parece funcionar bien")
    with pytest.raises(RegistryError, match="evidencia"):
        reg.transition("H-100", S.RECHAZADA, "no funciona en absoluto")
    reg.transition("H-100", S.RECHAZADA, "EV inferior a cero fuera de muestra", ["EXP-0001"])
    st = reg.get("H-100")
    assert st.status is S.RECHAZADA and len(st.history) == 4  # nada se borra
    with pytest.raises(RegistryError):
        reg.transition("H-100", S.EN_INVESTIGACION, "reabrir tras ver resultados")


def test_reason_required(reg: HypothesisRegistry) -> None:
    reg.propose(draft())
    with pytest.raises(RegistryError, match="motivo"):
        reg.transition("H-100", S.RECHAZADA, "no")


def test_duplicate_and_dangling_supersedes(reg: HypothesisRegistry) -> None:
    reg.propose(draft())
    with pytest.raises(RegistryError, match="ya existe"):
        reg.propose(draft())
    with pytest.raises(RegistryError, match="inexistente"):
        reg.propose(draft("H-200", supersedes="H-999"))


def _lines(reg: HypothesisRegistry) -> list[str]:
    return reg.path.read_text(encoding="utf-8").splitlines()


def test_tampering_is_detected(reg: HypothesisRegistry) -> None:
    reg.propose(draft())
    reg.register(full())
    reg.transition("H-100", S.EN_INVESTIGACION, "inicio del experimento EXP-0001")
    original = _lines(reg)

    edited = json.loads(original[1])
    edited["payload"]["spec"]["math_definition"] = "x_t > 5"  # cambio retrospectivo
    reg.path.write_text("\n".join([original[0], json.dumps(edited), original[2]]) + "\n")
    with pytest.raises(LedgerCorruptError, match="hash"):
        reg.verify()

    reg.path.write_text("\n".join([original[0], original[2]]) + "\n")  # borrado intermedio
    with pytest.raises(LedgerCorruptError):
        reg.verify()

    reg.path.write_text("\n".join(original) + "\n")
    reg.verify()

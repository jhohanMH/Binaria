"""Registro de hipótesis con prerregistro y libro de eventos de solo anexión.

Garantías:
* Cada evento (PROPOSE, REGISTER, TRANSITION) se anexa a ``registry.jsonl`` con un hash SHA-256
  encadenado al evento anterior: editar o borrar un evento intermedio rompe la cadena.
* La especificación queda CONGELADA al registrarse (REGISTRADA). Cambiarla exige una hipótesis
  nueva con ``supersedes``; la original permanece visible.
* No se puede investigar (EN_INVESTIGACION) una hipótesis que no esté registrada: así la
  definición matemática y la prueba existen antes de ver resultados.
* Las hipótesis rechazadas nunca se eliminan.

Limitación conocida: alguien con acceso al archivo podría reescribir TODA la cadena con hashes
recalculados. La mitigación es versionar el archivo en git y anotar el hash de cabeza en los
informes (ver KNOWN_LIMITATIONS).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from oracle.domain import Market


class HypothesisStatus(StrEnum):
    PROPUESTA = "PROPUESTA"
    REGISTRADA = "REGISTRADA"
    EN_INVESTIGACION = "EN_INVESTIGACION"
    VALIDADA_INTERNAMENTE = "VALIDADA_INTERNAMENTE"
    RECHAZADA = "RECHAZADA"
    PENDIENTE_VALIDACION_PROSPECTIVA = "PENDIENTE_VALIDACION_PROSPECTIVA"
    VALIDADA_PROSPECTIVAMENTE = "VALIDADA_PROSPECTIVAMENTE"


S = HypothesisStatus
TRANSITIONS: dict[HypothesisStatus, set[HypothesisStatus]] = {
    S.PROPUESTA: {S.RECHAZADA},  # PROPUESTA -> REGISTRADA solo mediante register()
    S.REGISTRADA: {S.EN_INVESTIGACION, S.RECHAZADA},
    S.EN_INVESTIGACION: {S.VALIDADA_INTERNAMENTE, S.RECHAZADA},
    S.VALIDADA_INTERNAMENTE: {S.PENDIENTE_VALIDACION_PROSPECTIVA, S.RECHAZADA},
    S.PENDIENTE_VALIDACION_PROSPECTIVA: {S.VALIDADA_PROSPECTIVAMENTE, S.RECHAZADA},
    S.VALIDADA_PROSPECTIVAMENTE: {S.RECHAZADA},  # degradación posterior
    S.RECHAZADA: set(),
}
EVIDENCE_REQUIRED = {
    S.VALIDADA_INTERNAMENTE,
    S.VALIDADA_PROSPECTIVAMENTE,
    S.PENDIENTE_VALIDACION_PROSPECTIVA,
}

GENESIS = "0" * 64


class RegistryError(ValueError):
    """Operación no permitida por las reglas del registro."""


class LedgerCorruptError(RuntimeError):
    """La cadena de eventos no es íntegra."""


class SourceRef(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[
        "BOOK", "PAPER", "DOCUMENTATION", "USER_DIRECTIVE", "DISCOVERY_ENGINE", "RESEARCHER"
    ]
    author: str | None = None
    title: str
    section: str | None = None  # página o sección, cuando se haya consultado
    note: str | None = None


class HypothesisSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^H-\d{3,4}$")
    title: str = Field(min_length=5)
    description: str = Field(min_length=10)
    sources: list[SourceRef] = Field(min_length=1)
    rationale: str
    markets: list[Market] = Field(min_length=1)
    assets: list[str] = Field(default_factory=list)
    horizons_seconds: list[int] = Field(default_factory=list)
    variables: list[str] = Field(default_factory=list)
    parameters: dict[str, Any] = Field(default_factory=dict)
    math_definition: str | None = None
    expected_result: str | None = None
    proposed_test: str | None = None
    data_requirements: str | None = None
    supersedes: str | None = None

    def canonical_hash(self) -> str:
        return _sha(_canonical(self.model_dump(mode="json")))

    def missing_for_registration(self) -> list[str]:
        required = ("math_definition", "expected_result", "proposed_test", "data_requirements")
        missing = [f for f in required if not getattr(self, f)]
        if not self.horizons_seconds:
            missing.append("horizons_seconds")
        if not self.variables:
            missing.append("variables")
        return missing


@dataclass
class HypothesisState:
    id: str
    status: HypothesisStatus
    spec: HypothesisSpec
    spec_hash: str
    registered_at: str | None = None
    history: list[dict[str, Any]] = field(default_factory=list)


def _canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class HypothesisRegistry:
    def __init__(self, ledger_path: Path) -> None:
        self.path = Path(ledger_path)

    # --------------------------------------------------------------- lectura / replay
    def _events(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines if line.strip()]

    def verify(self) -> str:
        """Verifica cadena de hashes y reglas de todos los eventos. Devuelve el hash de cabeza."""
        self._replay(self._events(), verify=True)
        events = self._events()
        return events[-1]["hash"] if events else GENESIS

    def states(self) -> dict[str, HypothesisState]:
        return self._replay(self._events(), verify=True)

    def get(self, hid: str) -> HypothesisState:
        st = self.states()
        if hid not in st:
            raise RegistryError(f"hipótesis desconocida: {hid}")
        return st[hid]

    def _replay(self, events: list[dict[str, Any]], verify: bool) -> dict[str, HypothesisState]:
        states: dict[str, HypothesisState] = {}
        prev = GENESIS
        for i, ev in enumerate(events):
            if verify:
                body = {k: v for k, v in ev.items() if k != "hash"}
                if ev.get("seq") != i:
                    raise LedgerCorruptError(f"secuencia rota en el evento {i}")
                if ev.get("prev_hash") != prev:
                    raise LedgerCorruptError(f"encadenamiento roto en el evento {i}")
                if _sha(_canonical(body)) != ev.get("hash"):
                    raise LedgerCorruptError(f"hash inválido en el evento {i} (contenido alterado)")
            prev = ev["hash"]
            try:
                self._apply(states, ev)
            except RegistryError as exc:
                raise LedgerCorruptError(
                    f"evento {i} viola las reglas del registro: {exc}"
                ) from exc
        return states

    @staticmethod
    def _apply(states: dict[str, HypothesisState], ev: dict[str, Any]) -> None:  # noqa: PLR0912
        hid, kind, payload = ev["hypothesis_id"], ev["event"], ev["payload"]
        if kind == "PROPOSE":
            if hid in states:
                raise RegistryError(f"{hid} ya existe")
            spec = HypothesisSpec.model_validate(payload["spec"])
            if spec.id != hid:
                raise RegistryError("id del evento distinto del id de la especificación")
            if spec.supersedes and spec.supersedes not in states:
                raise RegistryError(
                    f"supersedes apunta a una hipótesis inexistente: {spec.supersedes}"
                )
            states[hid] = HypothesisState(hid, S.PROPUESTA, spec, spec.canonical_hash())
        elif kind == "REGISTER":
            st = states.get(hid)
            if st is None:
                raise RegistryError(f"{hid} no ha sido propuesta")
            if st.status is not S.PROPUESTA:
                raise RegistryError(
                    f"{hid} está en {st.status}: la especificación ya está congelada"
                )
            spec = HypothesisSpec.model_validate(payload["spec"])
            if spec.id != hid:
                raise RegistryError("id distinto")
            missing = spec.missing_for_registration()
            if missing:
                raise RegistryError(f"{hid}: faltan campos para registrar: {missing}")
            if payload.get("spec_hash") != spec.canonical_hash():
                raise RegistryError("spec_hash no coincide con la especificación")
            st.spec, st.spec_hash, st.status, st.registered_at = (
                spec,
                spec.canonical_hash(),
                S.REGISTRADA,
                ev["ts"],
            )
        elif kind == "TRANSITION":
            st = states.get(hid)
            if st is None:
                raise RegistryError(f"{hid} desconocida")
            to = S(payload["to"])
            if S(payload["from"]) is not st.status:
                raise RegistryError(
                    f"{hid}: estado origen declarado {payload['from']} != {st.status}"
                )
            if to not in TRANSITIONS[st.status]:
                raise RegistryError(f"{hid}: transición {st.status} -> {to} no permitida")
            if not payload.get("reason") or len(str(payload["reason"]).strip()) < 10:
                raise RegistryError("toda transición requiere un motivo (>= 10 caracteres)")
            if to in EVIDENCE_REQUIRED and not payload.get("evidence"):
                raise RegistryError(f"la transición a {to} requiere referencias de evidencia")
            if (
                st.status is S.EN_INVESTIGACION
                and to is S.RECHAZADA
                and not payload.get("evidence")
            ):
                raise RegistryError("rechazar tras investigar requiere referencias de evidencia")
            st.status = to
        else:
            raise RegistryError(f"tipo de evento desconocido: {kind}")
        states[hid].history.append(
            {
                "seq": ev["seq"],
                "ts": ev["ts"],
                "event": kind,
                **{k: v for k, v in payload.items() if k != "spec"},
            }
        )

    # ------------------------------------------------------------------- escritura
    def _append(self, hid: str, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        events = self._events()
        states = self._replay(events, verify=True)
        body = {
            "seq": len(events),
            "ts": datetime.now(UTC).isoformat(),
            "event": kind,
            "hypothesis_id": hid,
            "payload": payload,
            "prev_hash": events[-1]["hash"] if events else GENESIS,
        }
        ev = {**body, "hash": _sha(_canonical(body))}
        self._apply(states, ev)  # valida reglas antes de escribir
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(_canonical(ev) + "\n")
        return ev

    def propose(self, spec: HypothesisSpec) -> dict[str, Any]:
        return self._append(
            spec.id,
            "PROPOSE",
            {"spec": spec.model_dump(mode="json"), "spec_hash": spec.canonical_hash()},
        )

    def register(self, spec: HypothesisSpec) -> dict[str, Any]:
        """Congela la especificación completa. Debe hacerse ANTES de mirar resultados."""
        return self._append(
            spec.id,
            "REGISTER",
            {"spec": spec.model_dump(mode="json"), "spec_hash": spec.canonical_hash()},
        )

    def transition(
        self, hid: str, to: HypothesisStatus, reason: str, evidence: list[str] | None = None
    ) -> dict[str, Any]:
        current = self.get(hid).status
        return self._append(
            hid,
            "TRANSITION",
            {"from": current.value, "to": to.value, "reason": reason, "evidence": evidence or []},
        )

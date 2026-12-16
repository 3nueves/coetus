"""Raíz del agregado Contract: unidades, interfaces y registro de handoff."""
from dataclasses import dataclass, replace
from datetime import datetime

from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.exceptions.contract import (
    ArtifactAlreadyDeliveredError,
    ArtifactAlreadyReservedError,
    ArtifactNotOwnedError,
    DuplicateUnitError,
    EmptyContractError,
    EmptyCriterionError,
    InterfaceArtifactNotOwnedError,
    UnitAgentNotInTeamError,
    UnitAlreadyDeliveredError,
    UnitNotFoundError,
    UnitNotReservedError,
    UnknownInterfaceUnitError,
)
from coetus.execution.domain.services.contract_rules import (
    assert_acyclic_dependencies,
    assert_known_dependencies,
    assert_unique_artifact_owners,
)
from coetus.execution.domain.value_objects.artifact_status import (
    DELIVERED_STATUS,
    RESERVED_STATUS,
)
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration
from coetus.execution.domain.value_objects.unit_status import (
    DELIVERED_UNIT_STATUS,
    UnitStatus,
)
from coetus.shared.domain.exceptions import ValidationError


@dataclass
class Contract:
    """Contrato de una tarea: unidades, artefactos, interfaces y handoff."""

    id: str
    task_id: str
    team_id: str
    member_ids: list[str]
    units: list[Unit]
    interfaces: list[InterfaceDeclaration]
    handoff_log: list[str]
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        if not self.task_id.strip():
            raise ValidationError("el contrato necesita una tarea")
        if not self.team_id.strip():
            raise ValidationError("el contrato necesita un equipo")
        if not self.member_ids:
            raise ValidationError("el contrato necesita al menos un miembro")
        if not self.units:
            raise EmptyContractError()
        seen: set[str] = set()
        for unit in self.units:
            if unit.id in seen:
                raise DuplicateUnitError(unit.id)
            seen.add(unit.id)
        for unit in self.units:
            if not unit.title.strip() or not unit.criterion.strip():
                raise EmptyCriterionError(unit.id)
        for unit in self.units:
            if unit.agent_id not in self.member_ids:
                raise UnitAgentNotInTeamError(unit.id, unit.agent_id)
        assert_unique_artifact_owners(self.units)
        assert_known_dependencies(self.units)
        assert_acyclic_dependencies(self.units)
        unit_ids = {unit.id for unit in self.units}
        resolved: list[InterfaceDeclaration] = []
        for interface in self.interfaces:
            if interface.produces not in unit_ids:
                raise UnknownInterfaceUnitError(interface.produces)
            if interface.consumes not in unit_ids:
                raise UnknownInterfaceUnitError(interface.consumes)
            producing = self.find_unit(interface.produces)
            paths = producing.artifact_paths()
            artifact = interface.artifact or (paths[0] if paths else "")
            if artifact not in paths:
                raise InterfaceArtifactNotOwnedError(interface.produces, artifact)
            resolved.append(replace(interface, artifact=artifact))
        self.interfaces = resolved

    def find_unit(self, unit_id: str) -> Unit | None:
        """Devuelve la unidad con ese identificador, o None."""
        for unit in self.units:
            if unit.id == unit_id:
                return unit
        return None

    def assert_can_write(self, unit_id: str, artifact_path: str) -> None:
        """Comprueba, sin tocar estado, que la unidad puede escribir ese artefacto."""
        unit = self.find_unit(unit_id)
        if unit is None:
            raise UnitNotFoundError(unit_id)
        if unit.artifact(artifact_path) is None:
            raise ArtifactNotOwnedError(unit_id, artifact_path)

    def reserve_artifact(self, unit_id: str, artifact_path: str) -> Artifact:
        """Reserva un artefacto propio (libre → reservado) y lo devuelve."""
        self.assert_can_write(unit_id, artifact_path)
        unit = self.find_unit(unit_id)
        index = next(
            index
            for index, artifact in enumerate(unit.artifacts)
            if artifact.path == artifact_path
        )
        artifact = unit.artifacts[index]
        if artifact.status.value == RESERVED_STATUS:
            raise ArtifactAlreadyReservedError(artifact_path)
        if artifact.status.value == DELIVERED_STATUS:
            raise ArtifactAlreadyDeliveredError(artifact_path)
        unit.artifacts[index] = artifact.reserve()
        return unit.artifacts[index]

    def deliver_unit(self, unit_id: str) -> str:
        """Entrega la unidad, pasa sus artefactos a entregado y devuelve la línea."""
        unit = self.find_unit(unit_id)
        if unit is None:
            raise UnitNotFoundError(unit_id)
        if unit.status.value == DELIVERED_UNIT_STATUS:
            raise UnitAlreadyDeliveredError(unit_id)
        if any(artifact.status.value != RESERVED_STATUS for artifact in unit.artifacts):
            raise UnitNotReservedError(unit_id)
        unit.artifacts = [artifact.deliver() for artifact in unit.artifacts]
        unit.status = UnitStatus(DELIVERED_UNIT_STATUS)
        line = f"{unit.id} entregada por {unit.agent_id}: {', '.join(unit.artifact_paths())}"
        self.handoff_log.append(line)
        return line

    def release_reserved_artifacts(self) -> list[str]:
        """Devuelve a libre los artefactos reservados de las unidades no entregadas."""
        lines: list[str] = []
        for unit in self.units:
            reserved = [
                artifact for artifact in unit.artifacts
                if artifact.status.value == RESERVED_STATUS
            ]
            if not reserved:
                continue
            unit.artifacts = [
                artifact.release() if artifact.status.value == RESERVED_STATUS else artifact
                for artifact in unit.artifacts
            ]
            line = f"{unit.id} liberada: {', '.join(artifact.path for artifact in reserved)}"
            self.handoff_log.append(line)
            lines.append(line)
        return lines

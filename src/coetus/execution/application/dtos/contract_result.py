"""DTOs de salida del contrato, sus unidades y su registro de handoff."""
from dataclasses import dataclass
from datetime import datetime

from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.entities.unit import Unit


@dataclass(frozen=True)
class ArtifactResult:
    """Vista de un artefacto del contrato."""

    path: str
    unit_id: str
    status: str

    @classmethod
    def from_artifact(cls, artifact: Artifact) -> "ArtifactResult":
        """Convierte el artefacto de dominio en DTO."""
        return cls(path=artifact.path, unit_id=artifact.unit_id, status=artifact.status.value)


@dataclass(frozen=True)
class UnitResult:
    """Vista de una unidad del contrato."""

    id: str
    title: str
    agent_id: str
    artifacts: list[ArtifactResult]
    depends_on: list[str]
    criterion: str
    status: str

    @classmethod
    def from_entity(cls, unit: Unit) -> "UnitResult":
        """Convierte la unidad de dominio en DTO."""
        return cls(
            id=unit.id,
            title=unit.title,
            agent_id=unit.agent_id,
            artifacts=[ArtifactResult.from_artifact(artifact) for artifact in unit.artifacts],
            depends_on=list(unit.depends_on),
            criterion=unit.criterion,
            status=unit.status.value,
        )


@dataclass(frozen=True)
class InterfaceResult:
    """Vista de una interfaz declarada en el contrato."""

    signature: str
    produces: str
    consumes: str
    artifact: str


@dataclass(frozen=True)
class ContractResult:
    """Vista completa del contrato."""

    contract_id: str
    task_id: str
    team_id: str
    member_ids: list[str]
    units: list[UnitResult]
    interfaces: list[InterfaceResult]
    handoff: list[str]
    created_at: datetime

    @classmethod
    def from_entity(cls, contract: Contract) -> "ContractResult":
        """Convierte el agregado de dominio en DTO."""
        return cls(
            contract_id=contract.id,
            task_id=contract.task_id,
            team_id=contract.team_id,
            member_ids=list(contract.member_ids),
            units=[UnitResult.from_entity(unit) for unit in contract.units],
            interfaces=[
                InterfaceResult(
                    signature=interface.signature,
                    produces=interface.produces,
                    consumes=interface.consumes,
                    artifact=interface.artifact,
                )
                for interface in contract.interfaces
            ],
            handoff=list(contract.handoff_log),
            created_at=contract.created_at,
        )


@dataclass(frozen=True)
class UnitListResult:
    """Contenedor paginado de unidades."""

    items: list[UnitResult]
    total: int
    page: int
    per_page: int

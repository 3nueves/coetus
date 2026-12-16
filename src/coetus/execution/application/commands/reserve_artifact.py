"""Caso de uso que reserva un artefacto del contrato."""
from coetus.execution.application.dtos.contract_result import ArtifactResult
from coetus.execution.application.interfaces.contract_repository import ContractRepository
from coetus.execution.domain.events.artifact_reserved import ArtifactReserved
from coetus.execution.domain.exceptions.contract import (
    ArtifactAlreadyReservedError,
    ContractNotFoundError,
)
from coetus.shared.application.interfaces.event_bus import EventBus


class ReserveArtifact:
    """Reserva un artefacto en nombre de la unidad que lo posee."""

    def __init__(
        self,
        contract_repository: ContractRepository | None = None,
        event_bus: EventBus | None = None,
    ) -> None:
        self._contract_repo = contract_repository
        self._event_bus = event_bus

    async def execute(self, contract_id: str, unit_id: str, artifact_path: str) -> ArtifactResult:
        """Reserva el artefacto y publica ArtifactReserved."""
        contract = await self._contract_repo.find_by_id(contract_id)
        if contract is None:
            raise ContractNotFoundError(contract_id)
        artifact = contract.reserve_artifact(unit_id, artifact_path)
        ok = await self._contract_repo.reserve_artifact(contract_id, unit_id, artifact_path)
        if not ok:
            raise ArtifactAlreadyReservedError(artifact_path)
        if self._event_bus is not None:
            await self._event_bus.publish(
                ArtifactReserved.for_artifact(
                    contract_id=contract_id,
                    unit_id=unit_id,
                    path=artifact_path,
                )
            )
        return ArtifactResult.from_artifact(artifact)

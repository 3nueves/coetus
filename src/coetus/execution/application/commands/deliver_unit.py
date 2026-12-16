"""Caso de uso que entrega una unidad del contrato."""
from coetus.execution.application.dtos.contract_result import UnitResult
from coetus.execution.application.interfaces.contract_repository import ContractRepository
from coetus.execution.domain.events.unit_delivered import UnitDelivered
from coetus.execution.domain.exceptions.contract import (
    ContractNotFoundError,
    UnitNotReservedError,
)
from coetus.shared.application.interfaces.event_bus import EventBus


class DeliverUnit:
    """Entrega una unidad: cambio de estado y línea en el contrato."""

    def __init__(
        self,
        contract_repository: ContractRepository | None = None,
        event_bus: EventBus | None = None,
    ) -> None:
        self._contract_repo = contract_repository
        self._event_bus = event_bus

    async def execute(self, contract_id: str, unit_id: str) -> UnitResult:
        """Entrega la unidad y publica UnitDelivered."""
        contract = await self._contract_repo.find_by_id(contract_id)
        if contract is None:
            raise ContractNotFoundError(contract_id)
        line = contract.deliver_unit(unit_id)
        ok = await self._contract_repo.deliver_unit(contract_id, unit_id, line)
        if not ok:
            raise UnitNotReservedError(unit_id)
        unit = contract.find_unit(unit_id)
        if self._event_bus is not None:
            await self._event_bus.publish(
                UnitDelivered.for_unit(
                    contract_id=contract_id,
                    unit_id=unit_id,
                    agent_id=unit.agent_id,
                    paths=unit.artifact_paths(),
                    handoff_line=line,
                )
            )
        return UnitResult.from_entity(unit)

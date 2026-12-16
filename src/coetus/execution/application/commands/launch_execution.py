"""Caso de uso que lanza la ejecución de un contrato sobre un workspace."""
from datetime import datetime, timezone
from uuid import uuid4

from coetus.execution.application.dtos.execution_dto import ExecutionDTO
from coetus.execution.application.interfaces.contract_repository import ContractRepository
from coetus.execution.application.interfaces.execution_repository import ExecutionRepository
from coetus.execution.domain.entities.execution import Execution
from coetus.execution.domain.exceptions.contract import ContractNotFoundError
from coetus.execution.domain.services.dependency_order import order_units
from coetus.execution.domain.value_objects.execution_status import (
    PENDING_EXECUTION_STATUS,
    ExecutionStatus,
)
from coetus.execution.domain.value_objects.workspace_path import WorkspacePath


class LaunchExecution:
    """Crea la ejecución de un contrato con su plan en orden de dependencias."""

    def __init__(
        self,
        contract_repository: ContractRepository | None = None,
        execution_repository: ExecutionRepository | None = None,
        price_per_million_tokens: float = 0.0,
    ) -> None:
        self._contract_repo = contract_repository
        self._execution_repo = execution_repository
        self._price_per_million_tokens = price_per_million_tokens

    async def execute(self, contract_id: str, workspace: str) -> ExecutionDTO:
        """Crea la ejecución en estado pendiente y la persiste."""
        contract = await self._contract_repo.find_by_id(contract_id)
        if contract is None:
            raise ContractNotFoundError(contract_id)
        workspace_path = WorkspacePath(workspace)
        now = datetime.now(timezone.utc)
        execution = Execution(
            id=str(uuid4()),
            contract_id=contract.id,
            workspace=workspace_path,
            status=ExecutionStatus(PENDING_EXECUTION_STATUS),
            unit_ids=[unit.id for unit in order_units(contract.units)],
            outcomes=[],
            created_at=now,
            updated_at=now,
            finished_at=None,
        )
        await self._execution_repo.save(execution)
        return ExecutionDTO.from_entity(execution, self._price_per_million_tokens)

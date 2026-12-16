"""Query que devuelve una ejecución con el resultado de cada unidad."""
from coetus.execution.application.dtos.execution_dto import ExecutionDTO
from coetus.execution.application.interfaces.execution_repository import ExecutionRepository
from coetus.execution.domain.exceptions.execution import ExecutionNotFoundError


class GetExecution:
    """Lee el estado de la ejecución y el resultado de cada unidad del plan."""

    def __init__(
        self,
        execution_repository: ExecutionRepository | None = None,
        price_per_million_tokens: float = 0.0,
    ) -> None:
        self._execution_repo = execution_repository
        self._price_per_million_tokens = price_per_million_tokens

    async def execute(self, execution_id: str) -> ExecutionDTO:
        """Devuelve la ejecución o lanza ExecutionNotFoundError."""
        execution = await self._execution_repo.find_by_id(execution_id)
        if execution is None:
            raise ExecutionNotFoundError(execution_id)
        return ExecutionDTO.from_entity(execution, self._price_per_million_tokens)

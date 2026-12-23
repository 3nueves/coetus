"""Query que lista las ejecuciones más recientes con el resultado de cada unidad."""
from coetus.execution.application.dtos.execution_dto import ExecutionDTO
from coetus.execution.application.interfaces.execution_repository import ExecutionRepository

DEFAULT_LIMIT = 20
MIN_LIMIT = 1
MAX_LIMIT = 100


def _bounded_limit(limit: int | None) -> int:
    """Acota el límite al rango [MIN_LIMIT, MAX_LIMIT]; sin valor, el de por defecto."""
    if limit is None:
        return DEFAULT_LIMIT
    return max(MIN_LIMIT, min(limit, MAX_LIMIT))


class ListExecutions:
    """Lee las ejecuciones más recientes con el resultado de cada una de sus unidades."""

    def __init__(
        self,
        execution_repository: ExecutionRepository | None = None,
        price_per_million_tokens: float = 0.0,
    ) -> None:
        self._execution_repo = execution_repository
        self._price_per_million_tokens = price_per_million_tokens

    async def execute(self, limit: int | None = None) -> list[ExecutionDTO]:
        """Devuelve las recientes (la más nueva primero), acotadas al rango del listado."""
        bounded = _bounded_limit(limit)
        executions = await self._execution_repo.find_recent(bounded)
        return [
            ExecutionDTO.from_entity(execution, self._price_per_million_tokens)
            for execution in executions
        ]

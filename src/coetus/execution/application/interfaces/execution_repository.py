"""Puerto de persistencia de la ejecución y sus resultados por unidad."""
from abc import ABC, abstractmethod
from datetime import datetime

from coetus.execution.domain.entities.execution import Execution
from coetus.execution.domain.entities.unit_outcome import UnitOutcome
from coetus.shared.domain.token_usage import TokenUsage


class ExecutionRepository(ABC):
    """Guarda y recupera ejecuciones y aplica sus transiciones guardadas."""

    @abstractmethod
    async def save(self, execution: Execution) -> None: ...

    @abstractmethod
    async def find_by_id(self, execution_id: str) -> Execution | None: ...

    @abstractmethod
    async def mark_running(self, execution_id: str, started_at: datetime) -> bool: ...

    @abstractmethod
    async def record_outcome(
        self,
        execution_id: str,
        outcome: UnitOutcome,
        position: int,
    ) -> None: ...

    @abstractmethod
    async def record_usage(self, execution_id: str, tokens_spent: TokenUsage) -> None: ...

    @abstractmethod
    async def finish(self, execution_id: str, status: str, finished_at: datetime) -> bool: ...

    @abstractmethod
    async def find_recent(self, limit: int) -> list[Execution]:
        """Devuelve las ejecuciones más recientes, con su plan y sus resultados."""
        ...

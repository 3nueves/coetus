"""Puerto de persistencia de tareas."""
from abc import ABC, abstractmethod

from coetus.tasks.domain.entities.task import Task


class TaskRepository(ABC):
    """Guarda y recupera tareas."""

    @abstractmethod
    async def save(self, task: Task) -> None: ...

    @abstractmethod
    async def find_by_id(self, task_id: str) -> Task | None: ...

    @abstractmethod
    async def find_all(self, limit: int | None = None, offset: int = 0) -> list[Task]: ...

    @abstractmethod
    async def count(self) -> int: ...

"""Puerto local para leer tareas desde otro módulo."""
from abc import ABC, abstractmethod

from coetus.tasks.domain.entities.task import Task


class TaskReader(ABC):
    """Lee una tarea por su identificador."""

    @abstractmethod
    async def find_task(self, task_id: str) -> Task | None: ...

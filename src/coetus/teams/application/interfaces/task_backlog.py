"""Puerto local para leer el backlog de tareas con sus dependencias declaradas."""
from abc import ABC, abstractmethod

from coetus.teams.application.dtos.backlog_task import BacklogTask


class TaskBacklog(ABC):
    """Lee el backlog de tareas y sus dependencias declaradas."""

    @abstractmethod
    async def list_backlog(self) -> list[BacklogTask]: ...

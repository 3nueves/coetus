"""Adaptador cross-module: lee la tarea que hay que repartir."""
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.execution.application.interfaces.task_reader import TaskReader
from coetus.tasks.domain.entities.task import Task
from coetus.tasks.infrastructure.repositories.task_repository import SQLAlchemyTaskRepository


class TaskReadAdapter(TaskReader):
    """Delega en el repositorio de tareas."""

    def __init__(self, session: AsyncSession) -> None:
        self._repo = SQLAlchemyTaskRepository(session)

    async def find_task(self, task_id: str) -> Task | None:
        """Devuelve la tarea indicada o None."""
        return await self._repo.find_by_id(task_id)

"""Adaptador cross-module: lee el backlog de tareas para el reparto global."""
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.tasks.infrastructure.repositories.task_repository import SQLAlchemyTaskRepository
from coetus.teams.application.dtos.backlog_task import BacklogTask
from coetus.teams.application.interfaces.task_backlog import TaskBacklog


class BacklogAdapter(TaskBacklog):
    """Delega en el repositorio de tareas."""

    def __init__(self, session: AsyncSession) -> None:
        self._repo = SQLAlchemyTaskRepository(session)

    async def list_backlog(self) -> list[BacklogTask]:
        """Devuelve todas las tareas del backlog sin dependencias declaradas."""
        tasks = await self._repo.find_all()
        return [BacklogTask(task=task) for task in tasks]

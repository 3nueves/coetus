"""Query que devuelve una tarea por su identificador."""
from coetus.tasks.application.dtos.task_result import TaskResult
from coetus.tasks.application.interfaces.task_repository import TaskRepository
from coetus.tasks.domain.exceptions.task import TaskNotFoundError


class GetTask:
    """Lee una tarea concreta del repositorio."""

    def __init__(self, task_repository: TaskRepository | None = None) -> None:
        self._task_repo = task_repository

    async def execute(self, task_id: str) -> TaskResult:
        """Devuelve la tarea o lanza TaskNotFoundError."""
        task = await self._task_repo.find_by_id(task_id)
        if task is None:
            raise TaskNotFoundError(task_id)
        return TaskResult.from_entity(task)

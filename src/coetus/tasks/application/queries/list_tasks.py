"""Query que lista las tareas más recientes primero."""
from coetus.tasks.application.dtos.task_list_result import TaskListResult
from coetus.tasks.application.dtos.task_result import TaskResult
from coetus.tasks.application.interfaces.task_repository import TaskRepository

DEFAULT_PAGE = 1
DEFAULT_PER_PAGE = 20


class ListTasks:
    """Lista las tareas ordenadas por fecha de creación descendente."""

    def __init__(self, task_repository: TaskRepository | None = None) -> None:
        self._task_repo = task_repository

    async def execute(
        self,
        page: int = DEFAULT_PAGE,
        per_page: int = DEFAULT_PER_PAGE,
    ) -> TaskListResult:
        """Devuelve una página de tareas con el total disponible."""
        total = await self._task_repo.count()
        offset = (page - 1) * per_page
        tasks = await self._task_repo.find_all(limit=per_page, offset=offset)
        return TaskListResult(
            items=[TaskResult.from_entity(task) for task in tasks],
            total=total,
            page=page,
            per_page=per_page,
        )

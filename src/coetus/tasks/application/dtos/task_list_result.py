"""DTO de una lista paginada de tareas."""
from dataclasses import dataclass

from coetus.tasks.application.dtos.task_result import TaskResult


@dataclass(frozen=True)
class TaskListResult:
    """Página de tareas con su total."""

    items: list[TaskResult]
    total: int
    page: int
    per_page: int

"""DTO con una tarea del backlog y las tareas de las que depende."""
from dataclasses import dataclass

from coetus.tasks.domain.entities.task import Task


@dataclass(frozen=True)
class BacklogTask:
    """Tarea del backlog y las tareas de las que depende."""

    task: Task
    dependencies: tuple[str, ...] = ()

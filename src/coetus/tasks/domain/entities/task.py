"""Entidad Task: tarea clasificada con su perfil requerido y su criticidad."""
from dataclasses import dataclass
from datetime import datetime

from coetus.tasks.domain.entities.task_status import NEEDS_REVIEW_STATUS, TaskStatus
from coetus.tasks.domain.exceptions.task import EmptyTaskTextError
from coetus.tasks.domain.value_objects.criticity import Criticity
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile


@dataclass
class Task:
    """Tarea que hay que repartir entre agentes."""

    id: str
    text: str
    title: str
    required_profile: RequiredProfile
    criticity: Criticity
    status: TaskStatus
    needs_review: bool
    confidence: float
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise EmptyTaskTextError(self.text)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Task):
            return NotImplemented
        return self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)

    def mark_for_review(self) -> None:
        """Marca la tarea como pendiente de revisión humana."""
        self.needs_review = True
        self.status = TaskStatus(NEEDS_REVIEW_STATUS)

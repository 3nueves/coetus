"""DTO de una tarea clasificada."""
from dataclasses import dataclass
from datetime import datetime

from coetus.tasks.domain.entities.task import Task


@dataclass(frozen=True)
class TaskResult:
    """Vista de una tarea para la capa de presentación."""

    id: str
    text: str
    title: str
    hard: str
    medium: str
    soft: str
    criticity: str
    status: str
    needs_review: bool
    confidence: float
    created_at: datetime

    @classmethod
    def from_entity(cls, task: Task) -> "TaskResult":
        """Construye el DTO a partir de la entidad de dominio."""
        return cls(
            id=task.id,
            text=task.text,
            title=task.title,
            hard=task.required_profile.hard.value,
            medium=task.required_profile.medium.value,
            soft=task.required_profile.soft.value,
            criticity=task.criticity.value,
            status=task.status.value,
            needs_review=task.needs_review,
            confidence=task.confidence,
            created_at=task.created_at,
        )

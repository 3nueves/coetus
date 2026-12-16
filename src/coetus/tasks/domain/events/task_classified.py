"""Evento de dominio emitido al clasificar una tarea."""
from dataclasses import dataclass

from coetus.shared.domain.events import DomainEvent

TASK_CLASSIFIED = "TaskClassified"


@dataclass(frozen=True)
class TaskClassified(DomainEvent):
    """Hecho ocurrido cuando una tarea queda clasificada y guardada."""

    @classmethod
    def for_task(
        cls,
        task_id: str,
        criticity: str,
        needs_review: bool,
        confidence: float,
    ) -> "TaskClassified":
        """Crea el evento de clasificación de una tarea."""
        return cls.create(
            event_type=TASK_CLASSIFIED,
            aggregate_id=task_id,
            aggregate_type="Task",
            payload={
                "criticity": criticity,
                "needs_review": needs_review,
                "confidence": confidence,
            },
        )

"""Value object del estado de una tarea."""
from dataclasses import dataclass

from coetus.shared.domain.exceptions import ValidationError

PENDING_STATUS = "pending"
NEEDS_REVIEW_STATUS = "needs_review"
VALID_STATUSES = frozenset({PENDING_STATUS, NEEDS_REVIEW_STATUS})


@dataclass(frozen=True)
class TaskStatus:
    """Estado de una tarea clasificada."""

    value: str

    def __post_init__(self) -> None:
        if self.value not in VALID_STATUSES:
            raise ValidationError(f"estado de tarea desconocido: {self.value}")

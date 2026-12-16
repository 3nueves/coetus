"""Value object del estado de una ejecución."""
from dataclasses import dataclass

from coetus.shared.domain.exceptions import ValidationError

PENDING_EXECUTION_STATUS = "pendiente"
RUNNING_EXECUTION_STATUS = "en_curso"
COMPLETED_EXECUTION_STATUS = "completada"
FAILED_EXECUTION_STATUS = "fallida"
ESCALATED_EXECUTION_STATUS = "escalada"
VALID_EXECUTION_STATUSES = frozenset(
    {
        PENDING_EXECUTION_STATUS,
        RUNNING_EXECUTION_STATUS,
        COMPLETED_EXECUTION_STATUS,
        FAILED_EXECUTION_STATUS,
        ESCALATED_EXECUTION_STATUS,
    }
)


@dataclass(frozen=True)
class ExecutionStatus:
    """Estado de una ejecución: pendiente, en curso, completada, fallida o escalada."""

    value: str

    def __post_init__(self) -> None:
        if self.value not in VALID_EXECUTION_STATUSES:
            raise ValidationError(f"estado de ejecución inválido: {self.value}")

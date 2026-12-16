"""Value object del estado del resultado de una unidad."""
from dataclasses import dataclass

from coetus.shared.domain.exceptions import ValidationError

DELIVERED_OUTCOME_STATUS = "entregada"
FAILED_OUTCOME_STATUS = "fallida"
ESCALATED_OUTCOME_STATUS = "escalada"
VALID_OUTCOME_STATUSES = frozenset(
    {DELIVERED_OUTCOME_STATUS, FAILED_OUTCOME_STATUS, ESCALATED_OUTCOME_STATUS}
)


@dataclass(frozen=True)
class OutcomeStatus:
    """Estado del resultado de una unidad: entregada, fallida o escalada."""

    value: str

    def __post_init__(self) -> None:
        if self.value not in VALID_OUTCOME_STATUSES:
            raise ValidationError(f"estado de resultado inválido: {self.value}")

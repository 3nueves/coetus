"""Value object del estado de una unidad del contrato."""
from dataclasses import dataclass

from coetus.shared.domain.exceptions import ValidationError

PENDING_UNIT_STATUS = "pendiente"
DELIVERED_UNIT_STATUS = "entregada"
VALID_UNIT_STATUSES = frozenset({PENDING_UNIT_STATUS, DELIVERED_UNIT_STATUS})


@dataclass(frozen=True)
class UnitStatus:
    """Estado de una unidad: pendiente o entregada."""

    value: str

    def __post_init__(self) -> None:
        if self.value not in VALID_UNIT_STATUSES:
            raise ValidationError(f"estado de unidad inválido: {self.value}")

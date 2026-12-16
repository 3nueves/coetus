"""Value object del estado de un artefacto del contrato."""
from dataclasses import dataclass

from coetus.shared.domain.exceptions import ValidationError

FREE_STATUS = "libre"
RESERVED_STATUS = "reservado"
DELIVERED_STATUS = "entregado"
VALID_ARTIFACT_STATUSES = frozenset({FREE_STATUS, RESERVED_STATUS, DELIVERED_STATUS})


@dataclass(frozen=True)
class ArtifactStatus:
    """Estado de un artefacto: libre, reservado o entregado."""

    value: str

    def __post_init__(self) -> None:
        if self.value not in VALID_ARTIFACT_STATUSES:
            raise ValidationError(f"estado de artefacto inválido: {self.value}")

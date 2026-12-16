"""Value object Artifact: la unidad de propiedad del contrato."""
from dataclasses import dataclass, replace

from coetus.execution.domain.exceptions.contract import EmptyArtifactPathError
from coetus.execution.domain.value_objects.artifact_status import (
    DELIVERED_STATUS,
    FREE_STATUS,
    RESERVED_STATUS,
    ArtifactStatus,
)


@dataclass(frozen=True)
class Artifact:
    """Artefacto con su dueño y su estado; inmutable, se reemplaza."""

    path: str
    unit_id: str
    status: ArtifactStatus

    def __post_init__(self) -> None:
        if not self.path.strip():
            raise EmptyArtifactPathError(self.path)

    def reserve(self) -> "Artifact":
        """Devuelve el artefacto reservado (libre → reservado)."""
        return replace(self, status=ArtifactStatus(RESERVED_STATUS))

    def deliver(self) -> "Artifact":
        """Devuelve el artefacto entregado (reservado → entregado)."""
        return replace(self, status=ArtifactStatus(DELIVERED_STATUS))

    def release(self) -> "Artifact":
        """Devuelve el artefacto libre (reservado → libre)."""
        return replace(self, status=ArtifactStatus(FREE_STATUS))

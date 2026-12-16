"""Evento de dominio emitido al reservar un artefacto."""
from dataclasses import dataclass

from coetus.shared.domain.events import DomainEvent

ARTIFACT_RESERVED = "ArtifactReserved"


@dataclass(frozen=True)
class ArtifactReserved(DomainEvent):
    """Hecho ocurrido cuando una unidad reserva uno de sus artefactos."""

    @classmethod
    def for_artifact(cls, contract_id: str, unit_id: str, path: str) -> "ArtifactReserved":
        """Crea el evento de reserva de un artefacto."""
        return cls.create(
            event_type=ARTIFACT_RESERVED,
            aggregate_id=contract_id,
            aggregate_type="Contract",
            payload={"unit_id": unit_id, "path": path},
        )

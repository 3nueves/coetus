"""Evento de dominio base del shared kernel."""
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4


@dataclass(frozen=True)
class DomainEvent:
    """Hecho ocurrido en el dominio que otros módulos pueden consumir."""

    event_id: str
    correlation_id: str | None
    event_type: str
    aggregate_id: str
    aggregate_type: str
    payload: dict
    version: int
    occurred_at: datetime

    @classmethod
    def create(
        cls,
        *,
        event_type: str,
        aggregate_id: str,
        aggregate_type: str,
        payload: dict,
        correlation_id: str | None = None,
        version: int = 1,
    ) -> "DomainEvent":
        """Crea un evento sellado con identificador y fecha UTC."""
        return cls(
            event_id=str(uuid4()),
            correlation_id=correlation_id,
            event_type=event_type,
            aggregate_id=aggregate_id,
            aggregate_type=aggregate_type,
            payload=payload,
            version=version,
            occurred_at=datetime.now(timezone.utc),
        )

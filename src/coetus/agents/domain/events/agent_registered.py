"""Evento de dominio emitido al registrar un agente."""
from dataclasses import dataclass

from coetus.shared.domain.events import DomainEvent

AGENT_REGISTERED = "AgentRegistered"


@dataclass(frozen=True)
class AgentRegistered(DomainEvent):
    """Hecho ocurrido cuando un agente entra en el catálogo."""

    @classmethod
    def for_agent(cls, agent_id: str, name: str) -> "AgentRegistered":
        """Crea el evento de alta de un agente."""
        return cls.create(
            event_type=AGENT_REGISTERED,
            aggregate_id=agent_id,
            aggregate_type="Agent",
            payload={"name": name},
        )

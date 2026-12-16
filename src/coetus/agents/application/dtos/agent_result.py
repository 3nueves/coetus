"""DTO de un agente del catálogo."""
from dataclasses import dataclass
from datetime import datetime

from coetus.agents.domain.entities.agent import Agent


@dataclass(frozen=True)
class AgentResult:
    """Vista de un agente para la capa de presentación."""

    id: str
    name: str
    hard: str
    medium: str
    soft: str
    created_at: datetime

    @classmethod
    def from_entity(cls, agent: Agent) -> "AgentResult":
        """Construye el DTO a partir de la entidad de dominio."""
        return cls(
            id=agent.id,
            name=agent.name,
            hard=agent.profile.hard.value,
            medium=agent.profile.medium.value,
            soft=agent.profile.soft.value,
            created_at=agent.created_at,
        )

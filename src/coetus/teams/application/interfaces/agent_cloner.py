"""Puerto local para registrar en el catálogo los agentes clonados."""
from abc import ABC, abstractmethod

from coetus.agents.domain.entities.agent import Agent


class AgentCloner(ABC):
    """Registra en el catálogo los agentes clonados por el reparto global."""

    @abstractmethod
    async def save_clone(self, agent: Agent) -> None: ...

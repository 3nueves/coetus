"""Puerto local para leer el catálogo de agentes desde otro módulo."""
from abc import ABC, abstractmethod

from coetus.agents.domain.entities.agent import Agent


class AgentCatalog(ABC):
    """Lee los agentes candidatos del catálogo."""

    @abstractmethod
    async def list_agents(self) -> list[Agent]: ...

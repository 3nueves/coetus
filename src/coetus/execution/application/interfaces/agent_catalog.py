"""Puerto local para leer los agentes del catálogo desde otro módulo."""
from abc import ABC, abstractmethod

from coetus.agents.domain.entities.agent import Agent


class AgentCatalog(ABC):
    """Lee los agentes del catálogo para recalcular el score y recomponer una unidad."""

    @abstractmethod
    async def find_by_id(self, agent_id: str) -> Agent | None: ...

    @abstractmethod
    async def list_agents(self) -> list[Agent]: ...

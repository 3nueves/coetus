"""Puerto de persistencia del catálogo de agentes."""
from abc import ABC, abstractmethod

from coetus.agents.domain.entities.agent import Agent


class AgentRepository(ABC):
    """Guarda y recupera agentes del catálogo."""

    @abstractmethod
    async def save(self, agent: Agent) -> None: ...

    @abstractmethod
    async def find_by_id(self, agent_id: str) -> Agent | None: ...

    @abstractmethod
    async def find_all(self, limit: int | None = None, offset: int = 0) -> list[Agent]: ...

    @abstractmethod
    async def count(self) -> int: ...

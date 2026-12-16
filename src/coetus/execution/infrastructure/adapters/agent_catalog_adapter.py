"""Adaptador cross-module: lee el catálogo de agentes para reparar una unidad."""
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.infrastructure.repositories.agent_repository import SQLAlchemyAgentRepository
from coetus.execution.application.interfaces.agent_catalog import AgentCatalog


class AgentCatalogAdapter(AgentCatalog):
    """Delega en el repositorio de agentes del módulo agents."""

    def __init__(self, session: AsyncSession) -> None:
        self._repo = SQLAlchemyAgentRepository(session)

    async def find_by_id(self, agent_id: str) -> Agent | None:
        """Devuelve el agente indicado o None si no está en el catálogo."""
        return await self._repo.find_by_id(agent_id)

    async def list_agents(self) -> list[Agent]:
        """Devuelve todos los agentes del catálogo."""
        return await self._repo.find_all()

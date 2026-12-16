"""Adaptador cross-module: lee el catálogo de agentes para el compositor."""
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.infrastructure.repositories.agent_repository import SQLAlchemyAgentRepository
from coetus.teams.application.interfaces.agent_catalog import AgentCatalog


class AgentCatalogAdapter(AgentCatalog):
    """Delega en el repositorio de agentes."""

    def __init__(self, session: AsyncSession) -> None:
        self._repo = SQLAlchemyAgentRepository(session)

    async def list_agents(self) -> list[Agent]:
        """Devuelve todos los agentes del catálogo."""
        return await self._repo.find_all()

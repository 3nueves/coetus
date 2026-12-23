"""Adaptador cross-module: escribe en el catálogo los agentes clonados."""
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.infrastructure.repositories.agent_repository import SQLAlchemyAgentRepository
from coetus.teams.application.interfaces.agent_cloner import AgentCloner


class AgentClonerAdapter(AgentCloner):
    """Delega en el repositorio de agentes."""

    def __init__(self, session: AsyncSession) -> None:
        self._repo = SQLAlchemyAgentRepository(session)

    async def save_clone(self, agent: Agent) -> None:
        """Registra el clon en el catálogo de agentes."""
        await self._repo.save(agent)

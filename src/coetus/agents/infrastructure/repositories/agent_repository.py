"""Repositorio SQLAlchemy del catálogo de agentes."""
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.agents.application.interfaces.agent_repository import AgentRepository
from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.agents.infrastructure.persistence.models import AgentModel


class SQLAlchemyAgentRepository(AgentRepository):
    """Guarda y recupera agentes en la base de datos."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, agent: Agent) -> None:
        """Inserta el agente."""
        self._session.add(self.entity_to_model(agent))
        await self._session.flush()

    async def find_by_id(self, agent_id: str) -> Agent | None:
        """Busca un agente por su identificador."""
        stmt = select(AgentModel).where(AgentModel.id == agent_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self.model_to_entity(model) if model is not None else None

    async def find_all(self, limit: int | None = None, offset: int = 0) -> list[Agent]:
        """Lista el catálogo ordenado por fecha de alta."""
        stmt = select(AgentModel).order_by(AgentModel.created_at, AgentModel.id)
        if limit is not None:
            stmt = stmt.limit(limit)
        if offset:
            stmt = stmt.offset(offset)
        result = await self._session.execute(stmt)
        return [self.model_to_entity(model) for model in result.scalars().all()]

    async def count(self) -> int:
        """Cuenta los agentes del catálogo."""
        stmt = select(func.count()).select_from(AgentModel)
        result = await self._session.execute(stmt)
        return int(result.scalar_one())

    @staticmethod
    def entity_to_model(agent: Agent) -> AgentModel:
        """Convierte la entidad de dominio en modelo SQLAlchemy."""
        return AgentModel(
            id=agent.id,
            name=agent.name,
            hard=agent.profile.hard.value,
            medium=agent.profile.medium.value,
            soft=agent.profile.soft.value,
            created_at=agent.created_at,
            updated_at=agent.updated_at,
        )

    @staticmethod
    def model_to_entity(model: AgentModel) -> Agent:
        """Convierte el modelo SQLAlchemy en entidad de dominio."""
        return Agent(
            id=model.id,
            name=model.name,
            profile=AgentProfile(
                hard=Archetype(model.hard),
                medium=Archetype(model.medium),
                soft=Archetype(model.soft),
            ),
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

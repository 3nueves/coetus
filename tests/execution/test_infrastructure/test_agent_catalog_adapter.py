"""Tests del adaptador del catálogo de agentes contra SQLite in-memory."""
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.agents.infrastructure.repositories.agent_repository import SQLAlchemyAgentRepository
from coetus.execution.infrastructure.adapters.agent_catalog_adapter import AgentCatalogAdapter

BASE_TIME = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)


def _agent(agent_id: str, hard: str, medium: str, soft: str, position: int = 0) -> Agent:
    """Agente del catálogo con su perfil de tres arquetipos."""
    created_at = BASE_TIME + timedelta(minutes=position)
    return Agent(
        id=agent_id,
        name=f"agente {agent_id}",
        profile=AgentProfile(
            hard=Archetype(hard),
            medium=Archetype(medium),
            soft=Archetype(soft),
        ),
        created_at=created_at,
        updated_at=created_at,
    )


class TestAgentCatalogAdapter:
    async def test_find_by_id_returns_the_agent_with_its_profile(
        self,
        db_session: AsyncSession,
    ) -> None:
        """El agente se recupera con sus tres arquetipos."""
        await SQLAlchemyAgentRepository(db_session).save(
            _agent("a1", "astronaut", "planner", "symbolist")
        )
        catalog = AgentCatalogAdapter(db_session)

        found = await catalog.find_by_id("a1")

        assert found is not None
        assert found.id == "a1"
        assert found.name == "agente a1"
        assert found.profile.hard.value == "astronaut"
        assert found.profile.medium.value == "planner"
        assert found.profile.soft.value == "symbolist"

    async def test_find_by_id_returns_none_when_the_agent_is_not_there(
        self,
        db_session: AsyncSession,
    ) -> None:
        """Un agente que no está en el catálogo no devuelve nada."""
        catalog = AgentCatalogAdapter(db_session)

        assert await catalog.find_by_id("missing") is None

    async def test_list_agents_returns_the_whole_catalog(self, db_session: AsyncSession) -> None:
        """El catálogo entero se devuelve ordenado por fecha de alta."""
        repository = SQLAlchemyAgentRepository(db_session)
        await repository.save(_agent("a1", "astronaut", "planner", "symbolist", position=0))
        await repository.save(_agent("a2", "creative", "planner", "symbolist", position=1))
        catalog = AgentCatalogAdapter(db_session)

        agents = await catalog.list_agents()

        assert [agent.id for agent in agents] == ["a1", "a2"]
        assert all(isinstance(agent, Agent) for agent in agents)

"""Tests del repositorio SQLAlchemy de agentes contra SQLite in-memory."""
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.agents.infrastructure.repositories.agent_repository import SQLAlchemyAgentRepository


def _agent(agent_id: str, name: str, created_at: datetime) -> Agent:
    """Construye un agente del catálogo."""
    return Agent(
        id=agent_id,
        name=name,
        profile=AgentProfile(
            Archetype("astronaut"),
            Archetype("planner"),
            Archetype("symbolist"),
        ),
        created_at=created_at,
        updated_at=created_at,
    )


class TestSQLAlchemyAgentRepository:
    async def test_saves_and_finds_an_agent_by_id(self, db_session: AsyncSession) -> None:
        """El agente guardado se recupera con su perfil intacto."""
        repository = SQLAlchemyAgentRepository(db_session)
        await repository.save(_agent("a1", "Astronauta", datetime.now(timezone.utc)))

        found = await repository.find_by_id("a1")

        assert found is not None
        assert found.name == "Astronauta"
        assert found.profile.hard.value == "astronaut"
        assert found.profile.medium.value == "planner"
        assert found.profile.soft.value == "symbolist"

    async def test_returns_none_for_an_unknown_id(self, db_session: AsyncSession) -> None:
        """Un identificador desconocido no devuelve ningún agente."""
        repository = SQLAlchemyAgentRepository(db_session)

        assert await repository.find_by_id("missing") is None

    async def test_lists_the_catalog_by_creation_date(self, db_session: AsyncSession) -> None:
        """El catálogo se lista por fecha de alta."""
        repository = SQLAlchemyAgentRepository(db_session)
        now = datetime.now(timezone.utc)
        await repository.save(_agent("a1", "Antiguo", now - timedelta(days=1)))
        await repository.save(_agent("a2", "Nuevo", now))

        agents = await repository.find_all()

        assert [agent.id for agent in agents] == ["a1", "a2"]

    async def test_paginates_the_catalog(self, db_session: AsyncSession) -> None:
        """La paginación se aplica en la consulta."""
        repository = SQLAlchemyAgentRepository(db_session)
        now = datetime.now(timezone.utc)
        for index in range(3):
            agent = _agent(f"a{index}", f"Agente {index}", now + timedelta(minutes=index))
            await repository.save(agent)

        page = await repository.find_all(limit=1, offset=2)

        assert [agent.id for agent in page] == ["a2"]

    async def test_counts_the_catalog(self, db_session: AsyncSession) -> None:
        """El contador devuelve el total del catálogo."""
        repository = SQLAlchemyAgentRepository(db_session)
        now = datetime.now(timezone.utc)
        await repository.save(_agent("a1", "Uno", now))
        await repository.save(_agent("a2", "Dos", now))

        assert await repository.count() == 2

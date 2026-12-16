"""Tests de la query que lista el catálogo de agentes."""
from datetime import datetime, timezone
from unittest.mock import AsyncMock

from coetus.agents.application.queries.list_agents import ListAgents
from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.value_objects.archetype import Archetype


def _agent(agent_id: str, name: str, hard: str, medium: str, soft: str) -> Agent:
    """Construye un agente del catálogo."""
    now = datetime.now(timezone.utc)
    return Agent(
        id=agent_id,
        name=name,
        profile=AgentProfile(Archetype(hard), Archetype(medium), Archetype(soft)),
        created_at=now,
        updated_at=now,
    )


class TestListAgents:
    async def test_returns_the_catalog_with_the_profile_of_each_agent(self) -> None:
        """La lista devuelve cada agente con su perfil."""
        repository = AsyncMock()
        repository.count.return_value = 2
        repository.find_all.return_value = [
            _agent("a1", "Astronauta", "astronaut", "planner", "symbolist"),
            _agent("a2", "Planner", "planner", "philosopher", "dreambuilder"),
        ]

        result = await ListAgents(agent_repository=repository).execute()

        assert result.total == 2
        assert result.items[0].name == "Astronauta"
        assert result.items[0].hard == "astronaut"
        assert result.items[1].medium == "philosopher"

    async def test_paginates_the_catalog(self) -> None:
        """La paginación se traduce en limit y offset para el repositorio."""
        repository = AsyncMock()
        repository.count.return_value = 30
        repository.find_all.return_value = []

        result = await ListAgents(agent_repository=repository).execute(page=3, per_page=10)

        repository.find_all.assert_awaited_once_with(limit=10, offset=20)
        assert result.page == 3
        assert result.per_page == 10
        assert result.total == 30

    async def test_empty_catalog_returns_no_items(self) -> None:
        """Sin agentes registrados la lista viene vacía."""
        repository = AsyncMock()
        repository.count.return_value = 0
        repository.find_all.return_value = []

        result = await ListAgents(agent_repository=repository).execute()

        assert result.items == []
        assert result.total == 0

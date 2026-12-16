"""Tests HTTP de los endpoints del catálogo de agentes."""
from collections.abc import AsyncIterator
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from coetus.agents.application.dtos.agent_list_result import AgentListResult
from coetus.agents.application.dtos.agent_result import AgentResult
from coetus.agents.domain.exceptions.agent import InvalidProfileError
from coetus.agents.infrastructure.presentation.deps import get_list_agents, get_register_agent
from coetus.main import app


@pytest.fixture(autouse=True)
def _clear_dependency_overrides() -> None:
    """Limpia los overrides de dependencias al terminar cada test."""
    yield
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """Cliente HTTP contra la app real."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http_client:
        yield http_client


def _agent_result(agent_id: str = "a1") -> AgentResult:
    """Construye la vista de un agente del catálogo."""
    return AgentResult(
        id=agent_id,
        name="Astronauta de backend",
        hard="astronaut",
        medium="planner",
        soft="symbolist",
        created_at=datetime.now(timezone.utc),
    )


class FakeRegisterAgent:
    """Caso de uso de alta de agentes de prueba."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.registered: list[dict[str, str]] = []

    async def execute(self, name: str, hard: str, medium: str, soft: str) -> AgentResult:
        """Devuelve el agente prefijado o lanza el error indicado."""
        self.registered.append({"name": name, "hard": hard, "medium": medium, "soft": soft})
        if self.error is not None:
            raise self.error
        return _agent_result()


class FakeListAgents:
    """Query de listado del catálogo de prueba."""

    async def execute(self, page: int = 1, per_page: int = 20) -> AgentListResult:
        """Devuelve una página con un agente."""
        return AgentListResult(items=[_agent_result()], total=1, page=page, per_page=per_page)


class TestRegisterAgentEndpoint:
    async def test_returns_201_with_the_registered_agent(self, client: AsyncClient) -> None:
        """El alta devuelve 201 con el agente y su perfil."""
        use_case = FakeRegisterAgent()
        app.dependency_overrides[get_register_agent] = lambda: use_case

        response = await client.post(
            "/api/v1/agents",
            json={
                "name": "Astronauta de backend",
                "hard": "astronaut",
                "medium": "planner",
                "soft": "symbolist",
            },
        )

        assert response.status_code == 201
        body = response.json()
        assert body["id"] == "a1"
        assert body["hard"] == "astronaut"
        assert use_case.registered == [
            {
                "name": "Astronauta de backend",
                "hard": "astronaut",
                "medium": "planner",
                "soft": "symbolist",
            }
        ]

    async def test_returns_422_when_the_profile_is_out_of_catalog(
        self, client: AsyncClient
    ) -> None:
        """Un arquetipo fuera del catálogo devuelve 422."""
        app.dependency_overrides[get_register_agent] = lambda: FakeRegisterAgent(
            error=InvalidProfileError("arquetipo desconocido: wizard")
        )

        response = await client.post(
            "/api/v1/agents",
            json={"name": "Mago", "hard": "wizard", "medium": "planner", "soft": "symbolist"},
        )

        assert response.status_code == 422

    async def test_returns_422_when_a_field_is_missing(self, client: AsyncClient) -> None:
        """Un cuerpo incompleto no pasa la validación del schema."""
        response = await client.post("/api/v1/agents", json={"name": "Incompleto"})

        assert response.status_code == 422


class TestListAgentsEndpoint:
    async def test_returns_the_catalog_with_profiles(self, client: AsyncClient) -> None:
        """El catálogo devuelve 200 con el perfil de cada agente."""
        app.dependency_overrides[get_list_agents] = lambda: FakeListAgents()

        response = await client.get("/api/v1/agents")

        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 1
        assert body["items"][0]["hard"] == "astronaut"
        assert body["items"][0]["medium"] == "planner"
        assert body["items"][0]["soft"] == "symbolist"

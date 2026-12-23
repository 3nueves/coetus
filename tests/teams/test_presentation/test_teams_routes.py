"""Tests HTTP del endpoint de composición de equipos."""
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from coetus.main import app
from coetus.tasks.domain.exceptions.task import TaskNotFoundError
from coetus.teams.application.dtos.team_explanation import TeamExplanation
from coetus.teams.application.dtos.team_result import (
    CandidateScoreResult,
    TeamMemberResult,
    TeamResult,
    TeamScoreResult,
)
from coetus.teams.domain.exceptions.team import UncoveredHardArchetypeError
from coetus.teams.infrastructure.presentation.deps import get_compose_team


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


def _team_result() -> TeamResult:
    """Construye la vista de un equipo compuesto."""
    return TeamResult(
        team_id="team-1",
        task_id="t1",
        members=[
            TeamMemberResult(
                agent_id="a1",
                agent_name="a1",
                level="hard",
                coverage=1.0,
                hard="astronaut",
                medium="creative",
                soft="symbolist",
            )
        ],
        score=TeamScoreResult(
            coverage_hard=1.0,
            coverage_medium=0.75,
            coverage_soft=0.5,
            coverage=0.75,
            conviviality=0.42,
            total=1.17,
        ),
        candidates=[
            CandidateScoreResult(
                agent_id="a1",
                agent_name="a1",
                level="hard",
                agent_level="hard",
                score=1.0,
                selected=True,
            )
        ],
        explanation=TeamExplanation(
            headline=(
                "Equipo para «Registro de usuario»: cobertura 0.75 "
                "+ convivencia 0.42 = 1.17."
            ),
            lines=["hard-hard con a1: 1.00"],
        ),
    )


class FakeComposeTeam:
    """Caso de uso de composición de prueba."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.task_ids: list[str] = []

    async def execute(self, task_id: str) -> TeamResult:
        """Devuelve el equipo prefijado o lanza el error indicado."""
        self.task_ids.append(task_id)
        if self.error is not None:
            raise self.error
        return _team_result()


class TestComposeTeamEndpoint:
    async def test_returns_the_team_its_score_and_the_explanation(
        self, client: AsyncClient
    ) -> None:
        """La composición devuelve 200 con el equipo, la puntuación y el porqué."""
        use_case = FakeComposeTeam()
        app.dependency_overrides[get_compose_team] = lambda: use_case

        response = await client.post("/api/v1/teams/compose", json={"task_id": "t1"})

        assert response.status_code == 200
        body = response.json()
        assert body["task_id"] == "t1"
        assert body["team_id"] == "team-1"
        assert body["members"][0]["agent_name"] == "a1"
        assert body["score"]["coverage_hard"] == 1.0
        assert body["score"]["total"] == 1.17
        assert body["candidates"][0]["selected"] is True
        assert body["explanation"]["lines"] == ["hard-hard con a1: 1.00"]
        assert use_case.task_ids == ["t1"]

    async def test_returns_409_when_nobody_covers_the_hard_archetype(
        self, client: AsyncClient
    ) -> None:
        """Sin agente que cubra el hard se devuelve 409 con el arquetipo que falta."""
        app.dependency_overrides[get_compose_team] = lambda: FakeComposeTeam(
            error=UncoveredHardArchetypeError("astronaut")
        )

        response = await client.post("/api/v1/teams/compose", json={"task_id": "t1"})

        assert response.status_code == 409
        assert response.json()["archetype"] == "astronaut"

    async def test_returns_404_when_the_task_does_not_exist(self, client: AsyncClient) -> None:
        """Una tarea desconocida devuelve 404."""
        app.dependency_overrides[get_compose_team] = lambda: FakeComposeTeam(
            error=TaskNotFoundError("missing")
        )

        response = await client.post("/api/v1/teams/compose", json={"task_id": "missing"})

        assert response.status_code == 404

    async def test_returns_422_when_the_body_has_no_task_id(self, client: AsyncClient) -> None:
        """Un cuerpo sin task_id no pasa la validación del schema."""
        response = await client.post("/api/v1/teams/compose", json={})

        assert response.status_code == 422

    async def test_the_local_composition_endpoint_keeps_its_response(
        self, client: AsyncClient
    ) -> None:
        """El modo local sigue devolviendo equipo, puntuación, candidatos y explicación."""
        app.dependency_overrides[get_compose_team] = lambda: FakeComposeTeam()

        response = await client.post("/api/v1/teams/compose", json={"task_id": "t1"})

        assert response.status_code == 200
        body = response.json()
        assert set(body) == {
            "team_id",
            "task_id",
            "members",
            "score",
            "candidates",
            "explanation",
        }
        assert body["members"] == [
            {
                "agent_id": "a1",
                "agent_name": "a1",
                "level": "hard",
                "coverage": 1.0,
                "hard": "astronaut",
                "medium": "creative",
                "soft": "symbolist",
            }
        ]
        assert body["score"] == {
            "coverage_hard": 1.0,
            "coverage_medium": 0.75,
            "coverage_soft": 0.5,
            "coverage": 0.75,
            "conviviality": 0.42,
            "total": 1.17,
        }
        assert body["candidates"][0]["selected"] is True
        assert body["explanation"]["lines"] == ["hard-hard con a1: 1.00"]

"""Tests HTTP del endpoint del reparto global de equipos."""
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from coetus.main import app
from coetus.teams.application.dtos.assignment_dto import (
    AssignmentDTO,
    CloneDTO,
    TaskAssignmentDTO,
)
from coetus.teams.application.dtos.team_explanation import TeamExplanation
from coetus.teams.application.dtos.team_result import TeamMemberResult, TeamScoreResult
from coetus.teams.infrastructure.presentation.deps import get_assign_teams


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


def _member(agent_id: str) -> TeamMemberResult:
    """Construye un miembro del equipo."""
    return TeamMemberResult(
        agent_id=agent_id,
        agent_name=agent_id,
        level="hard",
        coverage=1.0,
        hard="astronaut",
        medium="creative",
        soft="symbolist",
    )


def _score() -> TeamScoreResult:
    """Construye la puntuación de un equipo."""
    return TeamScoreResult(
        coverage_hard=1.0,
        coverage_medium=0.75,
        coverage_soft=0.5,
        coverage=0.75,
        conviviality=0.42,
        total=1.17,
    )


def _placed(task_id: str, clone: CloneDTO | None = None) -> TaskAssignmentDTO:
    """Construye el reparto colocado de una tarea."""
    return TaskAssignmentDTO(
        task_id=task_id,
        task_title=f"título de {task_id}",
        criticity="must",
        team_id=f"team-{task_id}",
        members=[_member("a1")],
        score=_score(),
        explanation=TeamExplanation(headline="cobertura 0.75", lines=["hard-hard con a1: 1.00"]),
        clone=clone,
        reason=None,
    )


def _unplaced(task_id: str) -> TaskAssignmentDTO:
    """Construye el reparto no colocado de una tarea."""
    return TaskAssignmentDTO(
        task_id=task_id,
        task_title=f"título de {task_id}",
        criticity="could",
        team_id=None,
        members=[],
        score=None,
        explanation=None,
        clone=None,
        reason="ningún agente del catálogo cubre el arquetipo hard: astronaut",
    )


class FakeAssignTeams:
    """Caso de uso de reparto global de prueba."""

    def __init__(self, result: AssignmentDTO) -> None:
        self._result = result
        self.calls = 0

    async def execute(self) -> AssignmentDTO:
        """Registra la llamada y devuelve el reparto prefijado."""
        self.calls += 1
        return self._result


class TestAssignTeamsEndpoint:
    async def test_returns_200_with_the_assignment_of_every_task(
        self, client: AsyncClient
    ) -> None:
        """El reparto devuelve 200 con una entrada por tarea."""
        use_case = FakeAssignTeams(AssignmentDTO(assignments=[_placed("t1"), _placed("t2")]))
        app.dependency_overrides[get_assign_teams] = lambda: use_case

        response = await client.post("/api/v1/teams/assign")

        assert response.status_code == 200
        body = response.json()
        assert [assignment["task_id"] for assignment in body["assignments"]] == ["t1", "t2"]
        assert body["assignments"][0]["team_id"] == "team-t1"
        assert body["assignments"][0]["members"][0]["agent_name"] == "a1"
        assert body["assignments"][0]["score"]["total"] == 1.17
        assert use_case.calls == 1

    async def test_returns_the_unplaced_task_with_its_reason(self, client: AsyncClient) -> None:
        """Una tarea que no se pudo colocar sale con su motivo."""
        use_case = FakeAssignTeams(AssignmentDTO(assignments=[_unplaced("t1"), _placed("t2")]))
        app.dependency_overrides[get_assign_teams] = lambda: use_case

        response = await client.post("/api/v1/teams/assign")

        assert response.status_code == 200
        body = response.json()
        unplaced = body["assignments"][0]
        assert unplaced["team_id"] is None
        assert unplaced["score"] is None
        assert unplaced["explanation"] is None
        assert "astronaut" in unplaced["reason"]

    async def test_returns_the_clone_of_the_task_that_was_cloned(
        self, client: AsyncClient
    ) -> None:
        """La tarea clonada sale con el clon y el agente del que se clonó."""
        clone = CloneDTO(
            agent_id="clone-1",
            agent_name="a1 (clon 1)",
            cloned_from_agent_id="a1",
        )
        use_case = FakeAssignTeams(AssignmentDTO(assignments=[_placed("t1", clone=clone)]))
        app.dependency_overrides[get_assign_teams] = lambda: use_case

        response = await client.post("/api/v1/teams/assign")

        assert response.status_code == 200
        clone_body = response.json()["assignments"][0]["clone"]
        assert clone_body["agent_id"] == "clone-1"
        assert clone_body["agent_name"] == "a1 (clon 1)"
        assert clone_body["cloned_from_agent_id"] == "a1"

    async def test_an_empty_reparto_is_200_with_an_empty_list(self, client: AsyncClient) -> None:
        """Sin tareas sin equipo el reparto es 200 con una lista vacía."""
        use_case = FakeAssignTeams(AssignmentDTO(assignments=[]))
        app.dependency_overrides[get_assign_teams] = lambda: use_case

        response = await client.post("/api/v1/teams/assign")

        assert response.status_code == 200
        assert response.json() == {"assignments": []}

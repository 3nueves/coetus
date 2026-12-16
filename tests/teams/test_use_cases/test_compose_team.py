"""Tests del caso de uso que compone el equipo de una tarea."""
from datetime import datetime, timezone
from unittest.mock import AsyncMock

import pytest

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.tasks.domain.entities.task import Task
from coetus.tasks.domain.entities.task_status import PENDING_STATUS, TaskStatus
from coetus.tasks.domain.exceptions.task import TaskNotFoundError
from coetus.tasks.domain.value_objects.criticity import Criticity
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.application.commands.compose_team import ComposeTeam


class FakeTaskReader:
    """Lector de tareas de prueba."""

    def __init__(self, task: Task | None) -> None:
        self._task = task
        self.calls: list[str] = []

    async def find_task(self, task_id: str) -> Task | None:
        """Registra la consulta y devuelve la tarea prefijada."""
        self.calls.append(task_id)
        return self._task


class FakeAgentCatalog:
    """Catálogo de agentes de prueba."""

    def __init__(self, agents: list[Agent]) -> None:
        self._agents = agents

    async def list_agents(self) -> list[Agent]:
        """Devuelve los agentes prefijados."""
        return list(self._agents)


def _task(task_id: str = "task-1") -> Task:
    """Construye una tarea con su perfil requerido y su criticidad."""
    now = datetime.now(timezone.utc)
    return Task(
        id=task_id,
        text="login con Google",
        title="Registro de usuario",
        required_profile=RequiredProfile(
            Archetype("astronaut"),
            Archetype("planner"),
            Archetype("philosopher"),
        ),
        criticity=Criticity("must"),
        status=TaskStatus(PENDING_STATUS),
        needs_review=False,
        confidence=0.9,
        created_at=now,
        updated_at=now,
    )


def _agent(agent_id: str, hard: str, medium: str, soft: str) -> Agent:
    """Construye un agente del catálogo."""
    now = datetime.now(timezone.utc)
    return Agent(
        id=agent_id,
        name=agent_id,
        profile=AgentProfile(Archetype(hard), Archetype(medium), Archetype(soft)),
        created_at=now,
        updated_at=now,
    )


def _catalog() -> list[Agent]:
    """Catálogo de tres agentes que cubren un nivel requerido cada uno."""
    return [
        _agent("a1", "astronaut", "creative", "symbolist"),
        _agent("a2", "planner", "planner", "dreambuilder"),
        _agent("a3", "philosopher", "philosopher", "symbolist"),
    ]


def _use_case(
    task: Task | None,
    repository: AsyncMock,
    event_bus: AsyncMock,
) -> ComposeTeam:
    """Construye el caso de uso con sus fakes."""
    return ComposeTeam(
        task_reader=FakeTaskReader(task),
        agent_catalog=FakeAgentCatalog(_catalog()),
        team_repository=repository,
        event_bus=event_bus,
    )


class TestComposeTeam:
    async def test_returns_the_team_its_score_and_the_explanation(self) -> None:
        """La composición devuelve el equipo, su puntuación y el porqué."""
        task = _task()
        result = await _use_case(task, AsyncMock(), AsyncMock()).execute(task.id)

        assert result.task_id == task.id
        assert result.team_id
        assert [member.agent_name for member in result.members] == ["a1", "a2", "a3"]
        assert result.score.coverage_hard == 1.0
        assert result.score.coverage_medium == 1.0
        assert result.score.coverage == pytest.approx(2.5 / 3)
        assert result.score.total == pytest.approx(
            result.score.coverage + result.score.conviviality
        )

    async def test_persists_the_team_linked_to_its_task(self) -> None:
        """El equipo se guarda asociado a la tarea que lo pidió."""
        task = _task()
        repository = AsyncMock()
        result = await _use_case(task, repository, AsyncMock()).execute(task.id)

        repository.save.assert_awaited_once()
        team, task_id = repository.save.await_args.args
        assert task_id == task.id
        assert team.member_ids == [member.agent_id for member in result.members]

    async def test_returns_the_score_of_every_evaluated_candidate(self) -> None:
        """La respuesta trae la puntuación de cada candidato evaluado."""
        task = _task()
        result = await _use_case(task, AsyncMock(), AsyncMock()).execute(task.id)

        assert {candidate.agent_name for candidate in result.candidates} == {"a1", "a2", "a3"}
        selected = [candidate for candidate in result.candidates if candidate.selected]
        assert [candidate.agent_name for candidate in selected] == ["a1", "a2", "a3"]
        assert all(0.0 <= candidate.score <= 1.0 for candidate in result.candidates)

    async def test_explanation_comes_from_a_template_with_the_score_numbers(self) -> None:
        """La explicación sale de una plantilla con los números del score, sin modelo."""
        task = _task()
        result = await _use_case(task, AsyncMock(), AsyncMock()).execute(task.id)

        assert result.explanation.lines == [
            "hard-hard con a1: 1.00",
            "medium-medium con a2: 1.00",
            "soft-hard con a3: 0.50",
            "requerido: hard=astronaut, medium=planner, soft=philosopher",
        ]
        assert "cobertura 0.83" in result.explanation.headline
        assert "Criticidad must" in result.explanation.headline

    async def test_publishes_team_composed_event(self) -> None:
        """La composición publica el evento TeamComposed."""
        task = _task()
        event_bus = AsyncMock()
        await _use_case(task, AsyncMock(), event_bus).execute(task.id)

        event_bus.publish.assert_awaited_once()
        event = event_bus.publish.await_args.args[0]
        assert event.event_type == "TeamComposed"
        assert event.payload["task_id"] == task.id
        assert event.payload["member_ids"] == ["a1", "a2", "a3"]

    async def test_unknown_task_is_not_composed(self) -> None:
        """Si la tarea no existe no se compone nada."""
        repository = AsyncMock()
        use_case = _use_case(None, repository, AsyncMock())

        with pytest.raises(TaskNotFoundError):
            await use_case.execute("missing")

        repository.save.assert_not_awaited()

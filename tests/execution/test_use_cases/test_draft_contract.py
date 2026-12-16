"""Tests de la query que propone el borrador del contrato de una tarea."""
import inspect
from datetime import datetime, timezone

import pytest

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.execution.application.dtos.contract_draft import ContractDraft
from coetus.execution.application.dtos.contract_draft_context import ContractDraftContext
from coetus.execution.application.dtos.unit_draft import InterfaceDraft, UnitDraft
from coetus.execution.application.queries.draft_contract import DraftContract
from coetus.execution.domain.exceptions.contract import TaskNotComposedError
from coetus.execution.domain.value_objects.contract_problem import (
    RULE_EMPTY_ARTIFACT,
    RULE_INVALID_INTERFACE,
    RULE_UNKNOWN_DEPENDENCY,
    RULE_UNIT_WITHOUT_ARTIFACTS,
)
from coetus.tasks.domain.entities.task import Task
from coetus.tasks.domain.entities.task_status import PENDING_STATUS, TaskStatus
from coetus.tasks.domain.exceptions.task import TaskNotFoundError
from coetus.tasks.domain.value_objects.criticity import Criticity
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.domain.entities.team import Team, TeamScore


class FakeTaskReader:
    """Lector de tareas de prueba."""

    def __init__(self, task: Task | None) -> None:
        self._task = task
        self.calls: list[str] = []

    async def find_task(self, task_id: str) -> Task | None:
        """Registra la consulta y devuelve la tarea prefijada."""
        self.calls.append(task_id)
        return self._task


class FakeTeamReader:
    """Lector de equipos de prueba."""

    def __init__(self, team: Team | None) -> None:
        self._team = team
        self.calls: list[str] = []

    async def find_team_for_task(self, task_id: str) -> Team | None:
        """Registra la consulta y devuelve el equipo prefijado."""
        self.calls.append(task_id)
        return self._team


class FakeAgentCatalog:
    """Catálogo de agentes de prueba."""

    def __init__(self, agents: list[Agent] | None = None) -> None:
        self._agents = list(agents or [])
        self.calls = 0

    async def find_by_id(self, agent_id: str) -> Agent | None:
        """Devuelve el agente indicado, si está en el catálogo falso."""
        for agent in self._agents:
            if agent.id == agent_id:
                return agent
        return None

    async def list_agents(self) -> list[Agent]:
        """Devuelve el catálogo falso."""
        self.calls += 1
        return list(self._agents)


class FakeContractDrafter:
    """Redactor de prueba: apunta los contextos y devuelve el borrador prefijado."""

    def __init__(self, draft: ContractDraft | None = None) -> None:
        self._draft = draft if draft is not None else _valid_draft()
        self.contexts: list[ContractDraftContext] = []

    async def draft(self, context: ContractDraftContext) -> ContractDraft:
        """Registra el contexto y devuelve el borrador prefijado."""
        self.contexts.append(context)
        return self._draft


def _task(task_id: str = "t1") -> Task:
    """Construye una tarea clasificada."""
    now = datetime.now(timezone.utc)
    return Task(
        id=task_id,
        text="registro con Google",
        title="Registro de usuario",
        required_profile=RequiredProfile(
            Archetype("astronaut"),
            Archetype("planner"),
            Archetype("symbolist"),
        ),
        criticity=Criticity("must"),
        status=TaskStatus(PENDING_STATUS),
        needs_review=False,
        confidence=0.9,
        created_at=now,
        updated_at=now,
    )


def _team(member_ids: list[str] | None = None) -> Team:
    """Construye el equipo compuesto de una tarea."""
    now = datetime.now(timezone.utc)
    return Team(
        id="team-1",
        member_ids=list(member_ids or ["a1", "a2"]),
        score=TeamScore(
            coverage_hard=1.0,
            coverage_medium=0.75,
            coverage_soft=0.5,
            coverage=0.75,
            conviviality=0.42,
            total=1.17,
        ),
        created_at=now,
        updated_at=now,
    )


def _agent(agent_id: str, name: str) -> Agent:
    """Construye un agente del catálogo con su perfil de tres arquetipos."""
    now = datetime.now(timezone.utc)
    return Agent(
        id=agent_id,
        name=name,
        profile=AgentProfile(
            hard=Archetype("astronaut"),
            medium=Archetype("planner"),
            soft=Archetype("symbolist"),
        ),
        created_at=now,
        updated_at=now,
    )


def _agents() -> list[Agent]:
    """El catálogo de prueba: los dos miembros del equipo, en otro orden."""
    return [_agent("a2", "Ada"), _agent("a1", "Grace")]


def _units() -> list[UnitDraft]:
    """Las unidades que propone el modelo."""
    return [
        UnitDraft(
            id="u1",
            title="dominio",
            agent_id="a1",
            artifacts=["src/auth/entities.py"],
            depends_on=[],
            criterion="pytest tests/auth",
        ),
        UnitDraft(
            id="u2",
            title="tests",
            agent_id="a2",
            artifacts=["tests/auth/test_user.py"],
            depends_on=["u1"],
            criterion="pytest tests/auth",
        ),
    ]


def _interfaces() -> list[InterfaceDraft]:
    """Las interfaces que propone el modelo."""
    return [
        InterfaceDraft(
            signature="create_user(email) -> UserId",
            produces="u1",
            consumes="u2",
            artifact="src/auth/entities.py",
        )
    ]


def _valid_draft() -> ContractDraft:
    """El borrador del modelo que cumple todas las reglas."""
    return ContractDraft(units=_units(), interfaces=_interfaces())


def _use_case(
    drafter: FakeContractDrafter | None = None,
    task: Task | None = None,
    team: Team | None = None,
) -> DraftContract:
    """Construye la query con lectores y redactor falsos."""
    return DraftContract(
        task_reader=FakeTaskReader(task if task is not None else _task()),
        team_reader=FakeTeamReader(team if team is not None else _team()),
        agent_catalog=FakeAgentCatalog(_agents()),
        contract_drafter=drafter if drafter is not None else FakeContractDrafter(),
    )


class TestDraftContract:
    async def test_returns_the_draft_of_the_task_with_its_team(self) -> None:
        """El borrador lleva la tarea, el equipo compuesto y sus miembros."""
        use_case = _use_case()

        result = await use_case.execute("t1")

        assert result.task_id == "t1"
        assert result.team_id == "team-1"
        assert result.member_ids == ["a1", "a2"]

    async def test_the_draft_carries_the_units_and_the_interfaces_of_the_model(self) -> None:
        """Las unidades y las interfaces del borrador son las que propuso el modelo, tal cual."""
        use_case = _use_case()

        result = await use_case.execute("t1")

        assert result.units == _units()
        assert result.interfaces == _interfaces()
        assert result.units[0].artifacts == ["src/auth/entities.py"]
        assert result.units[1].depends_on == ["u1"]
        assert result.interfaces[0].signature == "create_user(email) -> UserId"

    async def test_makes_exactly_one_call_to_the_drafter(self) -> None:
        """El borrador entero se pide con una sola llamada al redactor."""
        drafter = FakeContractDrafter()
        use_case = _use_case(drafter)

        await use_case.execute("t1")

        assert len(drafter.contexts) == 1

    async def test_passes_the_task_and_the_profiles_of_the_team(self) -> None:
        """El contexto del redactor lleva la tarea y los perfiles de los miembros del equipo."""
        drafter = FakeContractDrafter()
        use_case = _use_case(drafter)

        await use_case.execute("t1")

        context = drafter.contexts[0]
        assert context.task_id == "t1"
        assert context.text == "registro con Google"
        assert context.title == "Registro de usuario"
        assert context.criticity == "must"
        assert (context.required_profile.hard, context.required_profile.medium) == (
            "astronaut",
            "planner",
        )
        assert context.required_profile.soft == "symbolist"
        assert [member.agent_id for member in context.members] == ["a1", "a2"]
        assert [member.name for member in context.members] == ["Grace", "Ada"]
        assert context.members[0].profile.hard == "astronaut"

    async def test_omits_a_member_that_is_not_in_the_catalogue(self) -> None:
        """Un miembro que no está en el catálogo no va al contexto, pero sí al equipo de la tarea."""
        drafter = FakeContractDrafter()
        use_case = DraftContract(
            task_reader=FakeTaskReader(_task()),
            team_reader=FakeTeamReader(_team(["a1", "fantasma"])),
            agent_catalog=FakeAgentCatalog(_agents()),
            contract_drafter=drafter,
        )

        result = await use_case.execute("t1")

        assert result.member_ids == ["a1", "fantasma"]
        assert [member.agent_id for member in drafter.contexts[0].members] == ["a1"]

    async def test_passes_the_human_hints(self) -> None:
        """Las pistas del humano viajan en el contexto del redactor."""
        drafter = FakeContractDrafter()
        use_case = _use_case(drafter)

        await use_case.execute("t1", "usa dos unidades y un test")

        assert drafter.contexts[0].hints == "usa dos unidades y un test"

    async def test_does_not_receive_a_contract_repository_nor_an_event_bus(self) -> None:
        """El borrador no se persiste: la query no recibe repositorio ni bus de eventos."""
        parameters = list(inspect.signature(DraftContract.__init__).parameters)
        source = inspect.getsource(DraftContract.execute)

        assert parameters == [
            "self",
            "task_reader",
            "team_reader",
            "agent_catalog",
            "contract_drafter",
        ]
        assert "repository" not in source
        assert "event_bus" not in source
        assert "publish" not in source
        assert "save(" not in source
        assert ".queries." in DraftContract.__module__

    async def test_rejects_an_unknown_task_without_calling_the_model(self) -> None:
        """Una tarea inexistente lanza TaskNotFoundError y no llama al redactor."""
        drafter = FakeContractDrafter()
        use_case = DraftContract(
            task_reader=FakeTaskReader(None),
            team_reader=FakeTeamReader(_team()),
            agent_catalog=FakeAgentCatalog(_agents()),
            contract_drafter=drafter,
        )

        with pytest.raises(TaskNotFoundError):
            await use_case.execute("missing")

        assert drafter.contexts == []

    async def test_rejects_a_task_without_a_composed_team_without_calling_the_model(self) -> None:
        """Una tarea sin equipo compuesto lanza TaskNotComposedError y no llama al redactor."""
        drafter = FakeContractDrafter()
        use_case = DraftContract(
            task_reader=FakeTaskReader(_task()),
            team_reader=FakeTeamReader(None),
            agent_catalog=FakeAgentCatalog(_agents()),
            contract_drafter=drafter,
        )

        with pytest.raises(TaskNotComposedError):
            await use_case.execute("t1")

        assert drafter.contexts == []

    async def test_the_draft_is_valid_when_no_rule_is_broken(self) -> None:
        """Un borrador que cumple las reglas sale válido y sin problemas."""
        use_case = _use_case()

        result = await use_case.execute("t1")

        assert result.valid is True
        assert result.problems == []

    async def test_marks_a_draft_with_problems(self) -> None:
        """Un borrador que rompe una regla sale marcado con su problema."""
        draft = ContractDraft(
            units=[
                UnitDraft(
                    id="u1",
                    title="dominio",
                    agent_id="a1",
                    artifacts=["src/auth/entities.py"],
                    depends_on=["fantasma"],
                    criterion="pytest tests/auth",
                )
            ],
            interfaces=[],
        )
        use_case = _use_case(FakeContractDrafter(draft))

        result = await use_case.execute("t1")

        assert result.valid is False
        assert [problem.rule for problem in result.problems] == [RULE_UNKNOWN_DEPENDENCY]
        assert result.problems[0].unit_id == "u1"

    async def test_returns_every_broken_rule(self) -> None:
        """El borrador devuelve todos los problemas encontrados, no solo el primero."""
        draft = ContractDraft(
            units=[
                UnitDraft(
                    id="u1",
                    title="dominio",
                    agent_id="a1",
                    artifacts=[],
                    depends_on=[],
                    criterion="pytest tests/auth",
                ),
                UnitDraft(
                    id="u2",
                    title="tests",
                    agent_id="a2",
                    artifacts=["tests/auth/test_user.py"],
                    depends_on=["fantasma"],
                    criterion="pytest tests/auth",
                ),
            ],
            interfaces=[],
        )
        use_case = _use_case(FakeContractDrafter(draft))

        result = await use_case.execute("t1")

        assert [problem.rule for problem in result.problems] == [
            RULE_UNIT_WITHOUT_ARTIFACTS,
            RULE_UNKNOWN_DEPENDENCY,
        ]

    async def test_reports_an_interface_the_value_object_rejects(self) -> None:
        """Una interfaz que el value object rechaza sale como problema, no como excepción."""
        draft = ContractDraft(
            units=_units(),
            interfaces=[
                InterfaceDraft(
                    signature="   ",
                    produces="u1",
                    consumes="u2",
                    artifact="src/auth/entities.py",
                )
            ],
        )
        use_case = _use_case(FakeContractDrafter(draft))

        result = await use_case.execute("t1")

        assert [problem.rule for problem in result.problems] == [RULE_INVALID_INTERFACE]
        assert result.problems[0].unit_id == "u1"
        assert result.problems[0].detail.strip()

    async def test_reports_an_artifact_with_an_empty_path(self) -> None:
        """Un artefacto de ruta vacía sale como problema con el motivo del value object."""
        draft = ContractDraft(
            units=[
                UnitDraft(
                    id="u1",
                    title="dominio",
                    agent_id="a1",
                    artifacts=[""],
                    depends_on=[],
                    criterion="pytest tests/auth",
                )
            ],
            interfaces=[],
        )
        use_case = _use_case(FakeContractDrafter(draft))

        result = await use_case.execute("t1")

        assert RULE_EMPTY_ARTIFACT in [problem.rule for problem in result.problems]
        empty_artifact = next(
            problem for problem in result.problems if problem.rule == RULE_EMPTY_ARTIFACT
        )
        assert empty_artifact.unit_id == "u1"
        assert empty_artifact.artifact == ""
        assert empty_artifact.detail.strip()

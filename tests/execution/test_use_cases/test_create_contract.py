"""Tests del caso de uso que crea el contrato de una tarea."""
import inspect
from datetime import datetime, timezone

import pytest

from coetus.execution.application.commands.create_contract import CreateContract
from coetus.execution.application.dtos.unit_draft import InterfaceDraft, UnitDraft
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.exceptions.contract import (
    InterfaceArtifactNotOwnedError,
    TaskNotComposedError,
)
from coetus.tasks.domain.entities.task import Task
from coetus.tasks.domain.entities.task_status import PENDING_STATUS, TaskStatus
from coetus.tasks.domain.exceptions.task import TaskNotFoundError
from coetus.tasks.domain.value_objects.criticity import Criticity
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.agents.domain.value_objects.archetype import Archetype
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


class FakeContractRepository:
    """Repositorio de contratos de prueba."""

    def __init__(self) -> None:
        self.saved: list[Contract] = []

    async def save(self, contract: Contract) -> None:
        """Registra el contrato guardado."""
        self.saved.append(contract)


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


def _units() -> list[UnitDraft]:
    """Unidades declaradas por el orquestador."""
    return [
        UnitDraft(
            id="u1",
            title="dominio",
            agent_id="a1",
            artifacts=["src/auth/domain/entities.py"],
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
    """Interfaces declaradas por el orquestador."""
    return [
        InterfaceDraft(
            signature="create_user(email) -> UserId",
            produces="u1",
            consumes="u2",
        )
    ]


class TestCreateContract:
    async def test_creates_the_contract_from_the_composed_team(self) -> None:
        """El contrato se crea a partir del equipo de la tarea y se persiste."""
        repository = FakeContractRepository()
        use_case = CreateContract(
            task_reader=FakeTaskReader(_task()),
            team_reader=FakeTeamReader(_team()),
            contract_repository=repository,
        )

        result = await use_case.execute("t1", _units(), _interfaces())

        assert result.task_id == "t1"
        assert result.team_id == "team-1"
        assert result.member_ids == ["a1", "a2"]
        assert [unit.id for unit in result.units] == ["u1", "u2"]
        assert result.units[0].artifacts[0].status == "libre"
        assert result.units[0].status == "pendiente"
        assert result.units[1].depends_on == ["u1"]
        assert result.units[0].criterion == "pytest tests/auth"
        assert result.interfaces[0].signature == "create_user(email) -> UserId"
        assert repository.saved[0].id == result.contract_id

    async def test_rejects_an_unknown_task_without_persisting(self) -> None:
        """Una tarea inexistente no crea contrato."""
        repository = FakeContractRepository()
        use_case = CreateContract(
            task_reader=FakeTaskReader(None),
            team_reader=FakeTeamReader(_team()),
            contract_repository=repository,
        )

        with pytest.raises(TaskNotFoundError):
            await use_case.execute("missing", _units(), [])

        assert repository.saved == []

    async def test_rejects_a_task_without_a_composed_team(self) -> None:
        """Una tarea sin equipo compuesto no crea contrato."""
        repository = FakeContractRepository()
        use_case = CreateContract(
            task_reader=FakeTaskReader(_task()),
            team_reader=FakeTeamReader(None),
            contract_repository=repository,
        )

        with pytest.raises(TaskNotComposedError):
            await use_case.execute("t1", _units(), [])

        assert repository.saved == []

    def test_has_no_classifier_dependency(self) -> None:
        """El caso de uso no recibe ningún clasificador ni puerto de red."""
        parameters = list(inspect.signature(CreateContract.__init__).parameters)
        assert parameters == [
            "self",
            "task_reader",
            "team_reader",
            "contract_repository",
            "event_bus",
        ]


class TestCreateContractInterfaceArtifact:
    async def test_resolves_an_empty_artifact_to_the_first_of_the_producing_unit(self) -> None:
        """Un borrador sin artefacto crea la interfaz con el primero de la unidad productora."""
        use_case = CreateContract(
            task_reader=FakeTaskReader(_task()),
            team_reader=FakeTeamReader(_team()),
            contract_repository=FakeContractRepository(),
        )

        result = await use_case.execute("t1", _units(), _interfaces())

        assert result.interfaces[0].artifact == "src/auth/domain/entities.py"

    async def test_keeps_an_explicit_artifact(self) -> None:
        """Un borrador con artefacto explícito y propio lo conserva."""
        interfaces = [
            InterfaceDraft(
                signature="create_user(email) -> UserId",
                produces="u1",
                consumes="u2",
                artifact="src/auth/domain/entities.py",
            )
        ]
        use_case = CreateContract(
            task_reader=FakeTaskReader(_task()),
            team_reader=FakeTeamReader(_team()),
            contract_repository=FakeContractRepository(),
        )

        result = await use_case.execute("t1", _units(), interfaces)

        assert result.interfaces[0].artifact == "src/auth/domain/entities.py"

    async def test_the_persisted_contract_carries_the_artifact(self) -> None:
        """El contrato que se guarda ya lleva el artefacto resuelto en su interfaz."""
        repository = FakeContractRepository()
        use_case = CreateContract(
            task_reader=FakeTaskReader(_task()),
            team_reader=FakeTeamReader(_team()),
            contract_repository=repository,
        )

        await use_case.execute("t1", _units(), _interfaces())

        assert repository.saved[0].interfaces[0].artifact == "src/auth/domain/entities.py"

    async def test_rejects_an_artifact_of_another_unit_without_persisting(self) -> None:
        """Un artefacto ajeno a la unidad productora rechaza la creación del contrato."""
        interfaces = [
            InterfaceDraft(
                signature="create_user(email) -> UserId",
                produces="u1",
                consumes="u2",
                artifact="tests/auth/test_user.py",
            )
        ]
        repository = FakeContractRepository()
        use_case = CreateContract(
            task_reader=FakeTaskReader(_task()),
            team_reader=FakeTeamReader(_team()),
            contract_repository=repository,
        )

        with pytest.raises(InterfaceArtifactNotOwnedError):
            await use_case.execute("t1", _units(), interfaces)

        assert repository.saved == []

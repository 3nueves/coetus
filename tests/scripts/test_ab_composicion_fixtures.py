"""Tests de las fixtures del experimento: la muestra, sus unidades y sus criterios."""
import pytest

from coetus.agents.domain.value_objects.archetype_level import VALID_LEVELS
from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.services.criterion_policy import (
    DEFAULT_ALLOWED_COMMANDS,
    check_criterion,
)
from coetus.execution.domain.value_objects.artifact_status import FREE_STATUS, ArtifactStatus
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration
from coetus.execution.domain.value_objects.unit_status import PENDING_UNIT_STATUS, UnitStatus
from coetus.tasks.domain.value_objects.criticity import Criticity
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.domain.services.composition import compose_team
from scripts.ab_composicion.fixtures import (
    CATALOG,
    TASKS,
    MissingLevelError,
    TaskFixture,
    UnitFixture,
    find_tasks,
)
from scripts.ab_composicion.team_contract import assign_units

MINIMUM_TASKS = 4
MINIMUM_DIFFICULTIES = 3
BIG_TASK_MINIMUM_UNITS = 8
BIG_TASK_MAXIMUM_UNITS = 10
TEAM_ID = "team-de-prueba"


def _task_with_uncovered_level() -> tuple[TaskFixture, list]:
    """Una tarea que declara el nivel soft, con un catálogo que no lo cubre."""
    catalog = [
        agent for agent in CATALOG if agent.id in {"ag-1", "ag-2"}
    ]
    task = TaskFixture(
        id="tarea-sin-soft",
        title="Tarea sin nivel soft cubierto",
        difficulty="trivial",
        statement="Escribe algo que nadie del catálogo cubre en soft.",
        required_profile=RequiredProfile(
            hard=CATALOG[0].profile.hard,
            medium=CATALOG[0].profile.medium,
            soft=CATALOG[3].profile.soft,
        ),
        criticity=Criticity("could"),
        units=(
            UnitFixture(
                id="u1",
                title="Lo hard",
                level="hard",
                artifacts=("uno.py",),
                depends_on=(),
                criterion="python3 -c \"print(1)\"",
            ),
            UnitFixture(
                id="u2",
                title="Lo soft",
                level="soft",
                artifacts=("dos.py",),
                depends_on=("u1",),
                criterion="python3 -c \"print(2)\"",
            ),
        ),
        interfaces=(),
        criteria=("python3 -c \"print(1)\"",),
    )
    return task, catalog


def test_the_sample_has_six_tasks_of_varied_difficulty() -> None:
    """La muestra conserva las seis tareas pequeñas del diseño, con dificultad variada."""
    small = [task for task in TASKS if task.size == "pequena"]

    assert [task.id for task in small] == [
        "suma",
        "calculadora",
        "iban",
        "notas",
        "login",
        "csv",
    ]
    assert len(small) >= MINIMUM_TASKS
    assert len({task.difficulty for task in small}) >= MINIMUM_DIFFICULTIES


def test_the_sample_adds_one_big_task_of_interdependent_units() -> None:
    """Además de las seis pequeñas, la muestra trae una tarea grande de unidades encadenadas."""
    big = [task for task in TASKS if task.size == "grande"]

    assert len(big) == 1
    task = big[0]
    assert BIG_TASK_MINIMUM_UNITS <= len(task.units) <= BIG_TASK_MAXIMUM_UNITS
    assert len(task.files) == len(task.units)
    assert task.interfaces, task.id
    assert len([unit for unit in task.units if unit.depends_on]) == len(task.units) - 1
    ids = {unit.id for unit in task.units}
    for unit in task.units:
        assert set(unit.depends_on) <= ids - {unit.id}
    assert len(task.criteria) == 1
    assert task.criteria[0] not in {unit.criterion for unit in task.units}
    for module in ("servicio", "filtros", "exportador"):
        assert module in task.criteria[0]


def test_every_task_declares_units_with_artifacts_dependencies_and_a_criterion() -> None:
    """Cada tarea declara unidades con nivel, artefactos, dependencias y criterio."""
    for task in TASKS:
        assert task.units, task.id
        assert task.criteria, task.id
        assert task.statement.strip(), task.id
        unit_ids = {unit.id for unit in task.units}
        for unit in task.units:
            assert unit.level in VALID_LEVELS, unit.id
            assert unit.artifacts, unit.id
            assert unit.criterion.strip(), unit.id
            assert set(unit.depends_on) <= unit_ids, unit.id
        for interface in task.interfaces:
            assert interface.produces in unit_ids, task.id
            assert interface.consumes in unit_ids, task.id


def test_the_files_of_a_task_are_the_union_of_its_units() -> None:
    """Los ficheros de la tarea son la unión de los artefactos de sus unidades, sin repetir."""
    for task in TASKS:
        expected: list[str] = []
        for unit in task.units:
            for artifact in unit.artifacts:
                if artifact not in expected:
                    expected.append(artifact)
        assert list(task.files) == expected, task.id
    calculadora = find_tasks(["calculadora"])[0]
    assert list(calculadora.files) == [
        "sumar_restar.py",
        "multiplicar_dividir.py",
        "calculadora.py",
    ]


def test_every_task_composes_a_team_that_covers_its_units() -> None:
    """Cada tarea compone, con la composición real, un equipo que cubre sus niveles."""
    for task in TASKS:
        _team, evaluated = compose_team(task.required_profile, list(CATALOG))
        covered = {score.level for score in evaluated if score.selected}
        assert {unit.level for unit in task.units} <= covered, task.id
        assert assign_units(task, evaluated), task.id


def test_a_task_whose_level_is_not_covered_stops_with_its_name_and_level() -> None:
    """Un nivel que la composición no cubre detiene el experimento con la tarea y el nivel."""
    task, catalog = _task_with_uncovered_level()
    _team, evaluated = compose_team(task.required_profile, list(catalog))

    with pytest.raises(MissingLevelError) as error:
        assign_units(task, evaluated)

    assert task.id in str(error.value)
    assert "soft" in str(error.value)


def test_every_task_builds_a_valid_contract() -> None:
    """Cada tarea construye un contrato válido: dueño único, dependencias y interfaces."""
    for task in TASKS:
        team, evaluated = compose_team(task.required_profile, list(CATALOG))
        assigned = assign_units(task, evaluated)
        contract = Contract(
            id=f"contract-{task.id}",
            task_id=task.id,
            team_id=TEAM_ID,
            member_ids=list(team.member_ids),
            units=[
                Unit(
                    id=unit.id,
                    title=unit.title,
                    agent_id=assigned[unit.level],
                    artifacts=[
                        Artifact(
                            path=path,
                            unit_id=unit.id,
                            status=ArtifactStatus(FREE_STATUS),
                        )
                        for path in unit.artifacts
                    ],
                    depends_on=list(unit.depends_on),
                    criterion=unit.criterion,
                    status=UnitStatus(PENDING_UNIT_STATUS),
                )
                for unit in task.units
            ],
            interfaces=[
                InterfaceDeclaration(
                    signature=interface.signature,
                    produces=interface.produces,
                    consumes=interface.consumes,
                    artifact=interface.artifact,
                )
                for interface in task.interfaces
            ],
            handoff_log=[],
            created_at=team.created_at,
            updated_at=team.updated_at,
        )

        assert len(contract.units) == len(task.units)
        assert [
            interface.artifact for interface in contract.interfaces
        ] == [interface.artifact for interface in task.interfaces]
        assert sorted(
            path for unit in contract.units for path in unit.artifact_paths()
        ) == sorted(task.files)


def test_every_criterion_starts_with_an_allowed_interpreter() -> None:
    """Todos los criterios de las fixtures empiezan por un intérprete de la lista blanca."""
    for task in TASKS:
        for criterion in task.criteria:
            assert check_criterion(criterion, DEFAULT_ALLOWED_COMMANDS).allowed, criterion
        for unit in task.units:
            assert check_criterion(unit.criterion, DEFAULT_ALLOWED_COMMANDS).allowed, unit.id

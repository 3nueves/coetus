"""Tests del modo de equipo con contrato: composición y flujo reales, con dobles.

SQLite en memoria para la persistencia y dobles de los dos puertos del producto: ni red ni
procesos. El contrato, la reserva de artefactos y la reparación son los del producto.
"""
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from coetus.execution.domain.services.criterion_policy import DEFAULT_ALLOWED_COMMANDS
from coetus.execution.domain.services.token_budget import estimated_cost
from coetus.execution.infrastructure.persistence.models import (
    ContractModel,
    ExecutionModel,
)
from coetus.execution.infrastructure.repositories.contract_repository import (
    SQLAlchemyContractRepository,
)
from coetus.shared.domain.token_usage import TokenUsage
from coetus.teams.domain.services.composition import compose_team
from coetus.teams.infrastructure.persistence.models import TeamModel
from scripts.ab_composicion.database import create_in_memory_database, seed_catalog_and_task
from scripts.ab_composicion.fixtures import (
    CALCULADORA,
    CATALOG,
    SUMA,
    WORKSPACE_PATH_RULE,
)
from scripts.ab_composicion.measurement import TEAM_CONTRACT_MODE
from scripts.ab_composicion.single_agent import hard_agent, run_single_agent
from scripts.ab_composicion.team_contract import assign_units, run_team_contract
from tests.scripts.test_ab_composicion_single_agent import (
    FakeAgentRunner,
    FakeCriterionVerifier,
    RecordingAgentRunner,
)

TEAM_WORKSPACE = "calculadora/team_contract/r1"
SINGLE_WORKSPACE = "suma/single_agent/r1"
BUDGET = 2
PRICE = 0.15


@pytest_asyncio.fixture
async def session_factory() -> async_sessionmaker[AsyncSession]:
    """Base SQLite en memoria con el esquema y las fixtures del experimento sembradas."""
    engine, factory = await create_in_memory_database()
    await seed_catalog_and_task(factory, [CALCULADORA, SUMA])
    yield factory
    await engine.dispose()


async def _run(task, session_factory, tmp_path, runner=None, verifier=None, **kwargs):
    """Ejecuta el modo de equipo con los dobles y devuelve su medida."""
    return await run_team_contract(
        task=task,
        session_factory=session_factory,
        runner=runner if runner is not None else FakeAgentRunner(tmp_path),
        verifier=verifier if verifier is not None else FakeCriterionVerifier(),
        workspace_root=str(tmp_path),
        workspace=TEAM_WORKSPACE,
        price_per_million_tokens=kwargs.pop("price", 0.0),
        repair_budget=kwargs.pop("repair_budget", BUDGET),
        allowed_commands=DEFAULT_ALLOWED_COMMANDS,
        **kwargs,
    )


async def test_composes_the_team_with_the_pure_composition(session_factory, tmp_path) -> None:
    """El equipo del modo es el que compone la función pura de composición del producto."""
    measurement = await _run(CALCULADORA, session_factory, tmp_path)

    team, _evaluated = compose_team(CALCULADORA.required_profile, list(CATALOG))
    assert measurement.mode == TEAM_CONTRACT_MODE
    assert measurement.members == team.member_ids


async def test_assigns_every_unit_to_the_member_that_covers_its_level(
    session_factory,
    tmp_path,
) -> None:
    """Cada unidad la escribe el miembro del equipo que cubre el nivel que declara."""
    measurement = await _run(CALCULADORA, session_factory, tmp_path)

    _team, evaluated = compose_team(CALCULADORA.required_profile, list(CATALOG))
    assigned = assign_units(CALCULADORA, evaluated)
    by_unit = {unit.id: unit for unit in CALCULADORA.units}

    assert set(assigned) >= {unit.level for unit in CALCULADORA.units}
    for unit in measurement.runs[0].units:
        assert unit.agent_id == assigned[by_unit[unit.unit_id].level]


async def test_builds_the_contract_of_the_fixture(session_factory, tmp_path) -> None:
    """El contrato del modo es el de la fixture: unidades, artefactos, dependencias e interfaces."""
    await _run(CALCULADORA, session_factory, tmp_path)

    _team, evaluated = compose_team(CALCULADORA.required_profile, list(CATALOG))
    assigned = assign_units(CALCULADORA, evaluated)
    async with session_factory() as session:
        model = (await session.execute(select(ContractModel))).scalar_one()
        contract = await SQLAlchemyContractRepository(session).find_by_id(model.id)

    assert contract is not None
    assert contract.task_id == CALCULADORA.id
    assert [unit.id for unit in contract.units] == [unit.id for unit in CALCULADORA.units]
    assert [unit.criterion for unit in contract.units] == [
        unit.criterion for unit in CALCULADORA.units
    ]
    assert [unit.agent_id for unit in contract.units] == [
        assigned[unit.level] for unit in CALCULADORA.units
    ]
    assert [unit.depends_on for unit in contract.units] == [
        list(unit.depends_on) for unit in CALCULADORA.units
    ]
    assert [path for unit in contract.units for path in unit.artifact_paths()] == list(
        CALCULADORA.files
    )
    assert [
        (interface.signature, interface.produces, interface.consumes, interface.artifact)
        for interface in contract.interfaces
    ] == [
        (
            interface.signature,
            interface.produces,
            interface.consumes,
            interface.artifact,
        )
        for interface in CALCULADORA.interfaces
    ]


async def test_runs_the_contract_with_the_product_execution_task(session_factory, tmp_path) -> None:
    """La ejecución es la del producto: la unidad que falla se escala con su motivo."""
    verifier = FakeCriterionVerifier(
        results={
            CALCULADORA.units[1].criterion: False,
            CALCULADORA.criteria[0]: False,
        }
    )

    measurement = await _run(CALCULADORA, session_factory, tmp_path, verifier=verifier)

    run = measurement.runs[0]
    units = {unit.unit_id: unit for unit in run.units}
    assert units["u2"].status == "escalada"
    assert units["u2"].reason is not None
    assert units["u2"].attempts >= 2
    assert "u3" not in units
    assert run.passed is False
    assert run.reason is None


async def test_records_each_unit_status_attempts_and_reason(session_factory, tmp_path) -> None:
    """Cada unidad ejecutada queda registrada con su agente, su estado, sus intentos y su motivo."""
    measurement = await _run(CALCULADORA, session_factory, tmp_path)

    run = measurement.runs[0]
    assert [unit.unit_id for unit in run.units] == ["u1", "u2", "u3"]
    assert [unit.status for unit in run.units] == ["entregada"] * 3
    assert [unit.attempts for unit in run.units] == [1, 1, 1]
    assert [unit.reason for unit in run.units] == [None, None, None]
    assert run.passed is True
    assert run.attempts == 3
    assert run.retries == 0


async def test_judges_the_task_with_the_criteria_of_the_task(session_factory, tmp_path) -> None:
    """El juicio del modo de equipo usa los mismos criterios de la tarea y su workspace."""
    verifier = FakeCriterionVerifier()

    await _run(CALCULADORA, session_factory, tmp_path, verifier=verifier)

    judged = [criterion for _workspace, criterion in verifier.calls]
    assert judged[-len(CALCULADORA.criteria) :] == list(CALCULADORA.criteria)
    assert {workspace for workspace, _criterion in verifier.calls} == {TEAM_WORKSPACE}


async def test_the_two_modes_use_different_workspaces(session_factory, tmp_path) -> None:
    """Los dos modos trabajan en workspaces distintos: sus ficheros no se pisan."""
    runner = FakeAgentRunner(tmp_path)
    verifier = FakeCriterionVerifier()

    await run_single_agent(
        task=SUMA,
        agent=hard_agent(SUMA.required_profile, list(CATALOG)),
        runner=runner,
        verifier=verifier,
        workspace_root=str(tmp_path),
        workspace=SINGLE_WORKSPACE,
        repair_budget=BUDGET,
    )
    await _run(SUMA, session_factory, tmp_path, runner=runner, verifier=verifier)

    assert set(runner.workspaces) == {SINGLE_WORKSPACE, TEAM_WORKSPACE}
    assert {
        workspace for workspace, _criterion in verifier.calls
    } == {SINGLE_WORKSPACE, TEAM_WORKSPACE}
    assert SINGLE_WORKSPACE != TEAM_WORKSPACE


async def test_records_the_tokens_the_cost_and_the_time(session_factory, tmp_path) -> None:
    """La medida del modo lleva los tokens, el coste estimado y el tiempo de pared."""
    usage = TokenUsage(input_tokens=100, output_tokens=50)
    ticks = iter([5.0, 8.5])

    measurement = await _run(
        SUMA,
        session_factory,
        tmp_path,
        runner=RecordingAgentRunner(usage),
        price=PRICE,
        timer=lambda: next(ticks),
    )

    run = measurement.runs[0]
    assert run.tokens == usage
    assert run.cost == estimated_cost(usage, PRICE)
    assert run.duration_seconds == 3.5
    assert run.files == list(SUMA.files)


async def test_the_global_repair_ceiling_does_not_cut_a_task_with_many_units(
    session_factory,
    tmp_path,
) -> None:
    """Una tarea cuyas unidades necesitan un reintento cada una no se corta por el techo global."""
    verifier = FakeCriterionVerifier(
        fail_once=tuple(unit.criterion for unit in CALCULADORA.units)
    )

    measurement = await _run(CALCULADORA, session_factory, tmp_path, verifier=verifier)

    run = measurement.runs[0]
    assert [unit.status for unit in run.units] == ["entregada"] * 3
    assert run.retries == 3
    assert run.passed is True


async def test_the_contract_says_the_exact_paths_of_every_unit(session_factory, tmp_path) -> None:
    """Cada unidad del contrato dice que sus ficheros son exactamente esas rutas, sin carpetas."""
    runner = FakeAgentRunner(tmp_path)

    await _run(CALCULADORA, session_factory, tmp_path, runner=runner)

    by_unit = {unit.id: unit for unit in CALCULADORA.units}
    assert len(runner.contexts) == len(CALCULADORA.units)
    for context in runner.contexts:
        unit = by_unit[context.unit_id]
        assert WORKSPACE_PATH_RULE in context.title
        assert ", ".join(unit.artifacts) in context.title
        assert context.artifacts == list(unit.artifacts)


async def test_the_two_modes_receive_the_same_path_rule(session_factory, tmp_path) -> None:
    """La regla de rutas es la misma en los dos modos: no es una ventaja de ninguno."""
    runner = FakeAgentRunner(tmp_path)

    await run_single_agent(
        task=SUMA,
        agent=hard_agent(SUMA.required_profile, list(CATALOG)),
        runner=runner,
        verifier=FakeCriterionVerifier(),
        workspace_root=str(tmp_path),
        workspace=SINGLE_WORKSPACE,
        repair_budget=BUDGET,
    )
    single_title = runner.contexts[-1].title
    await _run(SUMA, session_factory, tmp_path, runner=runner)
    team_title = runner.contexts[-1].title

    assert WORKSPACE_PATH_RULE in single_title
    assert WORKSPACE_PATH_RULE in team_title
    assert ", ".join(SUMA.files) in single_title
    assert ", ".join(SUMA.files) in team_title


async def test_stores_the_contract_and_the_execution_in_the_in_memory_database(
    session_factory,
    tmp_path,
) -> None:
    """El equipo, el contrato y la ejecución viven en la base en memoria, no en PostgreSQL."""
    await _run(CALCULADORA, session_factory, tmp_path)

    async with session_factory() as session:
        team_model = (await session.execute(select(TeamModel))).scalar_one()
        contract_model = (await session.execute(select(ContractModel))).scalar_one()
        execution_model = (await session.execute(select(ExecutionModel))).scalar_one()

    assert team_model.task_id == CALCULADORA.id
    assert contract_model.task_id == CALCULADORA.id
    assert execution_model.contract_id == contract_model.id
    assert execution_model.workspace == TEAM_WORKSPACE
    assert execution_model.status in {"completada", "fallida", "escalada"}
    assert execution_model.finished_at is not None


async def test_a_task_without_units_outside_the_hard_level_works(
    session_factory,
    tmp_path,
) -> None:
    """Una tarea de una sola unidad se ejecuta con un solo miembro trabajando."""
    measurement = await _run(SUMA, session_factory, tmp_path)

    run = measurement.runs[0]
    assert [unit.unit_id for unit in run.units] == ["u1"]
    assert run.units[0].agent_id == hard_agent(SUMA.required_profile, list(CATALOG)).id
    assert run.passed is True

"""El modo (b): el equipo compuesto por la afinidad y su contrato, con el flujo del producto.

Composición (`compose_team`) → equipo guardado → contrato (`CreateContract`) → lanzamiento
(`LaunchExecution`) → ejecución (`RunExecution`, con reserva de artefactos y reparación por
niveles) → lectura del resultado (`GetExecution`). El experimento no reimplementa nada de eso.
"""
import time
from collections.abc import Callable, Sequence

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from coetus.execution.application.commands.create_contract import CreateContract
from coetus.execution.application.commands.deliver_unit import DeliverUnit
from coetus.execution.application.commands.launch_execution import LaunchExecution
from coetus.execution.application.commands.reserve_artifact import ReserveArtifact
from coetus.execution.application.dtos.agent_run_dto import AgentRunDTO
from coetus.execution.application.dtos.execution_dto import ExecutionDTO
from coetus.execution.application.dtos.unit_draft import InterfaceDraft, UnitDraft
from coetus.execution.application.interfaces.agent_runner import AgentRunner
from coetus.execution.application.interfaces.criterion_verifier import CriterionVerifier
from coetus.execution.application.queries.get_execution import GetExecution
from coetus.execution.application.tasks.run_execution import (
    DEFAULT_REPAIR_GLOBAL_BUDGET,
    RunExecution,
)
from coetus.execution.domain.value_objects.agent_context import AgentContext
from coetus.execution.domain.value_objects.unit_attempt import ORIGINAL_ATTEMPT
from coetus.execution.infrastructure.adapters.agent_catalog_adapter import AgentCatalogAdapter
from coetus.execution.infrastructure.adapters.task_read_adapter import TaskReadAdapter
from coetus.execution.infrastructure.adapters.team_read_adapter import TeamReadAdapter
from coetus.execution.infrastructure.repositories.contract_repository import (
    SQLAlchemyContractRepository,
)
from coetus.execution.infrastructure.repositories.execution_repository import (
    SQLAlchemyExecutionRepository,
)
from coetus.shared.domain.token_usage import TokenUsage
from coetus.shared.infrastructure.event_bus import InMemoryEventBus
from coetus.teams.domain.services.composition import compose_team
from coetus.teams.domain.value_objects.candidate_score import CandidateScore
from coetus.teams.infrastructure.repositories.team_repository import SQLAlchemyTeamRepository
from scripts.ab_composicion.fixtures import (
    CATALOG,
    MissingLevelError,
    TaskFixture,
    with_path_rule,
)
from scripts.ab_composicion.measurement import (
    TEAM_CONTRACT_MODE,
    ArmMeasurement,
    RunMeasurement,
    UnitMeasurement,
    judge,
)

NO_CEILING = 0


def _global_repair_budget(repair_budget: int, units: int) -> int:
    """Techo global de reintentos de la ejecución: un seguro, nunca la regla que manda.

    El presupuesto que manda es el de cada unidad (diseño §7). El diseño lo fijaba igual al de la
    unidad porque sus tareas tenían «tres unidades como mucho»; con una tarea de ocho unidades un
    techo global fijo de dos cortaría la política del propio producto a mitad y decidiría el
    resultado por una variable que no es la composición. Se escala con el tamaño de la tarea, con
    el valor por defecto del producto como suelo.
    """
    return max(DEFAULT_REPAIR_GLOBAL_BUDGET, repair_budget * units)


def assign_units(task: TaskFixture, evaluated: Sequence[CandidateScore]) -> dict[str, str]:
    """El agente que la composición eligió para cada nivel, o MissingLevelError si falta."""
    by_level = {
        score.level: score.agent_id for score in evaluated if score.selected
    }
    for unit in task.units:
        if unit.level not in by_level:
            raise MissingLevelError(task.id, unit.level)
    return by_level


async def run_team_contract(
    task: TaskFixture,
    session_factory: async_sessionmaker[AsyncSession],
    runner: AgentRunner,
    verifier: CriterionVerifier,
    workspace_root: str,
    workspace: str,
    price_per_million_tokens: float,
    repair_budget: int,
    allowed_commands: Sequence[str],
    timer: Callable[[], float] = time.monotonic,
) -> ArmMeasurement:
    """Ejecuta la tarea con el equipo compuesto y su contrato, y devuelve la medida."""
    started = timer()
    team, evaluated = compose_team(task.required_profile, list(CATALOG))
    assigned = assign_units(task, evaluated)
    recorder = _RecordingRunner(runner)
    async with session_factory() as session:
        event_bus = InMemoryEventBus()
        contract_repository = SQLAlchemyContractRepository(session)
        execution_repository = SQLAlchemyExecutionRepository(session)
        await SQLAlchemyTeamRepository(session).save(team, task.id)
        contract = await CreateContract(
            task_reader=TaskReadAdapter(session),
            team_reader=TeamReadAdapter(session),
            contract_repository=contract_repository,
            event_bus=event_bus,
        ).execute(task.id, _unit_drafts(task, assigned), _interface_drafts(task))
        launched = await LaunchExecution(
            contract_repository,
            execution_repository,
            price_per_million_tokens,
        ).execute(contract.contract_id, workspace)
        await RunExecution(
            contract_repository=contract_repository,
            execution_repository=execution_repository,
            reserve_artifact=ReserveArtifact(
                contract_repository=contract_repository,
                event_bus=event_bus,
            ),
            deliver_unit=DeliverUnit(
                contract_repository=contract_repository,
                event_bus=event_bus,
            ),
            agent_runner=recorder,
            criterion_verifier=verifier,
            event_bus=event_bus,
            commit_fn=session.commit,
            task_reader=TaskReadAdapter(session),
            agent_catalog=AgentCatalogAdapter(session),
            repair_budget=repair_budget,
            repair_global_budget=_global_repair_budget(repair_budget, len(task.units)),
            max_tokens=NO_CEILING,
            allowed_commands=allowed_commands,
        ).execute(launched.execution_id)
        execution = await GetExecution(
            execution_repository,
            price_per_million_tokens,
        ).execute(launched.execution_id)
        criteria = await judge(verifier, workspace, task.criteria)
        await session.commit()
    tokens = TokenUsage(
        input_tokens=execution.tokens.input_tokens,
        output_tokens=execution.tokens.output_tokens,
    )
    run = RunMeasurement(
        criteria=criteria,
        attempts=sum(len(outcome.attempts) for outcome in execution.outcomes),
        retries=_retries(execution),
        tokens=tokens,
        cost=execution.estimated_cost,
        duration_seconds=timer() - started,
        files=list(recorder.written_paths),
        units=_unit_measurements(execution),
        reason=None,
    )
    return ArmMeasurement(mode=TEAM_CONTRACT_MODE, members=list(team.member_ids), runs=[run])


class _RecordingRunner(AgentRunner):
    """Observa los ficheros que el agente dice escribir, delegando en el runner real.

    El contrato guarda qué artefactos se entregaron, pero no los ficheros que cada intento
    escribió; el informe los necesita, así que se observan sin cambiar el flujo del producto.
    """

    def __init__(self, runner: AgentRunner) -> None:
        self._runner = runner
        self.written_paths: list[str] = []

    async def run(self, context: AgentContext, workspace: str) -> AgentRunDTO:
        """Delega la llamada al runner recibido y anota lo que escribió."""
        result = await self._runner.run(context, workspace)
        for path in result.written_paths:
            if path not in self.written_paths:
                self.written_paths.append(path)
        return result


def _unit_drafts(task: TaskFixture, assigned: dict[str, str]) -> list[UnitDraft]:
    """Las unidades de la fixture, con el agente que la composición asignó a su nivel.

    El título de cada unidad lleva la regla de rutas explícita (`with_path_rule`), la misma que
    recibe el modo de un solo agente: los ficheros son exactamente los declarados, sin carpetas.
    """
    return [
        UnitDraft(
            id=unit.id,
            title=with_path_rule(unit.title, unit.artifacts),
            agent_id=assigned[unit.level],
            artifacts=list(unit.artifacts),
            depends_on=list(unit.depends_on),
            criterion=unit.criterion,
        )
        for unit in task.units
    ]


def _interface_drafts(task: TaskFixture) -> list[InterfaceDraft]:
    """Las interfaces declaradas por la fixture, tal cual."""
    return [
        InterfaceDraft(
            signature=interface.signature,
            produces=interface.produces,
            consumes=interface.consumes,
            artifact=interface.artifact,
        )
        for interface in task.interfaces
    ]


def _retries(execution: ExecutionDTO) -> int:
    """Reintentos de la ejecución: los intentos que no son el original."""
    return sum(
        1
        for outcome in execution.outcomes
        for attempt in outcome.attempts
        if attempt.level != ORIGINAL_ATTEMPT
    )


def _unit_measurements(execution: ExecutionDTO) -> list[UnitMeasurement]:
    """La medida de cada unidad que el producto ejecutó, con su agente efectivo."""
    return [
        UnitMeasurement(
            unit_id=outcome.unit_id,
            agent_id=outcome.attempts[-1].agent_id if outcome.attempts else "",
            status=outcome.status,
            attempts=len(outcome.attempts),
            reason=outcome.reason,
        )
        for outcome in execution.outcomes
    ]

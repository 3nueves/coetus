"""Tests de la tarea de fondo que ejecuta un contrato, con fakes de los dos puertos."""
import ast
import inspect
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from pathlib import Path

import httpx

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.execution.application.commands.deliver_unit import DeliverUnit
from coetus.execution.application.commands.reserve_artifact import ReserveArtifact
from coetus.execution.application.dtos.agent_run_dto import AgentRunDTO
from coetus.execution.application.dtos.criterion_result_dto import CriterionResultDTO
from coetus.execution.application.dtos.unit_title_dto import UnitTitleDTO
from coetus.execution.application.exceptions import AgentRunError
from coetus.execution.application.interfaces.agent_catalog import AgentCatalog
from coetus.execution.application.interfaces.agent_runner import AgentRunner
from coetus.execution.application.interfaces.contract_repository import ContractRepository
from coetus.execution.application.interfaces.criterion_verifier import CriterionVerifier
from coetus.execution.application.interfaces.execution_repository import ExecutionRepository
from coetus.execution.application.interfaces.task_reader import TaskReader
from coetus.execution.application.tasks.run_execution import RunExecution
from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.entities.execution import Execution
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.entities.unit_outcome import (
    AGENT_FAILED_REASON,
    ARTIFACT_UNAVAILABLE_REASON,
    BUDGET_EXHAUSTED_REASON,
    CRITERION_FAILED_REASON,
    DEPENDENCY_BLOCKED_REASON,
    GLOBAL_BUDGET_EXHAUSTED_REASON,
    INTERFACE_BROKEN_REASON,
    REPAIR_UNAVAILABLE_REASON,
    TOKEN_BUDGET_EXHAUSTED_REASON,
    UNCOVERED_LEVEL_REASON,
)
from coetus.execution.domain.events.criterion_failed import CriterionFailed
from coetus.execution.domain.events.execution_finished import ExecutionFinished
from coetus.execution.domain.events.unit_delivered import UnitDelivered
from coetus.execution.domain.value_objects.agent_context import AgentContext
from coetus.execution.domain.value_objects.artifact_status import (
    DELIVERED_STATUS,
    FREE_STATUS,
    RESERVED_STATUS,
    ArtifactStatus,
)
from coetus.execution.domain.value_objects.execution_status import (
    COMPLETED_EXECUTION_STATUS,
    ESCALATED_EXECUTION_STATUS,
    FAILED_EXECUTION_STATUS,
    PENDING_EXECUTION_STATUS,
    RUNNING_EXECUTION_STATUS,
    ExecutionStatus,
)
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration
from coetus.execution.domain.value_objects.unit_status import (
    DELIVERED_UNIT_STATUS,
    PENDING_UNIT_STATUS,
    UnitStatus,
)
from coetus.execution.domain.value_objects.workspace_path import WorkspacePath
from coetus.execution.infrastructure.adapters.llm_agent_runner import LlmAgentRunner
from coetus.shared.application.interfaces.event_bus import EventBus, EventHandler
from coetus.shared.domain.events import DomainEvent
from coetus.shared.domain.token_usage import TokenUsage
from coetus.tasks.domain.entities.task import Task
from coetus.tasks.domain.entities.task_status import PENDING_STATUS, TaskStatus
from coetus.tasks.domain.value_objects.criticity import Criticity
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile

EXECUTION_SRC = Path(__file__).resolve().parents[3] / "src" / "coetus" / "execution"
RUN_EXECUTION_MODULE = EXECUTION_SRC / "application" / "tasks" / "run_execution.py"
FORBIDDEN_IMPORTS = ("httpx", "requests", "aiohttp", "subprocess")
MESSAGING_HINTS = ("message", "mailbox", "inbox", "channel", "conversation", "chat")
UNSAFE_CRITERION = "rm -rf /"


def _criterion(unit_id: str) -> str:
    """Criterio de una unidad: un comando real de Python, como los de los contratos de verdad."""
    return f'python -c "criterio de {unit_id}"'


def _unit(
    unit_id: str,
    depends_on: list[str] | None = None,
    delivered: bool = False,
    criterion: str | None = None,
) -> Unit:
    """Construye una unidad con un artefacto, su criterio y su estado."""
    return Unit(
        id=unit_id,
        title=f"unidad {unit_id}",
        agent_id=f"a-{unit_id}",
        artifacts=[
            Artifact(
                path=f"src/{unit_id}.py",
                unit_id=unit_id,
                status=ArtifactStatus(DELIVERED_STATUS if delivered else FREE_STATUS),
            )
        ],
        depends_on=list(depends_on or []),
        criterion=criterion if criterion is not None else _criterion(unit_id),
        status=UnitStatus(DELIVERED_UNIT_STATUS if delivered else PENDING_UNIT_STATUS),
    )


def _contract(
    units: list[Unit] | None = None,
    interfaces: list[InterfaceDeclaration] | None = None,
) -> Contract:
    """Contrato de tres unidades en cadena, con una interfaz entre u1 y u2."""
    now = datetime.now(timezone.utc)
    return Contract(
        id="c1",
        task_id="t1",
        team_id="team-1",
        member_ids=["a-u1", "a-u2", "a-u3"],
        units=units if units is not None else [_unit("u1"), _unit("u2", ["u1"]), _unit("u3", ["u2"])],
        interfaces=interfaces
        if interfaces is not None
        else [InterfaceDeclaration(signature="saluda(nombre)", produces="u1", consumes="u2")],
        handoff_log=[],
        created_at=now,
        updated_at=now,
    )


def _execution(unit_ids: list[str] | None = None, status: str = PENDING_EXECUTION_STATUS) -> Execution:
    """Construye la ejecución de un contrato con su plan."""
    now = datetime.now(timezone.utc)
    return Execution(
        id="e1",
        contract_id="c1",
        workspace=WorkspacePath("demo"),
        status=ExecutionStatus(status),
        unit_ids=list(unit_ids if unit_ids is not None else ["u1", "u2", "u3"]),
        outcomes=[],
        created_at=now,
        updated_at=now,
        finished_at=None,
    )


def _profile(hard: str, medium: str, soft: str) -> AgentProfile:
    """Perfil de un agente con sus tres arquetipos."""
    return AgentProfile(hard=Archetype(hard), medium=Archetype(medium), soft=Archetype(soft))


def _required_profile() -> RequiredProfile:
    """Perfil requerido de la tarea: el ejemplo del §4.6 del design."""
    return RequiredProfile(
        hard=Archetype("astronaut"),
        medium=Archetype("planner"),
        soft=Archetype("symbolist"),
    )


def _task(required: RequiredProfile | None = None) -> Task:
    """Tarea clasificada con su perfil requerido."""
    now = datetime.now(timezone.utc)
    return Task(
        id="t1",
        text="texto de la tarea",
        title="tarea de prueba",
        required_profile=required if required is not None else _required_profile(),
        criticity=Criticity("must"),
        status=TaskStatus(PENDING_STATUS),
        needs_review=False,
        confidence=0.9,
        created_at=now,
        updated_at=now,
    )


def _agent(agent_id: str, hard: str, medium: str, soft: str) -> Agent:
    """Agente del catálogo con su perfil de tres arquetipos."""
    now = datetime.now(timezone.utc)
    return Agent(
        id=agent_id,
        name=f"agente {agent_id}",
        profile=_profile(hard, medium, soft),
        created_at=now,
        updated_at=now,
    )


def _snapshot(contract: Contract) -> dict:
    """Fotografía de lo declarativo del contrato: lo que la ejecución no debe tocar."""
    return {
        "task_id": contract.task_id,
        "team_id": contract.team_id,
        "member_ids": tuple(contract.member_ids),
        "units": [
            (
                unit.id,
                unit.title,
                unit.agent_id,
                tuple(unit.artifact_paths()),
                tuple(unit.depends_on),
                unit.criterion,
            )
            for unit in contract.units
        ],
        "interfaces": [
            (interface.signature, interface.produces, interface.consumes)
            for interface in contract.interfaces
        ],
    }


class InMemoryContractRepository(ContractRepository):
    """Repositorio de contrato en memoria: cada lectura reconstruye el agregado."""

    def __init__(self, contract: Contract) -> None:
        self.declarations = contract
        self.unit_statuses = {unit.id: unit.status.value for unit in contract.units}
        self.artifact_statuses = {
            artifact.path: artifact.status.value
            for unit in contract.units
            for artifact in unit.artifacts
        }
        self.handoff_log: list[str] = list(contract.handoff_log)

    def load(self) -> Contract:
        """Reconstruye el agregado con el estado guardado."""
        return Contract(
            id=self.declarations.id,
            task_id=self.declarations.task_id,
            team_id=self.declarations.team_id,
            member_ids=list(self.declarations.member_ids),
            units=[
                Unit(
                    id=unit.id,
                    title=unit.title,
                    agent_id=unit.agent_id,
                    artifacts=[
                        Artifact(
                            path=artifact.path,
                            unit_id=unit.id,
                            status=ArtifactStatus(self.artifact_statuses[artifact.path]),
                        )
                        for artifact in unit.artifacts
                    ],
                    depends_on=list(unit.depends_on),
                    criterion=unit.criterion,
                    status=UnitStatus(self.unit_statuses[unit.id]),
                )
                for unit in self.declarations.units
            ],
            interfaces=list(self.declarations.interfaces),
            handoff_log=list(self.handoff_log),
            created_at=self.declarations.created_at,
            updated_at=self.declarations.updated_at,
        )

    async def save(self, contract: Contract) -> None:
        """Guarda el contrato."""
        self.declarations = contract

    async def find_by_id(self, contract_id: str) -> Contract | None:
        """Devuelve el contrato si coincide el identificador."""
        if contract_id != self.declarations.id:
            return None
        return self.load()

    async def find_unit(self, contract_id: str, unit_id: str) -> Unit | None:
        """Devuelve la unidad del contrato."""
        return self.load().find_unit(unit_id)

    async def reserve_artifact(self, contract_id: str, unit_id: str, path: str) -> bool:
        """Reserva el artefacto solo si sigue libre."""
        if self.artifact_statuses.get(path) != FREE_STATUS:
            return False
        self.artifact_statuses[path] = RESERVED_STATUS
        return True

    async def deliver_unit(self, contract_id: str, unit_id: str, handoff_line: str) -> bool:
        """Entrega la unidad solo si todos sus artefactos están reservados."""
        unit = self.declarations.find_unit(unit_id)
        if unit is None or self.unit_statuses[unit_id] == DELIVERED_UNIT_STATUS:
            return False
        paths = unit.artifact_paths()
        if any(self.artifact_statuses[path] != RESERVED_STATUS for path in paths):
            return False
        for path in paths:
            self.artifact_statuses[path] = DELIVERED_STATUS
        self.unit_statuses[unit_id] = DELIVERED_UNIT_STATUS
        self.handoff_log.append(handoff_line)
        return True

    async def release_reserved_artifacts(self, contract_id: str) -> list[str]:
        """Devuelve a libre los reservados que quedaron colgados y registra una línea."""
        contract = self.load()
        lines = contract.release_reserved_artifacts()
        if not lines:
            return []
        for unit in contract.units:
            for artifact in unit.artifacts:
                self.artifact_statuses[artifact.path] = artifact.status.value
        self.handoff_log = list(contract.handoff_log)
        return lines

    async def list_units(self, contract_id: str, limit: int, offset: int) -> list[Unit]:
        """Lista las unidades del contrato."""
        return self.load().units[offset : offset + limit]

    async def count_units(self, contract_id: str) -> int:
        """Cuenta las unidades del contrato."""
        return len(self.declarations.units)

    async def list_unit_titles(self, contract_ids: Sequence[str]) -> list[UnitTitleDTO]:
        """Devuelve el título de cada unidad declarada de los contratos pedidos."""
        if self.declarations.id not in set(contract_ids):
            return []
        return [
            UnitTitleDTO(
                contract_id=self.declarations.id,
                unit_id=unit.id,
                title=unit.title,
            )
            for unit in self.declarations.units
        ]


class InMemoryExecutionRepository(ExecutionRepository):
    """Repositorio de ejecuciones en memoria con transiciones guardadas."""

    def __init__(self, execution: Execution | None = None) -> None:
        self.execution = execution
        self.persisted_status = execution.status.value if execution is not None else None
        self.outcomes: list[tuple[str, int]] = []
        self.usage_updates: list[TokenUsage] = []

    async def save(self, execution: Execution) -> None:
        """Guarda la ejecución."""
        self.execution = execution
        self.persisted_status = execution.status.value

    async def find_by_id(self, execution_id: str) -> Execution | None:
        """Devuelve la ejecución si coincide el identificador."""
        if self.execution is None or self.execution.id != execution_id:
            return None
        return self.execution

    async def mark_running(self, execution_id: str, started_at: datetime) -> bool:
        """Arranca la ejecución solo si seguía pendiente."""
        if self.persisted_status != PENDING_EXECUTION_STATUS:
            return False
        self.persisted_status = RUNNING_EXECUTION_STATUS
        return True

    async def record_outcome(self, execution_id: str, outcome, position: int) -> None:
        """Registra el resultado de una unidad."""
        self.outcomes.append((outcome.unit_id, position))

    async def record_usage(self, execution_id: str, tokens_spent: TokenUsage) -> None:
        """Apunta el gasto acumulado que la ejecución persiste."""
        self.usage_updates.append(tokens_spent)

    async def finish(self, execution_id: str, status: str, finished_at: datetime) -> bool:
        """Cierra la ejecución solo si seguía en curso."""
        if self.persisted_status != RUNNING_EXECUTION_STATUS:
            return False
        self.persisted_status = status
        return True

    async def find_recent(self, limit: int) -> list[Execution]:
        """Devuelve su ejecución si el límite lo permite; sin ejecución, nada."""
        if self.execution is None or limit < 1:
            return []
        return [self.execution]


class FakeAgentRunner(AgentRunner):
    """Agente falso: escribe los artefactos de su unidad, sin red y sin procesos."""

    def __init__(
        self,
        error: Exception | None = None,
        foreign_path: str | None = None,
        journal: list[str] | None = None,
        usage: TokenUsage | None = None,
        error_usage: TokenUsage | None = None,
    ) -> None:
        self.contexts: list[AgentContext] = []
        self.workspaces: list[str] = []
        self.error = error
        self.foreign_path = foreign_path
        self.journal = journal if journal is not None else []
        self.usage = usage if usage is not None else TokenUsage.zero()
        self.error_usage = error_usage

    async def run(self, context: AgentContext, workspace: str) -> AgentRunDTO:
        """Registra el contexto y devuelve sus artefactos como escritos."""
        self.contexts.append(context)
        self.workspaces.append(workspace)
        self.journal.append(f"agente:{context.unit_id}")
        if self.foreign_path is not None:
            context.assert_can_write(self.foreign_path)
        if self.error is not None:
            if self.error_usage is not None:
                raise AgentRunError(str(self.error), usage=self.error_usage)
            raise self.error
        return AgentRunDTO(written_paths=list(context.artifacts), usage=self.usage)


class FakeCriterionVerifier(CriterionVerifier):
    """Verificador falso: decide en verde o en rojo, sin lanzar ningún proceso."""

    def __init__(
        self,
        failing: set[str] | None = None,
        journal: list[str] | None = None,
        plan: dict[str, list[int]] | None = None,
    ) -> None:
        self.calls: list[tuple[str, str]] = []
        self.failing = failing or set()
        self.plan = dict(plan or {})
        self.journal = journal if journal is not None else []
        self._consumed: dict[str, int] = {}

    def _exit_code(self, criterion: str) -> int:
        """Código de salida del intento: el del plan, y si se agotó, el de siempre."""
        index = self._consumed.get(criterion, 0)
        self._consumed[criterion] = index + 1
        planned = self.plan.get(criterion)
        if planned is not None and index < len(planned):
            return planned[index]
        return 1 if criterion in self.failing else 0

    async def verify(self, workspace: str, criterion: str) -> CriterionResultDTO:
        """Registra el criterio y devuelve su veredicto."""
        self.calls.append((workspace, criterion))
        self.journal.append(f"criterio:{criterion}")
        exit_code = self._exit_code(criterion)
        log = "todo verde" if exit_code == 0 else f"{exit_code} failed"
        return CriterionResultDTO(passed=exit_code == 0, exit_code=exit_code, log=log)


class FakeTaskReader(TaskReader):
    """Lector de tareas falso: devuelve la tarea indicada, o ninguna."""

    def __init__(self, task: Task | None = None) -> None:
        self.task = task
        self.calls: list[str] = []

    async def find_task(self, task_id: str) -> Task | None:
        """Registra la lectura y devuelve la tarea, o None si no hay."""
        self.calls.append(task_id)
        return self.task


class FakeAgentCatalog(AgentCatalog):
    """Catálogo de agentes falso: perfiles en memoria, sin base de datos."""

    def __init__(self, agents: list[Agent] | None = None) -> None:
        self.agents = list(agents or [])
        self.by_id_calls: list[str] = []
        self.list_calls = 0

    async def find_by_id(self, agent_id: str) -> Agent | None:
        """Registra la lectura y devuelve el agente, o None si no está."""
        self.by_id_calls.append(agent_id)
        return next((agent for agent in self.agents if agent.id == agent_id), None)

    async def list_agents(self) -> list[Agent]:
        """Devuelve todo el catálogo."""
        self.list_calls += 1
        return list(self.agents)


class RecordingEventBus(EventBus):
    """Bus de eventos que solo apunta lo publicado."""

    def __init__(self) -> None:
        self.events: list[DomainEvent] = []

    async def publish(self, event: DomainEvent) -> None:
        """Registra el evento."""
        self.events.append(event)

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        """No se usa en estos tests."""
        raise NotImplementedError

    def of_type(self, event_type: str) -> list[DomainEvent]:
        """Eventos publicados de ese tipo."""
        return [event for event in self.events if event.event_type == event_type]


class SnapshottingEventBus(RecordingEventBus):
    """Bus que fotografía el handoff del contrato al publicar el cierre (R18)."""

    def __init__(self, repository: "InMemoryContractRepository") -> None:
        super().__init__()
        self.repository = repository
        self.handoff_at_finish: list[str] | None = None
        self.artifacts_at_finish: dict[str, str] | None = None

    async def publish(self, event: DomainEvent) -> None:
        """Fotografía el estado persistido antes de registrar el evento."""
        if event.event_type == "ExecutionFinished":
            self.handoff_at_finish = list(self.repository.handoff_log)
            self.artifacts_at_finish = dict(self.repository.artifact_statuses)
        await super().publish(event)


async def _commit(journal: list[str]) -> None:
    """Commit falso que deja rastro en el diario."""
    journal.append("commit")


class Wiring:
    """El grafo completo de la tarea de fondo con fakes en todos los puertos."""

    def __init__(
        self,
        contract: Contract,
        execution: Execution,
        failing: set[str] | None = None,
        agent_error: Exception | None = None,
        foreign_path: str | None = None,
        plan: dict[str, list[int]] | None = None,
        task_reader: TaskReader | None = None,
        agent_catalog: AgentCatalog | None = None,
        repair_budget: int = 2,
        repair_global_budget: int = 6,
        agent_runner: AgentRunner | None = None,
        bus_factory: Callable[["InMemoryContractRepository"], EventBus] | None = None,
        usage: TokenUsage | None = None,
        error_usage: TokenUsage | None = None,
        max_tokens: int = 0,
    ) -> None:
        self.journal: list[str] = []
        self.contract_repo = InMemoryContractRepository(contract)
        self.execution_repo = InMemoryExecutionRepository(execution)
        self.runner = agent_runner if agent_runner is not None else FakeAgentRunner(
            error=agent_error,
            foreign_path=foreign_path,
            journal=self.journal,
            usage=usage,
            error_usage=error_usage,
        )
        self.verifier = FakeCriterionVerifier(
            failing=failing,
            journal=self.journal,
            plan=plan,
        )
        self.bus = (
            bus_factory(self.contract_repo) if bus_factory is not None else RecordingEventBus()
        )
        self.task = RunExecution(
            contract_repository=self.contract_repo,
            execution_repository=self.execution_repo,
            reserve_artifact=ReserveArtifact(
                contract_repository=self.contract_repo,
                event_bus=self.bus,
            ),
            deliver_unit=DeliverUnit(
                contract_repository=self.contract_repo,
                event_bus=self.bus,
            ),
            agent_runner=self.runner,
            criterion_verifier=self.verifier,
            event_bus=self.bus,
            commit_fn=lambda: _commit(self.journal),
            task_reader=task_reader,
            agent_catalog=agent_catalog,
            repair_budget=repair_budget,
            repair_global_budget=repair_global_budget,
            max_tokens=max_tokens,
        )


def _wiring(
    contract: Contract | None = None,
    execution: Execution | None = None,
    failing: set[str] | None = None,
    agent_error: Exception | None = None,
    foreign_path: str | None = None,
    plan: dict[str, list[int]] | None = None,
    task_reader: TaskReader | None = None,
    agent_catalog: AgentCatalog | None = None,
    repair_budget: int = 2,
    repair_global_budget: int = 6,
    agent_runner: AgentRunner | None = None,
    bus_factory: Callable[["InMemoryContractRepository"], EventBus] | None = None,
    usage: TokenUsage | None = None,
    error_usage: TokenUsage | None = None,
    max_tokens: int = 0,
) -> Wiring:
    """Construye el grafo con un contrato y una ejecución por defecto."""
    return Wiring(
        contract if contract is not None else _contract(),
        execution if execution is not None else _execution(),
        failing=failing,
        agent_error=agent_error,
        foreign_path=foreign_path,
        plan=plan,
        task_reader=task_reader,
        agent_catalog=agent_catalog,
        repair_budget=repair_budget,
        repair_global_budget=repair_global_budget,
        agent_runner=agent_runner,
        bus_factory=bus_factory,
        usage=usage,
        error_usage=error_usage,
        max_tokens=max_tokens,
    )


def _repair_wiring(
    plan: dict[str, list[int]] | None = None,
    agents: list[Agent] | None = None,
    contract: Contract | None = None,
    task: Task | None = None,
    **overrides: object,
) -> Wiring:
    """Grafo con el lector de tareas y el catálogo cableados: la reparación es posible."""
    return _wiring(
        contract=contract,
        plan=plan,
        task_reader=FakeTaskReader(task if task is not None else _task()),
        agent_catalog=FakeAgentCatalog(agents if agents is not None else _default_agents()),
        **overrides,  # type: ignore[arg-type]
    )


def _default_agents() -> list[Agent]:
    """Los tres agentes del equipo, con perfiles que cubren el hard requerido."""
    return [
        _agent("a-u1", "philosopher", "astronaut", "planner"),
        _agent("a-u2", "astronaut", "planner", "symbolist"),
        _agent("a-u3", "creative", "planner", "symbolist"),
    ]


class TestRunExecutionHappyPath:
    async def test_runs_the_plan_in_order_and_delivers_every_unit(self) -> None:
        """El plan se recorre en orden: una llamada al agente y un criterio por unidad."""
        wiring = _wiring()

        result = await wiring.task.execute("e1")

        assert [context.unit_id for context in wiring.runner.contexts] == ["u1", "u2", "u3"]
        assert [criterion for _, criterion in wiring.verifier.calls] == [
            _criterion("u1"),
            _criterion("u2"),
            _criterion("u3"),
        ]
        assert [unit_id for unit_id, _ in wiring.execution_repo.outcomes] == ["u1", "u2", "u3"]
        assert [position for _, position in wiring.execution_repo.outcomes] == [0, 1, 2]
        assert result.status == COMPLETED_EXECUTION_STATUS
        assert [outcome.status for outcome in result.outcomes] == [
            "entregada",
            "entregada",
            "entregada",
        ]
        assert result.finished_at is not None

    async def test_commits_after_every_unit(self) -> None:
        """La transacción se confirma tras arrancar, tras cada intento y tras cada unidad."""
        wiring = _wiring()

        await wiring.task.execute("e1")

        assert wiring.journal == [
            "commit",
            "agente:u1",
            "commit",
            f"criterio:{_criterion('u1')}",
            "commit",
            "agente:u2",
            "commit",
            f"criterio:{_criterion('u2')}",
            "commit",
            "agente:u3",
            "commit",
            f"criterio:{_criterion('u3')}",
            "commit",
            "commit",
        ]

    async def test_delivers_the_units_and_finishes_the_execution(self) -> None:
        """Se entrega cada unidad (UnitDelivered) y se cierra la ejecución."""
        wiring = _wiring()

        await wiring.task.execute("e1")

        delivered = wiring.bus.of_type("UnitDelivered")
        assert [event.payload["unit_id"] for event in delivered] == ["u1", "u2", "u3"]
        assert all(isinstance(event, UnitDelivered) for event in delivered)
        assert len(wiring.bus.of_type("ExecutionFinished")) == 1
        finished = wiring.bus.of_type("ExecutionFinished")[0]
        assert isinstance(finished, ExecutionFinished)
        assert finished.payload["status"] == COMPLETED_EXECUTION_STATUS
        assert finished.payload["delivered"] == 3
        assert finished.payload["failed"] == 0

    async def test_the_agent_only_sees_its_own_unit_and_its_interfaces(self) -> None:
        """El contexto de cada unidad solo lleva lo suyo y el artefacto de sus interfaces."""
        wiring = _wiring()

        await wiring.task.execute("e1")

        second = wiring.runner.contexts[1]
        assert second.unit_id == "u2"
        assert second.artifacts == ["src/u2.py"]
        assert second.criterion == _criterion("u2")
        assert [interface.signature for interface in second.interfaces] == ["saluda(nombre)"]
        assert [interface.artifact for interface in second.interfaces] == ["src/u1.py"]
        assert "src/u1.py" in str(second)
        assert "unidad u1" not in str(second)
        assert "a-u1" not in str(second)
        assert "unidad u3" not in str(second)
        assert "src/u3.py" not in str(second)
        assert all(workspace == "demo" for workspace in wiring.runner.workspaces)


class TestRunExecutionFailures:
    async def test_a_red_criterion_does_not_deliver_the_unit(self) -> None:
        """El criterio en rojo no entrega la unidad: queda pendiente, con su log y su artefacto libre.

        Sin catálogo ni tarea cableados la reparación no puede calcular el siguiente
        candidato, así que la unidad escala (R26) en vez de entregarse; al cerrar la
        ejecución, el artefacto que quedó reservado vuelve a libre.
        """
        wiring = _wiring(failing={_criterion("u1")})

        result = await wiring.task.execute("e1")

        first = result.outcomes[0]
        assert first.status == "escalada"
        assert first.reason == REPAIR_UNAVAILABLE_REASON
        assert first.criterion_log == "1 failed"
        assert wiring.contract_repo.unit_statuses["u1"] == PENDING_UNIT_STATUS
        assert wiring.contract_repo.artifact_statuses["src/u1.py"] == FREE_STATUS
        assert result.status == ESCALATED_EXECUTION_STATUS
        failed = wiring.bus.of_type("CriterionFailed")
        assert len(failed) == 2
        assert all(isinstance(event, CriterionFailed) for event in failed)
        assert [event.payload["unit_id"] for event in failed] == ["u1", "u1"]
        assert failed[0].payload["criterion_log"] == "1 failed"

    async def test_a_missing_dependency_does_not_ask_the_agent(self) -> None:
        """Una dependencia no entregada marca la unidad fallida sin llamar al agente."""
        wiring = _wiring(agent_error=AgentRunError("el modelo no respondió"))

        result = await wiring.task.execute("e1")

        assert [context.unit_id for context in wiring.runner.contexts] == ["u1"]
        assert wiring.verifier.calls == []
        second = result.outcomes[1]
        assert second.status == "fallida"
        assert second.reason == f"{DEPENDENCY_BLOCKED_REASON}: u1"
        third = result.outcomes[2]
        assert third.reason == f"{DEPENDENCY_BLOCKED_REASON}: u2"
        assert result.status == FAILED_EXECUTION_STATUS

    async def test_an_unavailable_artifact_fails_the_unit_without_asking_the_agent(self) -> None:
        """Un artefacto que ya no está libre falla la unidad antes de llamar al agente."""
        wiring = _wiring()
        await wiring.contract_repo.reserve_artifact("c1", "u1", "src/u1.py")

        result = await wiring.task.execute("e1")

        assert wiring.runner.contexts == []
        first = result.outcomes[0]
        assert first.status == "fallida"
        assert first.reason.startswith(ARTIFACT_UNAVAILABLE_REASON)
        assert result.status == FAILED_EXECUTION_STATUS

    async def test_an_agent_failure_keeps_the_execution_going(self) -> None:
        """Un agente que falla deja su unidad fallida y la ejecución sigue con las demás."""
        contract = _contract(units=[_unit("u1"), _unit("u2"), _unit("u3")])
        wiring = _wiring(contract=contract, agent_error=AgentRunError("el modelo no respondió"))

        result = await wiring.task.execute("e1")

        assert [context.unit_id for context in wiring.runner.contexts] == ["u1", "u2", "u3"]
        for outcome in result.outcomes:
            assert outcome.status == "fallida"
            assert "el modelo no respondió" in outcome.reason
        assert result.status == FAILED_EXECUTION_STATUS
        finished = wiring.bus.of_type("ExecutionFinished")[0]
        assert finished.payload["delivered"] == 0
        assert finished.payload["failed"] == 3
        assert wiring.contract_repo.artifact_statuses["src/u1.py"] == FREE_STATUS

    async def test_a_foreign_file_from_the_agent_fails_the_unit(self) -> None:
        """Un fichero que no es de la unidad deja la unidad fallida y no entrega nada."""
        wiring = _wiring(foreign_path="src/u9.py")

        result = await wiring.task.execute("e1")

        assert result.outcomes[0].status == "fallida"
        assert "src/u9.py" in result.outcomes[0].reason
        assert wiring.contract_repo.unit_statuses["u1"] == PENDING_UNIT_STATUS
        assert wiring.contract_repo.handoff_log == ["u1 liberada: src/u1.py"]
        assert result.status == FAILED_EXECUTION_STATUS

    async def test_an_unexpected_agent_error_does_not_break_the_run(self) -> None:
        """Un error inesperado del agente se convierte en el fallo de esa unidad."""
        wiring = _wiring(agent_error=RuntimeError("boom"))

        result = await wiring.task.execute("e1")

        assert result.outcomes[0].status == "fallida"
        assert "boom" in result.outcomes[0].reason
        assert result.status == FAILED_EXECUTION_STATUS

    async def test_a_failed_unit_always_carries_a_reason(self) -> None:
        """Ninguna unidad fallida queda sin motivo."""
        wiring = _wiring(failing={_criterion("u1")}, agent_error=AgentRunError("sin respuesta"))

        result = await wiring.task.execute("e1")

        for outcome in result.outcomes:
            if outcome.status == "fallida":
                assert outcome.reason
                assert outcome.reason.strip()


class TestRunExecutionAlreadyDelivered:
    async def test_an_already_delivered_unit_is_not_asked_again(self) -> None:
        """Una unidad ya entregada en el contrato no se reserva ni se pide al agente."""
        contract = _contract(
            units=[_unit("u1", delivered=True), _unit("u2", ["u1"]), _unit("u3", ["u2"])]
        )
        wiring = _wiring(contract=contract)

        result = await wiring.task.execute("e1")

        assert [context.unit_id for context in wiring.runner.contexts] == ["u2", "u3"]
        assert result.outcomes[0].status == "entregada"
        assert result.status == COMPLETED_EXECUTION_STATUS

    async def test_a_running_execution_is_not_executed_twice(self) -> None:
        """Si otro se adelantó, no se ejecuta ninguna unidad ni se cambia el estado."""
        execution = _execution(status=RUNNING_EXECUTION_STATUS)
        wiring = _wiring(execution=execution)

        result = await wiring.task.execute("e1")

        assert wiring.runner.contexts == []
        assert wiring.verifier.calls == []
        assert wiring.execution_repo.outcomes == []
        assert wiring.bus.events == []
        assert result.status == RUNNING_EXECUTION_STATUS


class TestRunExecutionContractScope:
    async def test_the_contract_structure_is_untouched(self) -> None:
        """La ejecución no crea, modifica ni borra unidades ni interfaces del contrato."""
        contract = _contract()
        before = _snapshot(contract)
        wiring = _wiring(contract=contract)

        await wiring.task.execute("e1")

        assert _snapshot(wiring.contract_repo.declarations) == before
        assert len(wiring.contract_repo.declarations.units) == 3
        assert wiring.contract_repo.handoff_log == [
            "u1 entregada por a-u1: src/u1.py",
            "u2 entregada por a-u2: src/u2.py",
            "u3 entregada por a-u3: src/u3.py",
        ]

    async def test_the_structure_survives_a_failed_run(self) -> None:
        """Con el criterio en rojo tampoco se toca la estructura del contrato."""
        contract = _contract()
        before = _snapshot(contract)
        wiring = _wiring(contract=contract, failing={_criterion("u1"), _criterion("u2")})

        await wiring.task.execute("e1")

        assert _snapshot(wiring.contract_repo.declarations) == before
        assert wiring.contract_repo.handoff_log == ["u1 liberada: src/u1.py"]


class TestRunExecutionScope:
    def test_exposes_no_messaging_port_between_units(self) -> None:
        """No hay ningún puerto de mensajería ni conversación entre unidades."""
        parameters = set(inspect.signature(RunExecution.__init__).parameters)

        assert parameters.isdisjoint(
            {"messages", "mailbox", "inbox", "channel", "conversation", "chat"}
        )
        assert set(AgentRunner.__abstractmethods__) == {"run"}
        offenders = [
            path.name
            for path in EXECUTION_SRC.rglob("*.py")
            if any(hint in path.name.lower() for hint in MESSAGING_HINTS)
        ]
        assert offenders == []

    def test_does_not_import_network_or_processes(self) -> None:
        """La tarea de fondo no sale a la red ni lanza procesos: los puertos la aíslan."""
        tree = ast.parse(RUN_EXECUTION_MODULE.read_text(encoding="utf-8"))
        imported: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module)

        assert [name for name in imported if name.split(".")[0] in FORBIDDEN_IMPORTS] == []

    def test_needs_both_ports_and_a_commit_function(self) -> None:
        """El grafo de la tarea recibe los dos puertos y el commit de su propia sesión."""
        parameters = set(inspect.signature(RunExecution.__init__).parameters)

        assert parameters == {
            "self",
            "contract_repository",
            "execution_repository",
            "reserve_artifact",
            "deliver_unit",
            "agent_runner",
            "criterion_verifier",
            "event_bus",
            "commit_fn",
            "task_reader",
            "agent_catalog",
            "repair_budget",
            "repair_global_budget",
            "max_tokens",
            "allowed_commands",
        }

    def test_the_repair_reads_through_its_two_ports(self) -> None:
        """La reparación no sale a la red: lee la tarea y el catálogo por sus puertos."""
        parameters = set(inspect.signature(RunExecution.__init__).parameters)

        assert {"task_reader", "agent_catalog"} <= parameters
        assert set(AgentCatalog.__abstractmethods__) == {"find_by_id", "list_agents"}


class TestRunExecutionRepairN1:
    async def test_a_red_criterion_is_retried_with_the_same_agent_and_the_log(self) -> None:
        """N1: el reintento usa el mismo agente y recibe el log del criterio anterior."""
        wiring = _repair_wiring(plan={_criterion("u1"): [1, 0]})

        await wiring.task.execute("e1")

        contexts = [context for context in wiring.runner.contexts if context.unit_id == "u1"]
        assert len(contexts) == 2
        assert [context.agent_id for context in contexts] == ["a-u1", "a-u1"]
        assert contexts[0].previous_error is None
        assert contexts[1].previous_error == "1 failed"
        assert [criterion for _, criterion in wiring.verifier.calls] == [
            _criterion("u1"),
            _criterion("u1"),
            _criterion("u2"),
            _criterion("u3"),
        ]

    async def test_the_outcome_records_the_two_attempts_and_delivers_the_unit(self) -> None:
        """El resultado registra los dos intentos con su nivel y su motivo, y entrega."""
        wiring = _repair_wiring(plan={_criterion("u1"): [1, 0]})

        result = await wiring.task.execute("e1")

        outcome = result.outcomes[0]
        assert [attempt.level for attempt in outcome.attempts] == ["original", "n1"]
        assert [attempt.agent_id for attempt in outcome.attempts] == ["a-u1", "a-u1"]
        assert [attempt.passed for attempt in outcome.attempts] == [False, True]
        assert outcome.attempts[0].reason == CRITERION_FAILED_REASON
        assert outcome.attempts[1].reason is None
        assert outcome.attempts[0].criterion_log == "1 failed"
        assert outcome.status == "entregada"
        assert wiring.contract_repo.unit_statuses["u1"] == DELIVERED_UNIT_STATUS
        assert result.status == COMPLETED_EXECUTION_STATUS

    async def test_the_repair_is_published_with_its_level_and_agent(self) -> None:
        """Se publica UnitRepaired al aplicar el nivel, con el agente efectivo."""
        wiring = _repair_wiring(plan={_criterion("u1"): [1, 0]})

        await wiring.task.execute("e1")

        repaired = wiring.bus.of_type("UnitRepaired")
        assert len(repaired) == 1
        assert repaired[0].payload == {
            "contract_id": "c1",
            "unit_id": "u1",
            "level": "n1",
            "agent_id": "a-u1",
        }


class TestRunExecutionRepairN2:
    async def test_the_second_retry_changes_the_agent_to_the_next_best_candidate(self) -> None:
        """N2: si N1 no arregla, el reintento usa el siguiente mejor candidato del score."""
        wiring = _repair_wiring(plan={_criterion("u1"): [1, 1, 0]})

        result = await wiring.task.execute("e1")

        contexts = [context for context in wiring.runner.contexts if context.unit_id == "u1"]
        assert len(contexts) == 3
        assert [context.agent_id for context in contexts] == ["a-u1", "a-u1", "a-u2"]
        assert contexts[2].previous_error == "1 failed"
        outcome = result.outcomes[0]
        assert [attempt.level for attempt in outcome.attempts] == ["original", "n1", "n2"]
        assert [attempt.agent_id for attempt in outcome.attempts] == ["a-u1", "a-u1", "a-u2"]
        assert outcome.status == "entregada"
        assert result.status == COMPLETED_EXECUTION_STATUS

    async def test_the_changed_agent_is_not_one_already_tried(self) -> None:
        """El candidato del cambio de agente no es ninguno de los ya probados."""
        wiring = _repair_wiring(plan={_criterion("u1"): [1, 1, 0]})

        await wiring.task.execute("e1")

        repaired = wiring.bus.of_type("UnitRepaired")
        assert [(event.payload["level"], event.payload["agent_id"]) for event in repaired] == [
            ("n1", "a-u1"),
            ("n2", "a-u2"),
        ]
        assert repaired[1].payload["agent_id"] not in {
            repaired[0].payload["agent_id"],
        }


class TestRunExecutionRepairN3:
    async def test_without_a_candidate_the_unit_is_recomposed(self) -> None:
        """N3: si nadie del score cubre el nivel, la composición elige al agente."""
        wiring = _repair_wiring(
            plan={_criterion("u1"): [1, 1, 0]},
            agents=[
                _agent("a-u1", "philosopher", "astronaut", "planner"),
                _agent("a-u2", "planner", "planner", "planner"),
                _agent("a-u3", "futurist", "futurist", "futurist"),
                _agent("a-u9", "astronaut", "planner", "symbolist"),
            ],
        )

        result = await wiring.task.execute("e1")

        contexts = [context for context in wiring.runner.contexts if context.unit_id == "u1"]
        assert [context.agent_id for context in contexts] == ["a-u1", "a-u1", "a-u9"]
        outcome = result.outcomes[0]
        assert [attempt.level for attempt in outcome.attempts] == ["original", "n1", "n3"]
        assert [attempt.agent_id for attempt in outcome.attempts] == ["a-u1", "a-u1", "a-u9"]
        assert outcome.status == "entregada"
        repaired = wiring.bus.of_type("UnitRepaired")
        assert [(event.payload["level"], event.payload["agent_id"]) for event in repaired] == [
            ("n1", "a-u1"),
            ("n3", "a-u9"),
        ]
        assert result.status == COMPLETED_EXECUTION_STATUS

    async def test_an_uncovered_recomposition_escalates_the_unit(self) -> None:
        """Si la recomposición no cubre el nivel, la unidad escala y la ejecución para."""
        wiring = _repair_wiring(
            plan={_criterion("u1"): [1, 1]},
            agents=[
                _agent("a-u1", "futurist", "symbolist", "symbolist"),
                _agent("a-u2", "astronaut", "astronaut", "astronaut"),
                _agent("a-u3", "astronaut", "astronaut", "astronaut"),
            ],
        )

        result = await wiring.task.execute("e1")

        outcome = result.outcomes[0]
        assert outcome.status == "escalada"
        assert outcome.reason == UNCOVERED_LEVEL_REASON
        assert [attempt.level for attempt in outcome.attempts] == ["original", "n1"]
        assert result.status == ESCALATED_EXECUTION_STATUS
        escalated = wiring.bus.of_type("UnitEscalated")
        assert [event.payload["reason"] for event in escalated] == [UNCOVERED_LEVEL_REASON]
        assert [outcome.unit_id for outcome in result.outcomes] == ["u1"]
        assert [context.unit_id for context in wiring.runner.contexts] == ["u1", "u1"]


class TestRunExecutionRepairBudget:
    async def test_the_unit_budget_stops_at_three_attempts_and_escalates(self) -> None:
        """Con el presupuesto agotado: escalada, la ejecución para y se avisa."""
        wiring = _repair_wiring(plan={_criterion("u1"): [1, 1, 1, 1]})

        result = await wiring.task.execute("e1")

        contexts = [context for context in wiring.runner.contexts if context.unit_id == "u1"]
        assert len(contexts) == 3
        assert [context.agent_id for context in contexts] == ["a-u1", "a-u1", "a-u2"]
        assert len(wiring.verifier.calls) == 3
        outcome = result.outcomes[0]
        assert outcome.status == "escalada"
        assert outcome.reason == BUDGET_EXHAUSTED_REASON
        assert [attempt.level for attempt in outcome.attempts] == ["original", "n1", "n2"]
        assert all(attempt.passed is False for attempt in outcome.attempts)
        assert all((attempt.reason or "").strip() for attempt in outcome.attempts)
        assert outcome.criterion_log == "1 failed"

    async def test_the_remaining_units_of_the_plan_are_not_processed(self) -> None:
        """Una unidad escalada para la ejecución: las que quedan no se procesan."""
        wiring = _repair_wiring(plan={_criterion("u1"): [1, 1, 1, 1]})

        result = await wiring.task.execute("e1")

        assert [context.unit_id for context in wiring.runner.contexts] == ["u1", "u1", "u1"]
        assert [outcome.unit_id for outcome in result.outcomes] == ["u1"]
        assert wiring.execution_repo.outcomes == [("u1", 0)]
        assert result.status == ESCALATED_EXECUTION_STATUS
        assert wiring.execution_repo.persisted_status == ESCALATED_EXECUTION_STATUS

    async def test_the_escalation_and_the_closure_are_published(self) -> None:
        """Se publica UnitEscalated con su motivo y el cierre con el estado escalada."""
        wiring = _repair_wiring(plan={_criterion("u1"): [1, 1, 1, 1]})

        await wiring.task.execute("e1")

        escalated = wiring.bus.of_type("UnitEscalated")
        assert len(escalated) == 1
        assert escalated[0].payload == {
            "contract_id": "c1",
            "unit_id": "u1",
            "reason": BUDGET_EXHAUSTED_REASON,
        }
        finished = wiring.bus.of_type("ExecutionFinished")
        assert len(finished) == 1
        assert isinstance(finished[0], ExecutionFinished)
        assert finished[0].payload["status"] == ESCALATED_EXECUTION_STATUS
        assert finished[0].payload["delivered"] == 0
        assert finished[0].payload["failed"] == 0


class TestRunExecutionRepairGlobalBudget:
    async def test_the_global_budget_stops_the_execution_and_escalates(self) -> None:
        """Con el techo global agotado, el reintento que lo agotaría no se ejecuta."""
        wiring = _repair_wiring(plan={_criterion("u1"): [1, 1, 1]}, repair_global_budget=1)

        result = await wiring.task.execute("e1")

        contexts = [context for context in wiring.runner.contexts if context.unit_id == "u1"]
        assert len(contexts) == 2
        outcome = result.outcomes[0]
        assert outcome.status == "escalada"
        assert outcome.reason == GLOBAL_BUDGET_EXHAUSTED_REASON
        assert [attempt.level for attempt in outcome.attempts] == ["original", "n1"]
        assert result.status == ESCALATED_EXECUTION_STATUS
        assert len(wiring.bus.of_type("UnitEscalated")) == 1

    async def test_the_global_budget_is_shared_by_the_whole_execution(self) -> None:
        """El techo global suma los reintentos de todas las unidades de la ejecución."""
        wiring = _repair_wiring(
            plan={_criterion("u1"): [1, 0], _criterion("u2"): [1, 0]},
            repair_global_budget=1,
        )

        result = await wiring.task.execute("e1")

        assert result.outcomes[0].status == "entregada"
        assert [attempt.level for attempt in result.outcomes[0].attempts] == ["original", "n1"]
        assert result.outcomes[1].status == "escalada"
        assert result.outcomes[1].reason == GLOBAL_BUDGET_EXHAUSTED_REASON
        assert [outcome.unit_id for outcome in result.outcomes] == ["u1", "u2"]
        assert result.status == ESCALATED_EXECUTION_STATUS

    async def test_the_global_budget_is_reset_for_each_execution(self) -> None:
        """El techo se cuenta por ejecución: la misma tarea no hereda el gasto anterior."""
        contract = _contract(units=[_unit("u1"), _unit("u3")], interfaces=[])
        wiring = _repair_wiring(
            contract=contract,
            execution=_execution(unit_ids=["u1"]),
            plan={_criterion("u1"): [1, 1], _criterion("u3"): [1, 0]},
            repair_global_budget=1,
        )
        await wiring.task.execute("e1")
        assert wiring.execution_repo.persisted_status == ESCALATED_EXECUTION_STATUS

        wiring.execution_repo.execution = _execution(unit_ids=["u3"])
        wiring.execution_repo.persisted_status = PENDING_EXECUTION_STATUS
        result = await wiring.task.execute("e1")

        assert result.outcomes[0].status == "entregada"
        assert [attempt.level for attempt in result.outcomes[0].attempts] == ["original", "n1"]
        assert result.status == COMPLETED_EXECUTION_STATUS


class TestRunExecutionRepairInterface:
    async def test_an_interface_failure_escalates_without_any_retry(self) -> None:
        """Un criterio que sale con el código 2 escala sin aplicar ningún nivel."""
        wiring = _repair_wiring(plan={_criterion("u1"): [2]})

        result = await wiring.task.execute("e1")

        assert [context.unit_id for context in wiring.runner.contexts] == ["u1"]
        assert len(wiring.verifier.calls) == 1
        outcome = result.outcomes[0]
        assert outcome.status == "escalada"
        assert outcome.reason == INTERFACE_BROKEN_REASON
        assert outcome.criterion_log == "2 failed"
        assert [attempt.level for attempt in outcome.attempts] == ["original"]
        assert wiring.bus.of_type("UnitRepaired") == []
        assert [event.payload["reason"] for event in wiring.bus.of_type("UnitEscalated")] == [
            INTERFACE_BROKEN_REASON
        ]
        assert [outcome.unit_id for outcome in result.outcomes] == ["u1"]
        assert result.status == ESCALATED_EXECUTION_STATUS

    async def test_another_non_zero_code_is_repaired(self) -> None:
        """Un código distinto de cero y de 2 es un fallo ordinario: se repara."""
        wiring = _repair_wiring(plan={_criterion("u1"): [1, 0]})

        result = await wiring.task.execute("e1")

        outcome = result.outcomes[0]
        assert outcome.status == "entregada"
        assert [attempt.level for attempt in outcome.attempts] == ["original", "n1"]
        assert len(wiring.bus.of_type("UnitRepaired")) == 1


class TestRunExecutionRepairUnavailable:
    async def test_without_a_readable_task_the_unit_escalates(self) -> None:
        """Sin tarea legible no se puede calcular el candidato: la unidad escala (R26)."""
        wiring = _wiring(plan={_criterion("u1"): [1, 1]}, task_reader=FakeTaskReader())

        result = await wiring.task.execute("e1")

        outcome = result.outcomes[0]
        assert outcome.status == "escalada"
        assert outcome.reason == REPAIR_UNAVAILABLE_REASON
        assert [attempt.level for attempt in outcome.attempts] == ["original", "n1"]
        assert [event.payload["level"] for event in wiring.bus.of_type("UnitRepaired")] == ["n1"]
        assert [outcome.unit_id for outcome in result.outcomes] == ["u1"]
        assert result.status == ESCALATED_EXECUTION_STATUS

    async def test_without_a_catalog_the_unit_escalates(self) -> None:
        """Sin catálogo tampoco: el perfil del agente no se puede leer y la unidad escala."""
        wiring = _wiring(plan={_criterion("u1"): [1, 1]}, task_reader=FakeTaskReader(_task()))

        result = await wiring.task.execute("e1")

        outcome = result.outcomes[0]
        assert outcome.status == "escalada"
        assert outcome.reason == REPAIR_UNAVAILABLE_REASON
        assert [attempt.level for attempt in outcome.attempts] == ["original", "n1"]
        assert [event.payload["level"] for event in wiring.bus.of_type("UnitRepaired")] == ["n1"]
        assert result.status == ESCALATED_EXECUTION_STATUS


class TestRunExecutionRepairScope:
    async def test_the_artifacts_are_reserved_only_once_per_unit(self) -> None:
        """La reserva es de la unidad: el reintento no vuelve a reservar sus artefactos."""
        wiring = _repair_wiring(plan={_criterion("u1"): [1, 0]})

        result = await wiring.task.execute("e1")

        reserved = [
            event.payload["path"]
            for event in wiring.bus.of_type("ArtifactReserved")
            if event.payload["unit_id"] == "u1"
        ]
        assert reserved == ["src/u1.py"]
        assert result.outcomes[0].status == "entregada"
        assert wiring.contract_repo.artifact_statuses["src/u1.py"] == DELIVERED_STATUS

    async def test_an_agent_failure_is_not_retried(self) -> None:
        """Un agente que no completa la unidad no se reintenta."""
        contract = _contract(units=[_unit("u1"), _unit("u2"), _unit("u3")])
        wiring = _repair_wiring(
            contract=contract,
            agent_error=AgentRunError("el modelo no respondió"),
        )

        result = await wiring.task.execute("e1")

        assert [context.unit_id for context in wiring.runner.contexts] == ["u1", "u2", "u3"]
        assert [outcome.status for outcome in result.outcomes] == [
            "fallida",
            "fallida",
            "fallida",
        ]
        assert wiring.bus.of_type("UnitRepaired") == []
        assert wiring.bus.of_type("UnitEscalated") == []
        assert result.status == FAILED_EXECUTION_STATUS

    async def test_an_unavailable_artifact_is_not_retried(self) -> None:
        """Un artefacto que ya no está libre no se reintenta."""
        wiring = _repair_wiring()
        await wiring.contract_repo.reserve_artifact("c1", "u1", "src/u1.py")

        result = await wiring.task.execute("e1")

        assert wiring.runner.contexts == []
        assert result.outcomes[0].reason.startswith(ARTIFACT_UNAVAILABLE_REASON)
        assert wiring.bus.of_type("UnitRepaired") == []
        assert result.status == FAILED_EXECUTION_STATUS

    async def test_a_missing_dependency_is_not_retried(self) -> None:
        """Una dependencia no entregada no se reintenta."""
        wiring = _repair_wiring(agent_error=AgentRunError("el modelo no respondió"))

        result = await wiring.task.execute("e1")

        assert [context.unit_id for context in wiring.runner.contexts] == ["u1"]
        assert result.outcomes[1].reason.startswith(DEPENDENCY_BLOCKED_REASON)
        assert result.outcomes[2].reason.startswith(DEPENDENCY_BLOCKED_REASON)
        assert wiring.bus.of_type("UnitRepaired") == []
        assert result.status == FAILED_EXECUTION_STATUS

    async def test_a_delivered_unit_is_not_asked_nor_verified_again(self) -> None:
        """Se repara por unidad: lo ya entregado no se reserva, ni se pide, ni se verifica."""
        contract = _contract(
            units=[_unit("u1", delivered=True), _unit("u2", ["u1"]), _unit("u3", ["u2"])]
        )
        wiring = _repair_wiring(contract=contract, plan={_criterion("u2"): [1, 0]})

        result = await wiring.task.execute("e1")

        assert [context.unit_id for context in wiring.runner.contexts] == ["u2", "u2", "u3"]
        assert [criterion for _, criterion in wiring.verifier.calls] == [
            _criterion("u2"),
            _criterion("u2"),
            _criterion("u3"),
        ]
        assert [outcome.status for outcome in result.outcomes] == [
            "entregada",
            "entregada",
            "entregada",
        ]
        assert result.outcomes[0].attempts == []
        assert [outcome.unit_id for outcome in result.outcomes if not outcome.attempts] == ["u1"]
        assert [event.payload["unit_id"] for event in wiring.bus.of_type("UnitRepaired")] == ["u2"]
        assert result.status == COMPLETED_EXECUTION_STATUS

    async def test_the_contract_is_untouched_by_a_repaired_run(self) -> None:
        """Reparar no toca el contrato: ni las unidades ni sus interfaces."""
        contract = _contract()
        before = _snapshot(contract)
        wiring = _repair_wiring(contract=contract, plan={_criterion("u1"): [1, 1, 0]})

        await wiring.task.execute("e1")

        assert _snapshot(wiring.contract_repo.declarations) == before
        assert wiring.contract_repo.declarations.units[0].agent_id == "a-u1"

    async def test_the_contract_is_untouched_by_an_escalated_run(self) -> None:
        """Tampoco la escalada toca el contrato."""
        contract = _contract()
        before = _snapshot(contract)
        wiring = _repair_wiring(contract=contract, plan={_criterion("u1"): [1, 1, 1, 1]})

        result = await wiring.task.execute("e1")

        assert result.status == ESCALATED_EXECUTION_STATUS
        assert _snapshot(wiring.contract_repo.declarations) == before


class TestRunExecutionRelease:
    async def test_a_failed_unit_releases_its_reserved_artifacts(self) -> None:
        """Una unidad fallida no deja su artefacto colgado: vuelve a libre y se registra."""
        wiring = _wiring(agent_error=AgentRunError("el modelo no respondió"))

        result = await wiring.task.execute("e1")

        assert result.outcomes[0].status == "fallida"
        assert wiring.contract_repo.artifact_statuses["src/u1.py"] == FREE_STATUS
        assert wiring.contract_repo.unit_statuses["u1"] == PENDING_UNIT_STATUS
        assert wiring.contract_repo.handoff_log == ["u1 liberada: src/u1.py"]

    async def test_an_escalated_unit_releases_its_reserved_artifacts(self) -> None:
        """Una unidad escalada tampoco deja su artefacto colgado."""
        wiring = _repair_wiring(plan={_criterion("u1"): [1, 1, 1, 1]})

        result = await wiring.task.execute("e1")

        assert result.outcomes[0].status == "escalada"
        assert wiring.contract_repo.artifact_statuses["src/u1.py"] == FREE_STATUS
        assert wiring.contract_repo.handoff_log == ["u1 liberada: src/u1.py"]

    async def test_a_later_execution_reserves_and_delivers_the_released_artifact(self) -> None:
        """Una ejecución posterior toma el artefacto liberado y lo entrega (R17)."""
        wiring = _wiring(agent_error=AgentRunError("el modelo no respondió"))

        first = await wiring.task.execute("e1")

        assert first.status == FAILED_EXECUTION_STATUS
        assert wiring.contract_repo.artifact_statuses["src/u1.py"] == FREE_STATUS

        wiring.runner.error = None
        wiring.execution_repo.execution = _execution()
        wiring.execution_repo.persisted_status = PENDING_EXECUTION_STATUS
        second = await wiring.task.execute("e1")

        assert [outcome.status for outcome in second.outcomes] == [
            "entregada",
            "entregada",
            "entregada",
        ]
        assert wiring.contract_repo.artifact_statuses["src/u1.py"] == DELIVERED_STATUS
        assert second.status == COMPLETED_EXECUTION_STATUS

    async def test_a_complete_execution_writes_no_release_line(self) -> None:
        """Sin nada reservado al cerrar, la liberación no escribe ninguna línea."""
        wiring = _wiring()

        result = await wiring.task.execute("e1")

        assert result.status == COMPLETED_EXECUTION_STATUS
        assert wiring.contract_repo.handoff_log == [
            "u1 entregada por a-u1: src/u1.py",
            "u2 entregada por a-u2: src/u2.py",
            "u3 entregada por a-u3: src/u3.py",
        ]
        assert set(wiring.contract_repo.artifact_statuses.values()) == {DELIVERED_STATUS}

    async def test_the_artifacts_of_an_already_delivered_unit_are_untouched(self) -> None:
        """El artefacto de una unidad entregada no se libera al cerrar la ejecución."""
        contract = _contract(
            units=[_unit("u1", delivered=True), _unit("u2", ["u1"]), _unit("u3", ["u2"])]
        )
        wiring = _wiring(contract=contract, agent_error=AgentRunError("el modelo no respondió"))

        await wiring.task.execute("e1")

        assert wiring.contract_repo.artifact_statuses["src/u1.py"] == DELIVERED_STATUS
        assert wiring.contract_repo.unit_statuses["u1"] == DELIVERED_UNIT_STATUS
        assert wiring.contract_repo.handoff_log == ["u2 liberada: src/u2.py"]

    async def test_the_release_does_not_add_a_commit(self) -> None:
        """La liberación viaja en el commit del cierre: el número de commits no cambia."""
        wiring = _wiring(agent_error=AgentRunError("el modelo no respondió"))

        await wiring.task.execute("e1")

        assert wiring.journal.count("commit") == 5

    async def test_the_release_is_persisted_before_the_finish_event(self) -> None:
        """Al publicar ExecutionFinished, la liberación ya está persistida (R18)."""
        wiring = _wiring(
            agent_error=AgentRunError("el modelo no respondió"),
            bus_factory=SnapshottingEventBus,
        )
        bus = wiring.bus
        assert isinstance(bus, SnapshottingEventBus)

        await wiring.task.execute("e1")

        assert len(bus.of_type("ExecutionFinished")) == 1
        assert bus.handoff_at_finish == ["u1 liberada: src/u1.py"]
        assert bus.artifacts_at_finish is not None
        assert bus.artifacts_at_finish["src/u1.py"] == FREE_STATUS


class TestRunExecutionAgentFailureReason:
    async def test_the_reason_carries_the_adapter_message_and_is_never_empty(
        self,
        tmp_path: Path,
    ) -> None:
        """Un timeout sin mensaje llega a la unidad con el tipo de la excepción (R10, R13)."""

        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("")

        runner = LlmAgentRunner(
            base_url="https://api.test/v1",
            api_key="clave-de-prueba",
            model="modelo-de-prueba",
            workspace_root=str(tmp_path),
            client=httpx.AsyncClient(
                transport=httpx.MockTransport(handler),
                base_url="https://api.test/v1",
            ),
        )
        wiring = _wiring(agent_runner=runner)

        result = await wiring.task.execute("e1")

        reason = result.outcomes[0].reason
        assert result.outcomes[0].status == "fallida"
        assert reason == f"{AGENT_FAILED_REASON}: ReadTimeout"
        assert reason.removeprefix(f"{AGENT_FAILED_REASON}: ").strip() == "ReadTimeout"

    async def test_the_reason_keeps_the_message_when_there_is_one(self, tmp_path: Path) -> None:
        """Un fallo con mensaje llega a la unidad con ese mensaje (R12, R13)."""

        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("sin red")

        runner = LlmAgentRunner(
            base_url="https://api.test/v1",
            api_key="clave-de-prueba",
            model="modelo-de-prueba",
            workspace_root=str(tmp_path),
            client=httpx.AsyncClient(
                transport=httpx.MockTransport(handler),
                base_url="https://api.test/v1",
            ),
        )
        wiring = _wiring(agent_runner=runner)

        result = await wiring.task.execute("e1")

        assert result.outcomes[0].reason == f"{AGENT_FAILED_REASON}: sin red"


class TestRunExecutionUsage:
    async def test_a_roomy_execution_delivers_every_unit_and_accumulates_the_usage(self) -> None:
        """Sin techo que estorbe, el plan se entrega y el gasto es la suma de los intentos."""
        usage = TokenUsage(input_tokens=100, output_tokens=50)
        wiring = _wiring(usage=usage)

        result = await wiring.task.execute("e1")

        assert result.status == COMPLETED_EXECUTION_STATUS
        assert [outcome.status for outcome in result.outcomes] == [
            "entregada",
            "entregada",
            "entregada",
        ]
        assert [context.unit_id for context in wiring.runner.contexts] == ["u1", "u2", "u3"]
        assert wiring.bus.of_type("UnitEscalated") == []
        assert wiring.execution_repo.execution.tokens_spent == TokenUsage(300, 150)
        assert result.tokens.total == 450
        assert [
            attempt.usage.total for outcome in result.outcomes for attempt in outcome.attempts
        ] == [150, 150, 150]

    async def test_the_original_attempt_and_the_retry_each_record_their_usage(self) -> None:
        """El intento original y el reintento registran cada uno su uso, y el gasto se acumula."""
        usage = TokenUsage(input_tokens=100, output_tokens=50)
        wiring = _repair_wiring(plan={_criterion("u1"): [1, 0]}, usage=usage)

        result = await wiring.task.execute("e1")

        first = result.outcomes[0]
        assert [attempt.level for attempt in first.attempts] == ["original", "n1"]
        assert [attempt.usage.total for attempt in first.attempts] == [150, 150]
        assert first.tokens.total == 300
        assert wiring.execution_repo.execution.tokens_spent == TokenUsage(400, 200)
        assert result.tokens.total == 600

    async def test_the_accumulator_is_persisted_after_every_attempt(self) -> None:
        """El acumulador se persiste tras cada intento: una escritura por llamada al agente."""
        usage = TokenUsage(input_tokens=100, output_tokens=50)
        wiring = _repair_wiring(plan={_criterion("u1"): [1, 0]}, usage=usage)

        await wiring.task.execute("e1")

        assert wiring.execution_repo.usage_updates == [
            TokenUsage(100, 50),
            TokenUsage(200, 100),
            TokenUsage(300, 150),
            TokenUsage(400, 200),
        ]

    async def test_a_failed_agent_records_no_usage(self) -> None:
        """Un fallo del agente no informa uso: su intento queda con uso cero."""
        wiring = _wiring(
            agent_error=AgentRunError("el modelo no respondió"),
            usage=TokenUsage(input_tokens=100, output_tokens=50),
        )

        result = await wiring.task.execute("e1")

        assert wiring.execution_repo.usage_updates == []
        assert wiring.execution_repo.execution.tokens_spent == TokenUsage.zero()
        assert [outcome.status for outcome in result.outcomes] == [
            "fallida",
            "fallida",
            "fallida",
        ]
        assert [
            attempt.usage.total for outcome in result.outcomes for attempt in outcome.attempts
        ] == [0]


class TestRunExecutionTokenBudget:
    async def test_the_ceiling_escalates_the_unit_in_course_and_stops_the_plan(self) -> None:
        """Al agotarse el techo: la unidad en curso escala con ese motivo y nada más se ejecuta."""
        usage = TokenUsage(input_tokens=100, output_tokens=50)
        wiring = _repair_wiring(
            plan={_criterion("u1"): [1, 1, 1, 1]},
            usage=usage,
            max_tokens=150,
        )

        result = await wiring.task.execute("e1")

        assert [context.unit_id for context in wiring.runner.contexts] == ["u1"]
        assert len(wiring.verifier.calls) == 1
        outcome = result.outcomes[0]
        assert outcome.status == "escalada"
        assert outcome.reason == TOKEN_BUDGET_EXHAUSTED_REASON
        assert outcome.reason != GLOBAL_BUDGET_EXHAUSTED_REASON
        assert outcome.reason != BUDGET_EXHAUSTED_REASON
        assert [attempt.level for attempt in outcome.attempts] == ["original"]
        assert outcome.attempts[0].usage.total == 150
        assert outcome.criterion_log == "1 failed"
        assert [event.payload["reason"] for event in wiring.bus.of_type("UnitEscalated")] == [
            TOKEN_BUDGET_EXHAUSTED_REASON
        ]
        assert [outcome.unit_id for outcome in result.outcomes] == ["u1"]
        assert result.status == ESCALATED_EXECUTION_STATUS
        assert wiring.execution_repo.persisted_status == ESCALATED_EXECUTION_STATUS
        assert wiring.bus.of_type("UnitRepaired") == []

    async def test_the_ceiling_is_measured_on_the_execution_not_on_the_unit(self) -> None:
        """Con el techo agotado por la unidad anterior, la siguiente escala sin llamar al agente."""
        usage = TokenUsage(input_tokens=100, output_tokens=50)
        wiring = _repair_wiring(usage=usage, max_tokens=150)

        result = await wiring.task.execute("e1")

        assert [context.unit_id for context in wiring.runner.contexts] == ["u1"]
        assert [outcome.unit_id for outcome in result.outcomes] == ["u1", "u2"]
        assert result.outcomes[0].status == "entregada"
        second = result.outcomes[1]
        assert second.status == "escalada"
        assert second.reason == TOKEN_BUDGET_EXHAUSTED_REASON
        assert second.attempts == []
        assert second.tokens.total == 0
        assert result.status == ESCALATED_EXECUTION_STATUS
        assert wiring.execution_repo.execution.tokens_spent == TokenUsage(100, 50)

    async def test_a_unit_whose_criterion_passes_is_delivered_though_the_ceiling_is_spent(
        self,
    ) -> None:
        """Una unidad que pasa se entrega aunque el techo ya esté agotado: no se tira trabajo bueno."""
        usage = TokenUsage(input_tokens=100, output_tokens=50)
        wiring = _repair_wiring(plan={_criterion("u1"): [0]}, usage=usage, max_tokens=150)

        result = await wiring.task.execute("e1")

        first = result.outcomes[0]
        assert first.status == "entregada"
        assert first.tokens.total == 150
        assert first.attempts[0].passed is True
        assert wiring.contract_repo.unit_statuses["u1"] == DELIVERED_UNIT_STATUS
        assert [context.unit_id for context in wiring.runner.contexts] == ["u1"]

    async def test_the_ceiling_does_not_stop_a_roomy_execution(self) -> None:
        """Con un techo holgado la unidad se repara con las mismas reglas que sin techo."""
        usage = TokenUsage(input_tokens=100, output_tokens=50)
        wiring = _repair_wiring(plan={_criterion("u1"): [1, 0]}, usage=usage, max_tokens=100000)

        result = await wiring.task.execute("e1")

        assert [attempt.level for attempt in result.outcomes[0].attempts] == ["original", "n1"]
        assert result.outcomes[0].status == "entregada"
        assert result.status == COMPLETED_EXECUTION_STATUS

    async def test_the_ceiling_is_not_checked_when_it_is_zero(self) -> None:
        """Un techo de 0 significa sin techo: el gasto puede crecer sin cortar nada."""
        usage = TokenUsage(input_tokens=100000, output_tokens=100000)
        wiring = _repair_wiring(usage=usage, max_tokens=0)

        result = await wiring.task.execute("e1")

        assert result.status == COMPLETED_EXECUTION_STATUS
        assert [context.unit_id for context in wiring.runner.contexts] == ["u1", "u2", "u3"]
        assert wiring.bus.of_type("UnitEscalated") == []


class TestRunExecutionCriterionNotAllowed:
    async def test_a_criterion_outside_the_white_list_fails_the_unit_without_verifying(
        self,
    ) -> None:
        """Un criterio fuera de la lista blanca deja la unidad fallida y no llama al verificador."""
        contract = _contract(
            units=[
                _unit("u1", criterion=UNSAFE_CRITERION),
                _unit("u2", ["u1"]),
                _unit("u3", ["u2"]),
            ]
        )
        wiring = _wiring(contract=contract)

        result = await wiring.task.execute("e1")

        first = result.outcomes[0]
        assert first.status == "fallida"
        assert first.reason
        assert first.reason.strip()
        assert UNSAFE_CRITERION in first.reason
        assert wiring.verifier.calls == []
        assert first.attempts == []

    async def test_a_rejected_criterion_costs_nothing_and_publishes_nothing(self) -> None:
        """Un criterio rechazado no pide al agente, no reserva, no publica y no escala."""
        contract = _contract(
            units=[
                _unit("u1", criterion=UNSAFE_CRITERION),
                _unit("u2", ["u1"]),
                _unit("u3", ["u2"]),
            ]
        )
        wiring = _wiring(contract=contract)

        result = await wiring.task.execute("e1")

        assert [context.unit_id for context in wiring.runner.contexts] == []
        assert wiring.contract_repo.artifact_statuses["src/u1.py"] == FREE_STATUS
        assert wiring.bus.of_type("CriterionFailed") == []
        assert wiring.bus.of_type("UnitRepaired") == []
        assert wiring.bus.of_type("UnitEscalated") == []
        assert result.outcomes[0].status == "fallida"

    async def test_the_plan_keeps_going_after_a_rejected_criterion(self) -> None:
        """Con u1 rechazada, las siguientes del plan se piden, se verifican y se entregan."""
        contract = _contract(
            units=[_unit("u1", criterion=UNSAFE_CRITERION), _unit("u2"), _unit("u3")]
        )
        wiring = _wiring(contract=contract)

        result = await wiring.task.execute("e1")

        assert result.outcomes[0].status == "fallida"
        assert [context.unit_id for context in wiring.runner.contexts] == ["u2", "u3"]
        assert [criterion for _, criterion in wiring.verifier.calls] == [
            _criterion("u2"),
            _criterion("u3"),
        ]
        assert [outcome.status for outcome in result.outcomes] == [
            "fallida",
            "entregada",
            "entregada",
        ]
        assert len(result.outcomes) == 3
        assert result.status == FAILED_EXECUTION_STATUS


class TestRunExecutionCriterionDefaultWhiteList:
    async def test_the_default_white_list_lets_the_existing_contracts_through(self) -> None:
        """Sin pasar lista blanca, los criterios `python -c` llegan al verificador."""
        wiring = _wiring()

        result = await wiring.task.execute("e1")

        assert [criterion for _, criterion in wiring.verifier.calls] == [
            _criterion("u1"),
            _criterion("u2"),
            _criterion("u3"),
        ]
        assert [outcome.status for outcome in result.outcomes] == [
            "entregada",
            "entregada",
            "entregada",
        ]

    async def test_the_default_white_list_rejects_a_naked_command(self) -> None:
        """Sin pasar lista blanca, un comando desnudo peligroso no llega al verificador."""
        contract = _contract(units=[_unit("u1", criterion=UNSAFE_CRITERION)], interfaces=[])
        wiring = _wiring(contract=contract, execution=_execution(unit_ids=["u1"]))

        result = await wiring.task.execute("e1")

        assert wiring.verifier.calls == []
        assert result.outcomes[0].status == "fallida"


class TestRunExecutionUsageOnFailure:
    async def test_a_rejected_write_still_records_the_known_usage(self) -> None:
        """Un turno rechazado por una ruta ajena suma su uso conocido al gasto (C1, C3, C5)."""
        usage = TokenUsage(input_tokens=100, output_tokens=50)
        contract = _contract(units=[_unit("u1")], interfaces=[])
        wiring = _wiring(
            contract=contract,
            execution=_execution(unit_ids=["u1"]),
            agent_error=AgentRunError("la unidad u1 no posee el artefacto src/u9.py"),
            error_usage=usage,
        )

        result = await wiring.task.execute("e1")

        outcome = result.outcomes[0]
        assert outcome.status == "fallida"
        assert "src/u9.py" in outcome.reason
        assert outcome.attempts[0].usage.total == 150
        assert wiring.execution_repo.usage_updates == [usage]
        assert wiring.execution_repo.execution.tokens_spent == usage
        assert result.tokens.total == 150

    async def test_an_unparseable_response_still_records_the_known_usage(self) -> None:
        """Un turno cuya respuesta no se puede parsear suma su uso conocido al gasto (C2)."""
        usage = TokenUsage(input_tokens=80, output_tokens=20)
        contract = _contract(units=[_unit("u1")], interfaces=[])
        wiring = _wiring(
            contract=contract,
            execution=_execution(unit_ids=["u1"]),
            agent_error=AgentRunError("respuesta inválida del agente: Extra data"),
            error_usage=usage,
        )

        result = await wiring.task.execute("e1")

        outcome = result.outcomes[0]
        assert outcome.status == "fallida"
        assert outcome.attempts[0].usage.total == 100
        assert wiring.execution_repo.execution.tokens_spent == usage

    async def test_the_spent_is_the_sum_of_the_known_usages_of_a_failed_run(self) -> None:
        """El gasto de la ejecución es la suma de los usos conocidos de los turnos pagados (C5)."""
        usage = TokenUsage(input_tokens=100, output_tokens=50)
        contract = _contract(units=[_unit("u1"), _unit("u2")], interfaces=[])
        wiring = _wiring(
            contract=contract,
            execution=_execution(unit_ids=["u1", "u2"]),
            agent_error=AgentRunError("el modelo no respondió"),
            error_usage=usage,
        )

        result = await wiring.task.execute("e1")

        assert [outcome.status for outcome in result.outcomes] == ["fallida", "fallida"]
        assert [outcome.attempts[0].usage.total for outcome in result.outcomes] == [150, 150]
        assert wiring.execution_repo.execution.tokens_spent == TokenUsage(200, 100)
        assert result.tokens.total == 300

    async def test_the_ceiling_counts_the_usage_of_a_failed_unit(self) -> None:
        """El techo se mide contra el gasto completo: el uso de un fallo también lo agota (C6)."""
        usage = TokenUsage(input_tokens=100, output_tokens=50)
        contract = _contract(units=[_unit("u1"), _unit("u2")], interfaces=[])
        wiring = _wiring(
            contract=contract,
            execution=_execution(unit_ids=["u1", "u2"]),
            agent_error=AgentRunError("el modelo no respondió"),
            error_usage=usage,
            max_tokens=150,
        )

        result = await wiring.task.execute("e1")

        assert result.outcomes[0].status == "fallida"
        assert result.outcomes[1].status == "escalada"
        assert result.outcomes[1].reason == TOKEN_BUDGET_EXHAUSTED_REASON
        assert [context.unit_id for context in wiring.runner.contexts] == ["u1"]
        assert wiring.execution_repo.execution.tokens_spent == usage

    async def test_an_escalated_unit_records_the_usage_of_its_attempts(self) -> None:
        """Una unidad que escala por presupuesto suma el uso de todos sus intentos (C3)."""
        usage = TokenUsage(input_tokens=100, output_tokens=50)
        wiring = _repair_wiring(plan={_criterion("u1"): [1, 1, 1, 1]}, usage=usage)

        result = await wiring.task.execute("e1")

        outcome = result.outcomes[0]
        assert outcome.status == "escalada"
        assert [attempt.usage.total for attempt in outcome.attempts] == [150, 150, 150]
        assert outcome.tokens.total == 450
        assert wiring.execution_repo.execution.tokens_spent == TokenUsage(300, 150)
        assert result.tokens.total == 450

    async def test_an_interface_broken_unit_records_the_usage_of_its_attempt(self) -> None:
        """Una unidad que escala por una interfaz rota suma el uso de su intento (C3)."""
        usage = TokenUsage(input_tokens=100, output_tokens=50)
        wiring = _repair_wiring(plan={_criterion("u1"): [2]}, usage=usage)

        result = await wiring.task.execute("e1")

        outcome = result.outcomes[0]
        assert outcome.status == "escalada"
        assert outcome.reason == INTERFACE_BROKEN_REASON
        assert outcome.attempts[0].usage.total == 150
        assert wiring.execution_repo.execution.tokens_spent == usage
        assert result.tokens.total == 150

    async def test_an_unknown_usage_records_nothing(self) -> None:
        """Sin uso que leer, el fallo no inventa ninguna cifra: el gasto queda como estaba (C4)."""
        contract = _contract(units=[_unit("u1")], interfaces=[])
        wiring = _wiring(
            contract=contract,
            execution=_execution(unit_ids=["u1"]),
            agent_error=AgentRunError("el modelo no respondió"),
        )

        result = await wiring.task.execute("e1")

        assert result.outcomes[0].status == "fallida"
        assert result.outcomes[0].attempts[0].usage.total == 0
        assert wiring.execution_repo.usage_updates == []
        assert wiring.execution_repo.execution.tokens_spent == TokenUsage.zero()

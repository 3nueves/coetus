"""Tarea de fondo que recorre el plan de una ejecución y entrega sus unidades."""
from collections.abc import Awaitable, Callable, Sequence
from datetime import datetime, timezone

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.execution.application.commands.deliver_unit import DeliverUnit
from coetus.execution.application.commands.reserve_artifact import ReserveArtifact
from coetus.execution.application.dtos.criterion_result_dto import CriterionResultDTO
from coetus.execution.application.dtos.execution_dto import ExecutionDTO
from coetus.execution.application.interfaces.agent_catalog import AgentCatalog
from coetus.execution.application.interfaces.agent_runner import AgentRunner
from coetus.execution.application.interfaces.contract_repository import ContractRepository
from coetus.execution.application.interfaces.criterion_verifier import CriterionVerifier
from coetus.execution.application.interfaces.execution_repository import ExecutionRepository
from coetus.execution.application.interfaces.task_reader import TaskReader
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
    UnitOutcome,
)
from coetus.execution.domain.events.criterion_failed import CriterionFailed
from coetus.execution.domain.events.execution_finished import ExecutionFinished
from coetus.execution.domain.events.unit_escalated import UnitEscalated
from coetus.execution.domain.events.unit_repaired import UnitRepaired
from coetus.execution.domain.exceptions.contract import ContractNotFoundError
from coetus.execution.domain.exceptions.execution import ExecutionNotFoundError
from coetus.execution.domain.services.agent_context_builder import build_agent_context
from coetus.execution.domain.services.criterion_policy import (
    DEFAULT_ALLOWED_COMMANDS,
    check_criterion,
)
from coetus.execution.domain.services.repair import (
    budget_exhausted,
    is_interface_failure,
    next_best_agent,
    next_level,
    recompose_unit,
    unit_level,
)
from coetus.execution.domain.services.token_budget import token_budget_exhausted
from coetus.execution.domain.value_objects.outcome_status import (
    DELIVERED_OUTCOME_STATUS,
    ESCALATED_OUTCOME_STATUS,
    FAILED_OUTCOME_STATUS,
)
from coetus.execution.domain.value_objects.unit_attempt import (
    CHANGE_AGENT,
    ORIGINAL_ATTEMPT,
    RECOMPOSE_UNIT,
    RETRY_WITH_CONTEXT,
    UnitAttempt,
)
from coetus.execution.domain.value_objects.unit_status import DELIVERED_UNIT_STATUS
from coetus.shared.application.interfaces.event_bus import EventBus
from coetus.shared.domain.exceptions import DomainException
from coetus.shared.domain.token_usage import TokenUsage
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.domain.exceptions.team import UncoveredHardArchetypeError

DEFAULT_REPAIR_BUDGET = 2
DEFAULT_REPAIR_GLOBAL_BUDGET = 6
DEFAULT_MAX_TOKENS = 0


class RunExecution:
    """Recorre el plan, reserva, pide al agente, verifica el criterio y entrega."""

    def __init__(
        self,
        contract_repository: ContractRepository | None = None,
        execution_repository: ExecutionRepository | None = None,
        reserve_artifact: ReserveArtifact | None = None,
        deliver_unit: DeliverUnit | None = None,
        agent_runner: AgentRunner | None = None,
        criterion_verifier: CriterionVerifier | None = None,
        event_bus: EventBus | None = None,
        commit_fn: Callable[[], Awaitable[None]] | None = None,
        task_reader: TaskReader | None = None,
        agent_catalog: AgentCatalog | None = None,
        repair_budget: int = DEFAULT_REPAIR_BUDGET,
        repair_global_budget: int = DEFAULT_REPAIR_GLOBAL_BUDGET,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        allowed_commands: Sequence[str] = DEFAULT_ALLOWED_COMMANDS,
    ) -> None:
        self._contract_repo = contract_repository
        self._execution_repo = execution_repository
        self._reserve = reserve_artifact
        self._deliver_unit = deliver_unit
        self._agent_runner = agent_runner
        self._criterion_verifier = criterion_verifier
        self._event_bus = event_bus
        self._commit_fn = commit_fn
        self._task_reader = task_reader
        self._agent_catalog = agent_catalog
        self._repair_budget = repair_budget
        self._repair_global_budget = repair_global_budget
        self._max_tokens = max_tokens
        self._allowed_commands = tuple(allowed_commands)
        self._global_retries = 0

    async def execute(self, execution_id: str) -> ExecutionDTO:
        """Ejecuta las unidades del plan en orden y cierra la ejecución."""
        execution = await self._execution_repo.find_by_id(execution_id)
        if execution is None:
            raise ExecutionNotFoundError(execution_id)
        contract = await self._contract_repo.find_by_id(execution.contract_id)
        if contract is None:
            raise ContractNotFoundError(execution.contract_id)
        started = await self._execution_repo.mark_running(
            execution.id,
            datetime.now(timezone.utc),
        )
        if not started:
            return ExecutionDTO.from_entity(execution)
        self._global_retries = 0
        execution.start()
        await self._commit()
        try:
            for position, unit_id in enumerate(execution.unit_ids):
                outcome = await self._run_unit(execution, contract, unit_id)
                execution.record_outcome(outcome)
                await self._execution_repo.record_outcome(execution.id, outcome, position)
                await self._commit()
                if outcome.status.value == ESCALATED_OUTCOME_STATUS:
                    break
        finally:
            status = execution.finish()
            await self._execution_repo.finish(execution.id, status.value, execution.finished_at)
            await self._contract_repo.release_reserved_artifacts(contract.id)
            await self._commit()
            await self._publish_execution_finished(execution)
        return ExecutionDTO.from_entity(execution)

    async def _run_unit(
        self,
        execution: Execution,
        contract: Contract,
        unit_id: str,
    ) -> UnitOutcome:
        """Ejecuta una unidad y devuelve siempre su resultado, sin propagar excepciones."""
        unit = contract.find_unit(unit_id)
        if unit.status.value == DELIVERED_UNIT_STATUS:
            return UnitOutcome.delivered(unit_id)
        decision = check_criterion(unit.criterion, self._allowed_commands)
        if not decision.allowed:
            return UnitOutcome.failed(unit_id, decision.reason)
        missing = [
            dependency_id
            for dependency_id in unit.depends_on
            if dependency_id not in self._delivered_unit_ids(execution, contract)
        ]
        if missing:
            return UnitOutcome.failed(
                unit_id,
                f"{DEPENDENCY_BLOCKED_REASON}: {', '.join(missing)}",
            )
        try:
            for path in unit.artifact_paths():
                await self._reserve.execute(contract.id, unit.id, path)
        except DomainException as exc:
            return UnitOutcome.failed(unit_id, f"{ARTIFACT_UNAVAILABLE_REASON}: {exc}")
        return await self._run_with_repair(execution, contract, unit)

    async def _run_with_repair(
        self,
        execution: Execution,
        contract: Contract,
        unit: Unit,
    ) -> UnitOutcome:
        """Intenta la unidad y la repara por niveles hasta el presupuesto o la escalada."""
        attempts: list[UnitAttempt] = []
        agent_id = unit.agent_id
        level = ORIGINAL_ATTEMPT
        previous_error: str | None = None
        if token_budget_exhausted(execution.tokens_spent, self._max_tokens):
            return await self._escalate(
                execution,
                contract,
                unit,
                TOKEN_BUDGET_EXHAUSTED_REASON,
                "",
                attempts,
            )
        while True:
            try:
                context = build_agent_context(
                    unit,
                    contract.interfaces,
                    agent_id=agent_id,
                    previous_error=previous_error,
                )
                run_result = await self._agent_runner.run(context, execution.workspace.value)
            except Exception as exc:
                reason = f"{AGENT_FAILED_REASON}: {exc}"
                usage = self._known_usage(exc)
                if usage is not None:
                    await self._record_usage(execution, usage)
                attempts.append(
                    UnitAttempt(
                        level=level,
                        agent_id=agent_id,
                        passed=False,
                        reason=reason,
                        criterion_log="",
                        usage=usage if usage is not None else TokenUsage.zero(),
                    )
                )
                return UnitOutcome.failed(unit.id, reason, "", attempts)
            usage = run_result.usage
            await self._record_usage(execution, usage)
            result = await self._criterion_verifier.verify(
                execution.workspace.value,
                unit.criterion,
            )
            attempts.append(
                UnitAttempt(
                    level=level,
                    agent_id=agent_id,
                    passed=result.passed,
                    reason=None if result.passed else CRITERION_FAILED_REASON,
                    criterion_log=result.log,
                    usage=usage,
                )
            )
            if result.passed:
                return await self._deliver(execution, contract, unit, result, attempts)
            await self._publish_criterion_failed(execution, unit, result)
            if is_interface_failure(result.exit_code):
                return await self._escalate(
                    execution,
                    contract,
                    unit,
                    INTERFACE_BROKEN_REASON,
                    result.log,
                    attempts,
                )
            if token_budget_exhausted(execution.tokens_spent, self._max_tokens):
                return await self._escalate(
                    execution,
                    contract,
                    unit,
                    TOKEN_BUDGET_EXHAUSTED_REASON,
                    result.log,
                    attempts,
                )
            if self._global_retries >= self._repair_global_budget:
                return await self._escalate(
                    execution,
                    contract,
                    unit,
                    GLOBAL_BUDGET_EXHAUSTED_REASON,
                    result.log,
                    attempts,
                )
            if budget_exhausted(attempts, self._repair_budget):
                return await self._escalate(
                    execution,
                    contract,
                    unit,
                    BUDGET_EXHAUSTED_REASON,
                    result.log,
                    attempts,
                )
            decision = await self._next_repair(execution, contract, unit, attempts, agent_id)
            if decision is None:
                return await self._escalate(
                    execution,
                    contract,
                    unit,
                    REPAIR_UNAVAILABLE_REASON,
                    result.log,
                    attempts,
                )
            if isinstance(decision, str):
                return await self._escalate(
                    execution,
                    contract,
                    unit,
                    decision,
                    result.log,
                    attempts,
                )
            level, agent_id, previous_error = decision
            self._global_retries += 1
            await self._publish_unit_repaired(execution, unit, level, agent_id)

    async def _record_usage(self, execution: Execution, usage: TokenUsage) -> None:
        """Suma el uso del intento al gasto de la ejecución y lo persiste."""
        execution.record_usage(usage)
        await self._execution_repo.record_usage(execution.id, execution.tokens_spent)
        await self._commit()

    @staticmethod
    def _known_usage(error: BaseException) -> TokenUsage | None:
        """Uso que el puerto pudo conocer antes de fallar, o None si el error no lo trae."""
        usage = getattr(error, "usage", None)
        return usage if isinstance(usage, TokenUsage) else None

    async def _next_repair(
        self,
        execution: Execution,
        contract: Contract,
        unit: Unit,
        attempts: list[UnitAttempt],
        current_agent_id: str,
    ) -> tuple[str, str, str | None] | str | None:
        """Decide el siguiente intento: N1 con el mismo agente, N2 con otro, N3 recomponiendo.

        Devuelve `None` si no se puede calcular el siguiente candidato (R26) y el motivo de la
        escalada si la recomposición no cubre el nivel requerido (R11).
        """
        previous_error = attempts[-1].criterion_log
        if next_level(attempts) == RETRY_WITH_CONTEXT:
            return (RETRY_WITH_CONTEXT, current_agent_id, previous_error)
        required = await self._required_profile(contract)
        profile = await self._agent_profile(current_agent_id)
        if required is None or profile is None:
            return None
        level = unit_level(required, profile)
        tried = {attempt.agent_id for attempt in attempts}
        candidate = next_best_agent(
            required,
            level,
            await self._team_agents(contract),
            tried,
        )
        if candidate is not None:
            return (CHANGE_AGENT, candidate.id, previous_error)
        try:
            recomposed = recompose_unit(required, level, await self._catalog_agents())
        except UncoveredHardArchetypeError:
            return UNCOVERED_LEVEL_REASON
        if recomposed is None:
            return UNCOVERED_LEVEL_REASON
        return (RECOMPOSE_UNIT, recomposed.id, previous_error)

    async def _deliver(
        self,
        execution: Execution,
        contract: Contract,
        unit: Unit,
        result: CriterionResultDTO,
        attempts: list[UnitAttempt],
    ) -> UnitOutcome:
        """Entrega la unidad y devuelve su resultado con los intentos realizados."""
        try:
            await self._deliver_unit.execute(contract.id, unit.id)
        except DomainException as exc:
            return UnitOutcome.failed(
                unit.id,
                f"{ARTIFACT_UNAVAILABLE_REASON}: {exc}",
                result.log,
                attempts,
            )
        return UnitOutcome.delivered(unit.id, result.log, attempts)

    async def _escalate(
        self,
        execution: Execution,
        contract: Contract,
        unit: Unit,
        reason: str,
        criterion_log: str,
        attempts: list[UnitAttempt],
    ) -> UnitOutcome:
        """Escala la unidad al humano con su motivo y publica UnitEscalated."""
        outcome = UnitOutcome.escalated(unit.id, reason, criterion_log, attempts)
        await self._publish_unit_escalated(execution, unit, reason)
        return outcome

    async def _required_profile(self, contract: Contract) -> RequiredProfile | None:
        """Perfil requerido de la tarea del contrato, o None si no se puede leer."""
        if self._task_reader is None:
            return None
        task = await self._task_reader.find_task(contract.task_id)
        if task is None:
            return None
        return task.required_profile

    async def _agent_profile(self, agent_id: str) -> AgentProfile | None:
        """Perfil del agente en el catálogo, o None si no está o no hay catálogo."""
        if self._agent_catalog is None:
            return None
        agent = await self._agent_catalog.find_by_id(agent_id)
        if agent is None:
            return None
        return agent.profile

    async def _team_agents(self, contract: Contract) -> list[Agent]:
        """Los agentes del equipo del contrato que están en el catálogo."""
        if self._agent_catalog is None:
            return []
        agents: list[Agent] = []
        for member_id in contract.member_ids:
            agent = await self._agent_catalog.find_by_id(member_id)
            if agent is not None:
                agents.append(agent)
        return agents

    async def _catalog_agents(self) -> list[Agent]:
        """Todos los agentes del catálogo, o ninguno si no hay catálogo."""
        if self._agent_catalog is None:
            return []
        return await self._agent_catalog.list_agents()

    def _delivered_unit_ids(self, execution: Execution, contract: Contract) -> set[str]:
        """Unidades entregadas en esta ejecución más las ya entregadas en el contrato."""
        delivered = {
            outcome.unit_id
            for outcome in execution.outcomes
            if outcome.status.value == DELIVERED_OUTCOME_STATUS
        }
        delivered.update(
            unit.id
            for unit in contract.units
            if unit.status.value == DELIVERED_UNIT_STATUS
        )
        return delivered

    async def _commit(self) -> None:
        """Confirma la transacción si el composition root inyectó un commit."""
        if self._commit_fn is not None:
            await self._commit_fn()

    async def _publish_criterion_failed(
        self,
        execution: Execution,
        unit: Unit,
        result: CriterionResultDTO,
    ) -> None:
        """Publica el criterio fallido de una unidad."""
        if self._event_bus is None:
            return
        await self._event_bus.publish(
            CriterionFailed.for_unit(
                execution_id=execution.id,
                contract_id=execution.contract_id,
                unit_id=unit.id,
                reason=CRITERION_FAILED_REASON,
                criterion_log=result.log,
            )
        )

    async def _publish_unit_repaired(
        self,
        execution: Execution,
        unit: Unit,
        level: str,
        agent_id: str,
    ) -> None:
        """Publica la reparación de una unidad con el nivel y el agente efectivo."""
        if self._event_bus is None:
            return
        await self._event_bus.publish(
            UnitRepaired.for_unit(
                execution_id=execution.id,
                contract_id=execution.contract_id,
                unit_id=unit.id,
                level=level,
                agent_id=agent_id,
            )
        )

    async def _publish_unit_escalated(
        self,
        execution: Execution,
        unit: Unit,
        reason: str,
    ) -> None:
        """Publica la escalada de una unidad con su motivo."""
        if self._event_bus is None:
            return
        await self._event_bus.publish(
            UnitEscalated.for_unit(
                execution_id=execution.id,
                contract_id=execution.contract_id,
                unit_id=unit.id,
                reason=reason,
            )
        )

    async def _publish_execution_finished(self, execution: Execution) -> None:
        """Publica el cierre de la ejecución con su recuento de unidades."""
        if self._event_bus is None:
            return
        delivered = sum(
            1
            for outcome in execution.outcomes
            if outcome.status.value == DELIVERED_OUTCOME_STATUS
        )
        failed = sum(
            1 for outcome in execution.outcomes if outcome.status.value == FAILED_OUTCOME_STATUS
        )
        await self._event_bus.publish(
            ExecutionFinished.for_execution(
                execution_id=execution.id,
                contract_id=execution.contract_id,
                status=execution.status.value,
                delivered=delivered,
                failed=failed,
            )
        )

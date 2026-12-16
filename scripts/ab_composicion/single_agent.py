"""El modo (a): un solo agente, sin contrato, y su bucle de intentos.

El agente recibe la tarea entera, todos sus ficheros y ninguna interfaz declarada. La política
de reparación es la del producto hasta donde un solo agente puede llegar: original → N1 con el
log del criterio; donde el producto cambiaría de agente, el modo se para y lo dice.
"""
import time
from collections.abc import Callable, Sequence

from coetus.agents.domain.entities.agent import Agent
from coetus.execution.application.interfaces.agent_runner import AgentRunner
from coetus.execution.application.interfaces.criterion_verifier import CriterionVerifier
from coetus.execution.domain.entities.unit_outcome import (
    AGENT_FAILED_REASON,
    BUDGET_EXHAUSTED_REASON,
    CRITERION_FAILED_REASON,
)
from coetus.execution.domain.services.repair import budget_exhausted, next_level, retries_used
from coetus.execution.domain.services.token_budget import estimated_cost
from coetus.execution.domain.value_objects.agent_context import AgentContext
from coetus.execution.domain.value_objects.unit_attempt import (
    ORIGINAL_ATTEMPT,
    RETRY_WITH_CONTEXT,
    UnitAttempt,
)
from coetus.shared.domain.token_usage import TokenUsage
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.domain.services.composition import compose_team
from scripts.ab_composicion.fixtures import (
    MissingLevelError,
    TaskFixture,
    with_path_rule,
)
from scripts.ab_composicion.measurement import (
    SINGLE_AGENT_MODE,
    ArmMeasurement,
    CriterionMeasurement,
    RunMeasurement,
    failing_log,
    judge,
)

NO_SECOND_AGENT_REASON = "el modo de un solo agente no tiene un segundo agente a quien cambiar"
HARD_LEVEL = "hard"


async def run_single_agent(
    task: TaskFixture,
    agent: Agent,
    runner: AgentRunner,
    verifier: CriterionVerifier,
    workspace_root: str,
    workspace: str,
    repair_budget: int,
    price_per_million_tokens: float = 0.0,
    timer: Callable[[], float] = time.monotonic,
) -> ArmMeasurement:
    """Ejecuta la tarea con un solo agente y devuelve la medida de sus intentos."""
    started = timer()
    attempts: list[UnitAttempt] = []
    criteria: list[CriterionMeasurement] = []
    files: list[str] = []
    usage = TokenUsage.zero()
    level = ORIGINAL_ATTEMPT
    previous_error: str | None = None
    reason: str | None = None
    while True:
        context = _whole_task_context(task, agent, previous_error)
        try:
            result = await runner.run(context, workspace)
        except Exception as exc:
            reason = f"{AGENT_FAILED_REASON}: {exc}"
            attempts.append(
                UnitAttempt(
                    level=level,
                    agent_id=agent.id,
                    passed=False,
                    reason=reason,
                    criterion_log="",
                )
            )
            break
        usage = usage + result.usage
        files = list(result.written_paths)
        criteria = await judge(verifier, workspace, task.criteria)
        passed = all(item.passed for item in criteria)
        log = failing_log(criteria)
        attempts.append(
            UnitAttempt(
                level=level,
                agent_id=agent.id,
                passed=passed,
                reason=None if passed else CRITERION_FAILED_REASON,
                criterion_log=log,
                usage=result.usage,
            )
        )
        if passed:
            break
        if budget_exhausted(attempts, repair_budget):
            reason = BUDGET_EXHAUSTED_REASON
            break
        if next_level(attempts) != RETRY_WITH_CONTEXT:
            reason = NO_SECOND_AGENT_REASON
            break
        level = RETRY_WITH_CONTEXT
        previous_error = log
    run = RunMeasurement(
        criteria=criteria,
        attempts=len(attempts),
        retries=retries_used(attempts),
        tokens=usage,
        cost=estimated_cost(usage, price_per_million_tokens),
        duration_seconds=timer() - started,
        files=files,
        units=[],
        reason=reason,
    )
    return ArmMeasurement(mode=SINGLE_AGENT_MODE, members=[agent.id], runs=[run])


def hard_agent(required: RequiredProfile, catalog: Sequence[Agent]) -> Agent:
    """El agente que la composición real del producto asigna al nivel hard de la tarea."""
    _team, evaluated = compose_team(required, list(catalog))
    selected = [
        score.agent_id
        for score in evaluated
        if score.level == HARD_LEVEL and score.selected
    ]
    agent = next((item for item in catalog if item.id in selected), None)
    if agent is None:
        # `compose_team` ya lanza si nadie cubre el nivel hard: aquí solo se defiende el contrato.
        raise MissingLevelError("", HARD_LEVEL)
    return agent


def _whole_task_context(
    task: TaskFixture,
    agent: Agent,
    previous_error: str | None,
) -> AgentContext:
    """El contexto del único agente: la tarea entera, todos sus ficheros y sin interfaces.

    El título lleva la regla de rutas explícita (`with_path_rule`), la misma que recibe cada
    unidad del modo de equipo: los ficheros son exactamente los declarados, sin carpetas añadidas.
    """
    return AgentContext(
        unit_id=f"{task.id}-completa",
        title=with_path_rule(task.statement, task.files),
        agent_id=agent.id,
        artifacts=list(task.files),
        criterion=task.criterion_text,
        interfaces=[],
        previous_error=previous_error,
    )

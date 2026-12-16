"""Tests del modo de un solo agente: contexto, reparación y medida, con dobles.

Ni red ni procesos: el runner y el verificador son dobles de los dos puertos del producto.
"""
from pathlib import Path

from coetus.execution.application.dtos.agent_run_dto import AgentRunDTO
from coetus.execution.application.dtos.criterion_result_dto import CriterionResultDTO
from coetus.execution.application.interfaces.agent_runner import AgentRunner
from coetus.execution.application.interfaces.criterion_verifier import CriterionVerifier
from coetus.execution.domain.entities.unit_outcome import (
    AGENT_FAILED_REASON,
    BUDGET_EXHAUSTED_REASON,
)
from coetus.execution.domain.services.token_budget import estimated_cost
from coetus.execution.domain.value_objects.agent_context import AgentContext
from coetus.shared.domain.token_usage import TokenUsage
from coetus.teams.domain.services.composition import compose_team
from scripts.ab_composicion.fixtures import CATALOG, IBAN, SUMA, WORKSPACE_PATH_RULE
from scripts.ab_composicion.measurement import SINGLE_AGENT_MODE
from scripts.ab_composicion.single_agent import (
    NO_SECOND_AGENT_REASON,
    hard_agent,
    run_single_agent,
)

WORKSPACE = "suma/single_agent/r1"
FAILED_LOG = "AssertionError: el criterio falló"
BUDGET = 2
PRICE = 0.15


class FakeAgentRunner(AgentRunner):
    """Escribe los artefactos del contexto en su workspace y recuerda lo que se le pidió."""

    def __init__(
        self,
        workspace_root: Path,
        fail_with: Exception | None = None,
        usage: TokenUsage | None = None,
    ) -> None:
        self._workspace_root = workspace_root
        self._fail_with = fail_with
        self._usage = usage if usage is not None else TokenUsage.zero()
        self.contexts: list[AgentContext] = []
        self.workspaces: list[str] = []

    async def run(self, context: AgentContext, workspace: str) -> AgentRunDTO:
        """Anota el contexto y el workspace, y escribe los artefactos declarados."""
        self.contexts.append(context)
        self.workspaces.append(workspace)
        if self._fail_with is not None:
            raise self._fail_with
        for path in context.artifacts:
            target = self._workspace_root / workspace / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("", encoding="utf-8")
        return AgentRunDTO(written_paths=list(context.artifacts), usage=self._usage)


class RecordingAgentRunner(AgentRunner):
    """No escribe nada: solo recuerda el contexto y devuelve un uso fijo."""

    def __init__(self, usage: TokenUsage) -> None:
        self._usage = usage
        self.contexts: list[AgentContext] = []
        self.workspaces: list[str] = []

    async def run(self, context: AgentContext, workspace: str) -> AgentRunDTO:
        """Anota la llamada y devuelve el uso configurado."""
        self.contexts.append(context)
        self.workspaces.append(workspace)
        return AgentRunDTO(written_paths=list(context.artifacts), usage=self._usage)


class FakeCriterionVerifier(CriterionVerifier):
    """Decide por comando, puede fallar la primera vez y recuerda qué se ejecutó dónde."""

    def __init__(
        self,
        results: dict[str, bool] | None = None,
        default: bool = True,
        fail_once: tuple[str, ...] = (),
    ) -> None:
        self._results = dict(results or {})
        self._default = default
        self._fail_once = set(fail_once)
        self._failed_once: set[str] = set()
        self.calls: list[tuple[str, str]] = []

    async def verify(self, workspace: str, criterion: str) -> CriterionResultDTO:
        """Ejecuta (dobla) el criterio y devuelve si pasó con su log."""
        self.calls.append((workspace, criterion))
        if criterion in self._fail_once and criterion not in self._failed_once:
            self._failed_once.add(criterion)
            return CriterionResultDTO(passed=False, exit_code=1, log=FAILED_LOG)
        passed = self._results.get(criterion, self._default)
        return CriterionResultDTO(
            passed=passed,
            exit_code=0 if passed else 1,
            log="" if passed else FAILED_LOG,
        )


def _agent(task):
    """El agente que la composición asigna al nivel hard de la tarea."""
    return hard_agent(task.required_profile, list(CATALOG))


async def test_gives_the_agent_the_whole_task_and_every_file_of_the_task(tmp_path) -> None:
    """El único contexto lleva la tarea entera, todos sus ficheros y la barra común."""
    runner = FakeAgentRunner(tmp_path)

    await run_single_agent(
        task=SUMA,
        agent=_agent(SUMA),
        runner=runner,
        verifier=FakeCriterionVerifier(),
        workspace_root=str(tmp_path),
        workspace=WORKSPACE,
        repair_budget=BUDGET,
    )

    context = runner.contexts[0]
    assert context.unit_id == "suma-completa"
    assert SUMA.statement in context.title
    assert context.artifacts == list(SUMA.files)
    assert context.criterion == SUMA.criterion_text


async def test_the_context_says_the_exact_paths_of_the_task(tmp_path) -> None:
    """El contexto dice que los ficheros son exactamente esas rutas, sin carpetas añadidas."""
    runner = FakeAgentRunner(tmp_path)

    await run_single_agent(
        task=SUMA,
        agent=_agent(SUMA),
        runner=runner,
        verifier=FakeCriterionVerifier(),
        workspace_root=str(tmp_path),
        workspace=WORKSPACE,
        repair_budget=BUDGET,
    )

    title = runner.contexts[0].title
    assert WORKSPACE_PATH_RULE in title
    assert ", ".join(SUMA.files) in title
    assert runner.contexts[0].artifacts == list(SUMA.files)


async def test_the_single_agent_has_no_declared_interfaces(tmp_path) -> None:
    """Sin contrato no hay interfaces declaradas: el contexto va sin ellas."""
    runner = FakeAgentRunner(tmp_path)

    await run_single_agent(
        task=SUMA,
        agent=_agent(SUMA),
        runner=runner,
        verifier=FakeCriterionVerifier(),
        workspace_root=str(tmp_path),
        workspace=WORKSPACE,
        repair_budget=BUDGET,
    )

    assert runner.contexts[0].interfaces == []


def test_the_single_agent_is_the_one_the_composition_assigns_to_hard() -> None:
    """El agente del modo de un solo agente es el titular del nivel hard de la composición."""
    for task in (SUMA, IBAN):
        _team, evaluated = compose_team(task.required_profile, list(CATALOG))
        expected = next(
            score.agent_id
            for score in evaluated
            if score.level == "hard" and score.selected
        )

        assert hard_agent(task.required_profile, list(CATALOG)).id == expected


async def test_the_agent_writes_in_its_own_workspace(tmp_path) -> None:
    """El agente trabaja en el workspace que se le indica, no en otro."""
    runner = FakeAgentRunner(tmp_path)

    await run_single_agent(
        task=SUMA,
        agent=_agent(SUMA),
        runner=runner,
        verifier=FakeCriterionVerifier(),
        workspace_root=str(tmp_path),
        workspace=WORKSPACE,
        repair_budget=BUDGET,
    )

    assert runner.workspaces == [WORKSPACE]
    assert (tmp_path / WORKSPACE / "sumar.py").exists()


async def test_judges_the_task_with_the_criteria_of_the_task(tmp_path) -> None:
    """El juicio del modo usa los mismos criterios de la tarea, en su workspace."""
    verifier = FakeCriterionVerifier()

    await run_single_agent(
        task=IBAN,
        agent=_agent(IBAN),
        runner=FakeAgentRunner(tmp_path),
        verifier=verifier,
        workspace_root=str(tmp_path),
        workspace=WORKSPACE,
        repair_budget=BUDGET,
    )

    assert [criterion for _workspace, criterion in verifier.calls] == list(IBAN.criteria)
    assert {workspace for workspace, _criterion in verifier.calls} == {WORKSPACE}


async def test_retries_with_the_criterion_log_in_the_context(tmp_path) -> None:
    """Si el criterio falla, el reintento lleva el log del criterio en el contexto."""
    runner = FakeAgentRunner(tmp_path)
    verifier = FakeCriterionVerifier(fail_once=(SUMA.criteria[0],))

    measurement = await run_single_agent(
        task=SUMA,
        agent=_agent(SUMA),
        runner=runner,
        verifier=verifier,
        workspace_root=str(tmp_path),
        workspace=WORKSPACE,
        repair_budget=BUDGET,
    )

    run = measurement.runs[0]
    assert len(runner.contexts) == 2
    assert runner.contexts[0].previous_error is None
    assert runner.contexts[1].previous_error == FAILED_LOG
    assert run.attempts == 2
    assert run.retries == 1
    assert run.passed is True
    assert run.reason is None


async def test_stops_with_the_budget_reason_when_the_budget_is_exhausted(tmp_path) -> None:
    """Sin presupuesto de reintentos, el modo se para y lo dice."""
    runner = FakeAgentRunner(tmp_path)

    measurement = await run_single_agent(
        task=SUMA,
        agent=_agent(SUMA),
        runner=runner,
        verifier=FakeCriterionVerifier(default=False),
        workspace_root=str(tmp_path),
        workspace=WORKSPACE,
        repair_budget=0,
    )

    run = measurement.runs[0]
    assert run.attempts == 1
    assert run.retries == 0
    assert run.passed is False
    assert run.reason == BUDGET_EXHAUSTED_REASON
    assert len(runner.contexts) == 1


async def test_stops_with_its_reason_when_the_policy_would_change_the_agent(tmp_path) -> None:
    """Donde el producto cambiaría de agente, el modo de un solo agente se para."""
    runner = FakeAgentRunner(tmp_path)

    measurement = await run_single_agent(
        task=SUMA,
        agent=_agent(SUMA),
        runner=runner,
        verifier=FakeCriterionVerifier(default=False),
        workspace_root=str(tmp_path),
        workspace=WORKSPACE,
        repair_budget=BUDGET,
    )

    run = measurement.runs[0]
    assert run.attempts == 2
    assert run.retries == 1
    assert run.passed is False
    assert run.reason == NO_SECOND_AGENT_REASON
    assert len(runner.contexts) == 2


async def test_a_failed_agent_call_is_recorded_and_not_retried(tmp_path) -> None:
    """Una llamada que falla se registra con su motivo y no se reintenta."""
    runner = FakeAgentRunner(tmp_path, fail_with=RuntimeError("sin red"))

    measurement = await run_single_agent(
        task=SUMA,
        agent=_agent(SUMA),
        runner=runner,
        verifier=FakeCriterionVerifier(),
        workspace_root=str(tmp_path),
        workspace=WORKSPACE,
        repair_budget=BUDGET,
    )

    run = measurement.runs[0]
    assert len(runner.contexts) == 1
    assert run.attempts == 1
    assert run.passed is False
    assert run.reason is not None
    assert run.reason.startswith(AGENT_FAILED_REASON)
    assert "sin red" in run.reason
    assert run.tokens.total == 0
    assert run.files == []


async def test_records_the_attempts_the_retries_the_tokens_the_cost_and_the_time(
    tmp_path,
) -> None:
    """La medida del modo lleva intentos, reintentos, tokens, coste y tiempo de pared."""
    usage = TokenUsage(input_tokens=100, output_tokens=50)
    runner = RecordingAgentRunner(usage)
    ticks = iter([10.0, 12.5])

    measurement = await run_single_agent(
        task=SUMA,
        agent=_agent(SUMA),
        runner=runner,
        verifier=FakeCriterionVerifier(),
        workspace_root=str(tmp_path),
        workspace=WORKSPACE,
        repair_budget=BUDGET,
        price_per_million_tokens=PRICE,
        timer=lambda: next(ticks),
    )

    run = measurement.runs[0]
    assert measurement.mode == SINGLE_AGENT_MODE
    assert measurement.members == [_agent(SUMA).id]
    assert run.attempts == 1
    assert run.retries == 0
    assert run.tokens == usage
    assert run.cost == estimated_cost(usage, PRICE)
    assert run.duration_seconds == 2.5
    assert run.files == list(SUMA.files)
    assert run.units == []


async def test_records_the_result_of_every_criterion(tmp_path) -> None:
    """Se registra el resultado de cada criterio, con el log del que falle."""
    verifier = FakeCriterionVerifier(results={IBAN.criteria[1]: False})

    measurement = await run_single_agent(
        task=IBAN,
        agent=_agent(IBAN),
        runner=FakeAgentRunner(tmp_path),
        verifier=verifier,
        workspace_root=str(tmp_path),
        workspace=WORKSPACE,
        repair_budget=0,
    )

    run = measurement.runs[0]
    assert [item.criterion for item in run.criteria] == list(IBAN.criteria)
    assert [item.passed for item in run.criteria] == [True, False]
    assert run.criteria[1].log == FAILED_LOG
    assert run.passed is False

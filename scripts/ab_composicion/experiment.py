"""El experimento: cada tarea en los dos modos, con sus repeticiones y su agregado.

Se siembra el catálogo y las tareas una vez, y por tarea y repetición se ejecutan los dos modos
en workspaces distintos. El juicio es el mismo para los dos: los criterios de la tarea.
"""
import time
from collections.abc import Callable, Sequence
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from coetus.execution.application.interfaces.agent_runner import AgentRunner
from coetus.execution.application.interfaces.criterion_verifier import CriterionVerifier
from coetus.execution.application.tasks.run_execution import DEFAULT_REPAIR_BUDGET
from coetus.execution.domain.services.criterion_policy import DEFAULT_ALLOWED_COMMANDS
from scripts.ab_composicion.database import seed_catalog_and_task
from scripts.ab_composicion.fixtures import (
    CATALOG,
    FIXTURES_VERSION,
    TASKS,
    TaskFixture,
)
from scripts.ab_composicion.measurement import (
    SINGLE_AGENT_MODE,
    TEAM_CONTRACT_MODE,
    ArmMeasurement,
    ExperimentMeasurement,
    TaskMeasurement,
)
from scripts.ab_composicion.single_agent import hard_agent, run_single_agent
from scripts.ab_composicion.team_contract import run_team_contract


def _utc_now() -> datetime:
    """Marca de tiempo del experimento, en UTC."""
    return datetime.now(timezone.utc)


class Experiment:
    """Ejecuta cada tarea en los dos modos y mide lo que cuesta cada uno."""

    def __init__(
        self,
        runner: AgentRunner,
        verifier: CriterionVerifier,
        session_factory: async_sessionmaker[AsyncSession],
        workspace_root: str,
        model: str = "",
        base_url: str = "",
        response_format: str = "",
        price_per_million_tokens: float = 0.0,
        repair_budget: int = DEFAULT_REPAIR_BUDGET,
        allowed_commands: Sequence[str] = DEFAULT_ALLOWED_COMMANDS,
        fixtures_version: str = FIXTURES_VERSION,
        clock: Callable[[], datetime] = _utc_now,
        timer: Callable[[], float] = time.monotonic,
    ) -> None:
        self._runner = runner
        self._verifier = verifier
        self._session_factory = session_factory
        self._workspace_root = workspace_root
        self._model = model
        self._base_url = base_url
        self._response_format = response_format
        self._price_per_million_tokens = price_per_million_tokens
        self._repair_budget = repair_budget
        self._allowed_commands = tuple(allowed_commands)
        self._fixtures_version = fixtures_version
        self._clock = clock
        self._timer = timer

    async def run(
        self,
        tasks: Sequence[TaskFixture] = TASKS,
        repeats: int = 1,
    ) -> ExperimentMeasurement:
        """Ejecuta las tareas en los dos modos, repite y agrega."""
        await seed_catalog_and_task(self._session_factory, tasks)
        measurements: list[TaskMeasurement] = []
        for task in tasks:
            agent = hard_agent(task.required_profile, list(CATALOG))
            single_arms: list[ArmMeasurement] = []
            team_arms: list[ArmMeasurement] = []
            for repeat in range(1, repeats + 1):
                single_arms.append(
                    await run_single_agent(
                        task=task,
                        agent=agent,
                        runner=self._runner,
                        verifier=self._verifier,
                        workspace_root=self._workspace_root,
                        workspace=_workspace(task, SINGLE_AGENT_MODE, repeat),
                        repair_budget=self._repair_budget,
                        price_per_million_tokens=self._price_per_million_tokens,
                        timer=self._timer,
                    )
                )
                team_arms.append(
                    await run_team_contract(
                        task=task,
                        session_factory=self._session_factory,
                        runner=self._runner,
                        verifier=self._verifier,
                        workspace_root=self._workspace_root,
                        workspace=_workspace(task, TEAM_CONTRACT_MODE, repeat),
                        price_per_million_tokens=self._price_per_million_tokens,
                        repair_budget=self._repair_budget,
                        allowed_commands=self._allowed_commands,
                        timer=self._timer,
                    )
                )
            measurements.append(
                TaskMeasurement(
                    task_id=task.id,
                    title=task.title,
                    difficulty=task.difficulty,
                    units=len(task.units),
                    criteria=list(task.criteria),
                    modes={
                        SINGLE_AGENT_MODE: _merge(single_arms),
                        TEAM_CONTRACT_MODE: _merge(team_arms),
                    },
                    size=task.size,
                )
            )
        return ExperimentMeasurement(
            fixtures_version=self._fixtures_version,
            generated_at=self._clock(),
            workspaces_dir=self._workspace_root,
            model=self._model,
            base_url=self._base_url,
            response_format=self._response_format,
            price_per_million_tokens=self._price_per_million_tokens,
            repair_budget=self._repair_budget,
            repeats=repeats,
            tasks=measurements,
        )


def _workspace(task: TaskFixture, mode: str, repeat: int) -> str:
    """Workspace relativo de una ejecución: uno distinto por tarea, modo y repetición."""
    return f"{task.id}/{mode}/r{repeat}"


def _merge(arms: Sequence[ArmMeasurement]) -> ArmMeasurement:
    """Junta las repeticiones de un modo en una sola medida: mismo modo y mismos miembros."""
    return ArmMeasurement(
        mode=arms[0].mode,
        members=list(arms[0].members),
        runs=[run for arm in arms for run in arm.runs],
    )

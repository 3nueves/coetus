"""La barra común y las medidas del experimento.

`judge` es el único camino de juicio de los dos modos: ejecuta **todos** los criterios de la
tarea en el workspace del modo con el verificador recibido. Este módulo no importa los modos
(si lo hiciera habría un ciclo `experiment → single_agent → experiment`).
"""
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from coetus.execution.application.interfaces.criterion_verifier import CriterionVerifier
from coetus.shared.domain.token_usage import TokenUsage

SINGLE_AGENT_MODE = "single_agent"
TEAM_CONTRACT_MODE = "team_contract"


@dataclass(frozen=True)
class CriterionMeasurement:
    """Resultado de un criterio de la barra común."""

    criterion: str
    passed: bool
    log: str


@dataclass(frozen=True)
class UnitMeasurement:
    """Resultado de una unidad del modo de equipo."""

    unit_id: str
    agent_id: str
    status: str
    attempts: int
    reason: str | None


@dataclass(frozen=True)
class RunMeasurement:
    """Una ejecución de una tarea en un modo, con todo lo que costó."""

    criteria: list[CriterionMeasurement]
    attempts: int
    retries: int
    tokens: TokenUsage
    cost: float | None
    duration_seconds: float
    files: list[str]
    units: list[UnitMeasurement]
    reason: str | None

    @property
    def passed(self) -> bool:
        """La tarea pasa si pasan todos los criterios de la barra común."""
        return bool(self.criteria) and all(item.passed for item in self.criteria)


@dataclass(frozen=True)
class ArmMeasurement:
    """Un modo sobre una tarea: sus ejecuciones (repeticiones) y quién trabajó."""

    mode: str
    members: list[str]
    runs: list[RunMeasurement]


@dataclass(frozen=True)
class TaskMeasurement:
    """Una tarea del experimento: su fixture y la medida de los dos modos."""

    task_id: str
    title: str
    difficulty: str
    units: int
    criteria: list[str]
    modes: dict[str, ArmMeasurement]
    size: str = "pequena"


@dataclass(frozen=True)
class ExperimentMeasurement:
    """Todo el experimento: su cabecera, sus tareas y su veredicto."""

    fixtures_version: str
    generated_at: datetime
    workspaces_dir: str
    model: str
    base_url: str
    response_format: str
    price_per_million_tokens: float
    repair_budget: int
    repeats: int
    tasks: list[TaskMeasurement]


async def judge(
    verifier: CriterionVerifier,
    workspace: str,
    criteria: Sequence[str],
) -> list[CriterionMeasurement]:
    """Ejecuta todos los criterios de la tarea en ese workspace y devuelve su resultado."""
    results: list[CriterionMeasurement] = []
    for criterion in criteria:
        result = await verifier.verify(workspace, criterion)
        results.append(
            CriterionMeasurement(
                criterion=criterion,
                passed=result.passed,
                log=result.log,
            )
        )
    return results


def failing_log(criteria: Sequence[CriterionMeasurement]) -> str:
    """Log de los criterios que fallaron: es lo que ve el intento siguiente."""
    return "\n".join(item.log for item in criteria if not item.passed)

"""La línea de comandos del experimento y su cableado real.

`python -m scripts.ab_composicion` ejecuta cada tarea de las fixtures en los dos modos y escribe
el informe en `progress/`. Aquí es donde se construyen los adaptadores reales del producto
(`LlmAgentRunner` y `ShellCriterionVerifier`, compartiendo el directorio de workspaces) y la base
SQLite en memoria: sin PostgreSQL y sin arrancar la API.
"""
import argparse
import asyncio
import shutil
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from coetus.config.settings import Settings  # noqa: E402
from coetus.execution.domain.services.criterion_policy import (  # noqa: E402
    parse_allowed_commands,
)
from coetus.execution.infrastructure.adapters.llm_agent_runner import (  # noqa: E402
    LlmAgentRunner,
)
from coetus.execution.infrastructure.adapters.shell_criterion_verifier import (  # noqa: E402
    ShellCriterionVerifier,
)
from scripts.ab_composicion.database import create_in_memory_database  # noqa: E402
from scripts.ab_composicion.experiment import Experiment  # noqa: E402
from scripts.ab_composicion.fixtures import TASKS, TaskFixture, find_tasks  # noqa: E402
from scripts.ab_composicion.report import verdict, write_report  # noqa: E402

DEFAULT_REPORT_DIR = Path("progress")
DEFAULT_REPEATS = 1
TEMPORARY_PREFIX = "ab-composicion-"


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Lee `--tasks`, `--repeats`, `--report-dir` y `--workspaces-dir`."""
    parser = argparse.ArgumentParser(
        prog="python -m scripts.ab_composicion",
        description=(
            "Ejecuta cada tarea del experimento en los dos modos (un solo agente y equipo con "
            "contrato) y escribe el informe en el directorio indicado."
        ),
    )
    parser.add_argument(
        "--tasks",
        default="",
        help="ids de las tareas separados por comas; sin indicarlo, todas las fixtures",
    )
    parser.add_argument(
        "--repeats",
        type=int,
        default=DEFAULT_REPEATS,
        help=f"repeticiones de cada tarea y modo (por defecto {DEFAULT_REPEATS})",
    )
    parser.add_argument(
        "--report-dir",
        default=str(DEFAULT_REPORT_DIR),
        help=f"directorio del informe (por defecto {DEFAULT_REPORT_DIR})",
    )
    parser.add_argument(
        "--workspaces-dir",
        default=None,
        help="directorio de los workspaces; sin indicarlo, uno temporal que se borra al acabar",
    )
    return parser.parse_args(argv)


def requested_tasks(raw: str) -> tuple[TaskFixture, ...]:
    """Resuelve los ids de `--tasks` contra las fixtures; sin ids, todas las tareas."""
    ids = [item.strip() for item in raw.split(",") if item.strip()]
    if not ids:
        return TASKS
    return find_tasks(ids)


async def build_experiment(settings: Settings, workspaces_dir: str) -> Experiment:
    """Cablea los adaptadores reales del producto y devuelve el experimento."""
    runner = LlmAgentRunner(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        workspace_root=workspaces_dir,
        timeout_seconds=settings.llm_timeout_seconds,
        response_format=settings.llm_response_format,
    )
    verifier = ShellCriterionVerifier(
        workspace_root=workspaces_dir,
        timeout_seconds=settings.execution_criterion_timeout_seconds,
        max_log_chars=settings.execution_criterion_max_log_chars,
    )
    _engine, session_factory = await create_in_memory_database()
    return Experiment(
        runner=runner,
        verifier=verifier,
        session_factory=session_factory,
        workspace_root=workspaces_dir,
        model=settings.llm_model,
        base_url=settings.llm_base_url,
        response_format=settings.llm_response_format,
        price_per_million_tokens=settings.llm_price_per_million_tokens,
        repair_budget=settings.execution_repair_budget,
        allowed_commands=parse_allowed_commands(settings.criterion_allowed_commands),
    )


async def main(
    argv: Sequence[str] | None = None,
    experiment: Experiment | None = None,
) -> Path:
    """Ejecuta el experimento y escribe el informe; devuelve la ruta del informe legible."""
    args = parse_args(argv)
    tasks = requested_tasks(args.tasks)
    temporary_dir: str | None = None
    try:
        if experiment is None:
            workspaces_dir = args.workspaces_dir
            if workspaces_dir is None:
                workspaces_dir = tempfile.mkdtemp(prefix=TEMPORARY_PREFIX)
                temporary_dir = workspaces_dir
            settings = Settings(_env_file=ROOT / ".env")
            experiment = await build_experiment(settings, workspaces_dir)
        measurement = await experiment.run(tasks, args.repeats)
        report = verdict(measurement)
        markdown_path, _json_path = write_report(
            measurement,
            Path(args.report_dir),
            report,
        )
    finally:
        if temporary_dir is not None:
            shutil.rmtree(temporary_dir, ignore_errors=True)
    return markdown_path


if __name__ == "__main__":
    print(f"Informe escrito en {asyncio.run(main())}")

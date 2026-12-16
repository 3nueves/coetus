"""Tests del comando del experimento, con el experimento inyectado y dobles.

El comando entero se ejecuta con dobles de los dos puertos y SQLite en memoria: sin red y sin
procesos. El único test que mira los adaptadores reales comprueba sus tipos, sin ejecutarlos.
"""
import json
from pathlib import Path

import pytest
import pytest_asyncio

from coetus.config.settings import Settings
from coetus.execution.infrastructure.adapters.llm_agent_runner import LlmAgentRunner
from coetus.execution.infrastructure.adapters.shell_criterion_verifier import (
    ShellCriterionVerifier,
)
from scripts.ab_composicion import __main__ as cli
from scripts.ab_composicion.database import SQLITE_URL, create_in_memory_database
from scripts.ab_composicion.experiment import Experiment
from scripts.ab_composicion.fixtures import TASKS, UnknownTaskError
from scripts.ab_composicion.measurement import SINGLE_AGENT_MODE, TEAM_CONTRACT_MODE
from tests.scripts.test_ab_composicion_single_agent import (
    FakeAgentRunner,
    FakeCriterionVerifier,
)

MODEL = "modelo-de-prueba"
PRICE = 0.15


@pytest_asyncio.fixture
async def experiment(tmp_path) -> Experiment:
    """El experimento con los dobles y su base SQLite en memoria."""
    engine, session_factory = await create_in_memory_database()
    yield Experiment(
        runner=FakeAgentRunner(tmp_path),
        verifier=FakeCriterionVerifier(),
        session_factory=session_factory,
        workspace_root=str(tmp_path / "workspaces"),
        model=MODEL,
        base_url="https://modelo-de-prueba.test/v1",
        response_format="json_schema",
        price_per_million_tokens=PRICE,
    )
    await engine.dispose()


def _payload(report_dir: Path) -> dict:
    """El fichero de datos del informe, ya leído."""
    return json.loads((report_dir / "ab_composicion.json").read_text(encoding="utf-8"))


async def test_the_command_runs_every_task_of_the_fixture_in_the_two_modes(
    experiment,
    tmp_path,
) -> None:
    """El comando ejecuta todas las tareas de las fixtures en los dos modos."""
    report_dir = tmp_path / "informes"

    markdown_path = await cli.main(["--report-dir", str(report_dir)], experiment=experiment)

    assert markdown_path.exists()
    payload = _payload(report_dir)
    assert [task["task_id"] for task in payload["tasks"]] == [task.id for task in TASKS]
    for task in payload["tasks"]:
        assert set(task["modes"]) == {SINGLE_AGENT_MODE, TEAM_CONTRACT_MODE}
        for mode in task["modes"].values():
            assert len(mode["runs"]) == 1


async def test_the_command_limits_the_run_to_the_requested_tasks(experiment, tmp_path) -> None:
    """`--tasks` limita la ejecución a las tareas indicadas."""
    report_dir = tmp_path / "informes"

    await cli.main(
        ["--tasks", "suma, iban", "--report-dir", str(report_dir)],
        experiment=experiment,
    )

    assert [task["task_id"] for task in _payload(report_dir)["tasks"]] == ["suma", "iban"]


async def test_the_command_rejects_an_unknown_task_id(experiment, tmp_path) -> None:
    """Un identificador de tarea desconocido es un error claro, no una ejecución vacía."""
    report_dir = tmp_path / "informes"

    with pytest.raises(UnknownTaskError) as error:
        await cli.main(
            ["--tasks", "no-existe", "--report-dir", str(report_dir)],
            experiment=experiment,
        )

    assert "no-existe" in str(error.value)
    assert "suma" in str(error.value)
    assert not (report_dir / "ab_composicion.json").exists()


async def test_the_command_repeats_every_task_the_requested_times(experiment, tmp_path) -> None:
    """`--repeats` repite cada tarea y modo, cada repetición en su propio workspace."""
    report_dir = tmp_path / "informes"

    await cli.main(
        ["--tasks", "suma", "--repeats", "2", "--report-dir", str(report_dir)],
        experiment=experiment,
    )

    payload = _payload(report_dir)
    assert payload["repeats"] == 2
    for mode in payload["tasks"][0]["modes"].values():
        assert len(mode["runs"]) == 2
    assert set(experiment._runner.workspaces) == {
        "suma/single_agent/r1",
        "suma/single_agent/r2",
        "suma/team_contract/r1",
        "suma/team_contract/r2",
    }


async def test_the_command_writes_the_report_where_it_is_told(experiment, tmp_path) -> None:
    """`--report-dir` decide dónde se escribe el informe; por defecto es `progress/`."""
    report_dir = tmp_path / "otro-sitio"

    markdown_path = await cli.main(["--report-dir", str(report_dir)], experiment=experiment)

    assert markdown_path == report_dir / "ab_composicion.md"
    assert (report_dir / "ab_composicion.md").exists()
    assert (report_dir / "ab_composicion.json").exists()
    assert cli.DEFAULT_REPORT_DIR == Path("progress")


async def test_the_command_leaves_no_temporary_directory_behind(
    experiment,
    tmp_path,
    monkeypatch,
) -> None:
    """Sin `--workspaces-dir`, el comando usa un directorio temporal y lo borra al terminar."""
    created: list[str] = []

    async def _build(settings: Settings, workspaces_dir: str) -> Experiment:
        created.append(workspaces_dir)
        return experiment

    monkeypatch.setattr(cli, "build_experiment", _build)

    await cli.main(["--tasks", "suma", "--report-dir", str(tmp_path / "informes")])

    assert len(created) == 1
    temporary_dir = Path(created[0])
    assert temporary_dir.name.startswith("ab-composicion-")
    assert not temporary_dir.exists()


async def test_the_default_wiring_uses_the_real_adapters(tmp_path) -> None:
    """El cableado por defecto construye los dos adaptadores reales del producto, sin ejecutarlos."""
    settings = Settings(_env_file=None)

    experiment = await cli.build_experiment(settings, str(tmp_path))

    assert isinstance(experiment._runner, LlmAgentRunner)
    assert isinstance(experiment._verifier, ShellCriterionVerifier)


async def test_the_default_wiring_takes_the_model_from_the_settings(tmp_path) -> None:
    """El cableado toma el modelo, el precio y el workspace de la configuración."""
    settings = Settings(
        _env_file=None,
        llm_model=MODEL,
        llm_price_per_million_tokens=PRICE,
    )

    experiment = await cli.build_experiment(settings, str(tmp_path))

    assert experiment._model == MODEL
    assert experiment._price_per_million_tokens == PRICE
    assert experiment._workspace_root == str(tmp_path)
    assert experiment._runner._workspace_root == experiment._verifier._workspace_root
    assert experiment._runner._workspace_root == str(tmp_path)


async def test_the_default_database_is_sqlite_in_memory(tmp_path) -> None:
    """La base del experimento es SQLite en memoria: sin PostgreSQL y sin la API."""
    engine, session_factory = await create_in_memory_database()

    assert SQLITE_URL == "sqlite+aiosqlite:///:memory:"
    assert str(engine.url) == SQLITE_URL
    assert str(session_factory.kw["bind"].url) == SQLITE_URL
    await engine.dispose()

    experiment = await cli.build_experiment(Settings(_env_file=None), str(tmp_path))
    assert str(experiment._session_factory.kw["bind"].url) == SQLITE_URL

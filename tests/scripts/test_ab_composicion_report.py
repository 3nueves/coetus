"""Tests del informe y de su veredicto, con medidas sintéticas.

Ninguna medida de estos tests llama al modelo: se construyen a mano para fijar el veredicto
derivado, la cabecera, el detalle por tarea, el agregado y los límites declarados.
"""
import json
from datetime import datetime, timezone

from coetus.shared.domain.token_usage import TokenUsage
from scripts.ab_composicion.measurement import (
    SINGLE_AGENT_MODE,
    TEAM_CONTRACT_MODE,
    ArmMeasurement,
    CriterionMeasurement,
    ExperimentMeasurement,
    RunMeasurement,
    TaskMeasurement,
    UnitMeasurement,
)
from scripts.ab_composicion.report import (
    NOT_CONCLUDED,
    VERDICT_RULE,
    WINNER_SINGLE,
    WINNER_TEAM,
    WINNER_TIE,
    ZERO_TOKENS_WARNING,
    verdict,
    write_report,
)

GENERATED_AT = datetime(2026, 12, 15, 21, 0, tzinfo=timezone.utc)
WORKSPACES_DIR = "/tmp/ab-composicion-de-prueba"
MODEL = "openai/gpt-4o-mini"
BASE_URL = "https://openrouter.ai/api/v1"
RESPONSE_FORMAT = "json_schema"
FIXTURES_VERSION = "1"
PRICE = 0.15
BUDGET = 2
CRITERION = 'python3 -c "print(1)"'
FAILED_REASON = "el criterio de la unidad falló"
FAILED_LOG = "AssertionError"


def _unit(passed: bool, attempts: int) -> UnitMeasurement:
    """La unidad sintética de una ejecución."""
    return UnitMeasurement(
        unit_id="u1",
        agent_id="ag-1",
        status="entregada" if passed else "escalada",
        attempts=attempts,
        reason=None if passed else FAILED_REASON,
    )


def _run(
    passed: bool,
    attempts: int = 1,
    retries: int = 0,
    criteria: list[CriterionMeasurement] | None = None,
    tokens: TokenUsage | None = None,
    units: list[UnitMeasurement] | None = None,
    with_reason: bool = True,
) -> RunMeasurement:
    """Una ejecución sintética con su criterio, su unidad, su gasto y su tiempo.

    `with_reason=False` la deja sin motivo propio: es el caso del modo de equipo, donde el motivo
    lo llevan sus unidades.
    """
    judged = (
        criteria
        if criteria is not None
        else [
            CriterionMeasurement(
                criterion=CRITERION,
                passed=passed,
                log="" if passed else FAILED_LOG,
            )
        ]
    )
    return RunMeasurement(
        criteria=judged,
        attempts=attempts,
        retries=retries,
        tokens=tokens if tokens is not None else TokenUsage(input_tokens=100, output_tokens=50),
        cost=0.000023,
        duration_seconds=2.0,
        files=["sumar.py"],
        units=units if units is not None else [_unit(passed, attempts)],
        reason=(None if passed else FAILED_REASON) if with_reason else None,
    )


def _failed_call_run() -> RunMeasurement:
    """Una ejecución cuyo agente falló antes de juzgarse: un intento, sin criterios y sin uso."""
    return _run(
        passed=False,
        criteria=[],
        tokens=TokenUsage.zero(),
        units=[],
    )


def _arm(mode: str, members: list[str], outcomes: list[bool]) -> ArmMeasurement:
    """Un modo con sus repeticiones."""
    return ArmMeasurement(
        mode=mode,
        members=members,
        runs=[_run(passed) for passed in outcomes],
    )


def _task_of(
    task_id: str,
    single_runs: list[RunMeasurement],
    team_runs: list[RunMeasurement],
    size: str = "pequena",
    units: int = 2,
) -> TaskMeasurement:
    """Una tarea con los dos modos a partir de ejecuciones ya construidas."""
    return TaskMeasurement(
        task_id=task_id,
        title=task_id.capitalize(),
        difficulty="facil",
        units=units,
        criteria=[CRITERION],
        modes={
            SINGLE_AGENT_MODE: ArmMeasurement(
                mode=SINGLE_AGENT_MODE,
                members=["ag-1"],
                runs=list(single_runs),
            ),
            TEAM_CONTRACT_MODE: ArmMeasurement(
                mode=TEAM_CONTRACT_MODE,
                members=["ag-1", "ag-2"],
                runs=list(team_runs),
            ),
        },
        size=size,
    )


def _task(task_id: str, single: list[bool], team: list[bool]) -> TaskMeasurement:
    """Una tarea con los dos modos a partir de resultados booleanos."""
    return _task_of(
        task_id,
        [_run(passed) for passed in single],
        [_run(passed) for passed in team],
    )


def _measurement(tasks: list[TaskMeasurement], repeats: int = 1) -> ExperimentMeasurement:
    """La medida del experimento con su cabecera."""
    return ExperimentMeasurement(
        fixtures_version=FIXTURES_VERSION,
        generated_at=GENERATED_AT,
        workspaces_dir=WORKSPACES_DIR,
        model=MODEL,
        base_url=BASE_URL,
        response_format=RESPONSE_FORMAT,
        price_per_million_tokens=PRICE,
        repair_budget=BUDGET,
        repeats=repeats,
        tasks=tasks,
    )


def _three_tasks(single: list[bool], team: list[bool]) -> ExperimentMeasurement:
    """Tres tareas con los mismos resultados en los dos modos."""
    return _measurement(
        [
            _task("suma", [single[0]], [team[0]]),
            _task("iban", [single[1]], [team[1]]),
            _task("notas", [single[2]], [team[2]]),
        ]
    )


def test_the_report_separates_the_result_by_size(tmp_path) -> None:
    """El informe separa el resultado por tamaño y dice cuál es la comparación que importa."""
    measurement = _measurement(
        [
            _task_of("suma", [_run(passed=True)], [_run(passed=True)]),
            _task_of(
                "gestor",
                [_run(passed=True)],
                [_run(passed=False)],
                size="grande",
                units=8,
            ),
        ]
    )

    markdown_path, json_path = write_report(measurement, tmp_path, verdict(measurement))
    text = markdown_path.read_text(encoding="utf-8")
    payload = json.loads(json_path.read_text(encoding="utf-8"))

    assert "## Resultado por tamaño de tarea" in text
    assert "La comparación que importa" in text
    assert "**`pequena`** (1 tarea, 2 unidades): Empatan" in text
    assert "**`grande`** (1 tarea, 8 unidades): Gana el agente solo" in text
    assert [task["size"] for task in payload["tasks"]] == ["pequena", "grande"]
    assert payload["by_size"]["pequena"]["verdict"]["winner"] == WINNER_TIE
    assert payload["by_size"]["grande"]["tasks"] == 1
    assert payload["by_size"]["grande"]["units"] == [8]
    assert payload["by_size"]["grande"]["verdict"]["winner"] == WINNER_SINGLE
    assert payload["by_size"]["grande"]["modes"][TEAM_CONTRACT_MODE]["tasks_passed"] == 0


def _header(text: str) -> str:
    """La cabecera de la tabla del resultado por tarea y modo."""
    for line in text.splitlines():
        if line.startswith("| Tarea |"):
            return line
    raise AssertionError("sin cabecera de la tabla")


def _row(text: str, task_id: str, mode: str) -> list[str]:
    """Las celdas de la fila de esa tarea y modo en la tabla del resultado."""
    for line in text.splitlines():
        if not line.startswith("| "):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) >= 4 and cells[0] == task_id and cells[3] == mode:
            return cells
    raise AssertionError(f"sin fila para {task_id}/{mode}")


def test_writes_the_markdown_and_the_json_in_the_given_directory(tmp_path) -> None:
    """El informe se escribe donde se le dice, en Markdown y en JSON, y devuelve sus rutas."""
    measurement = _three_tasks([True, False, False], [True, True, False])
    report = verdict(measurement)
    report_dir = tmp_path / "informes"

    markdown_path, json_path = write_report(measurement, report_dir, report)

    assert markdown_path == report_dir / "ab_composicion.md"
    assert json_path == report_dir / "ab_composicion.json"
    assert markdown_path.exists()
    assert json_path.exists()
    assert markdown_path.read_text(encoding="utf-8").startswith("# A/B de composición")


def test_the_report_declares_the_model_the_format_the_fixtures_version_the_price_the_budget_the_time_the_workspaces_and_the_criteria(
    tmp_path,
) -> None:
    """La cabecera del informe declara el modelo, el formato, la muestra y la configuración."""
    measurement = _three_tasks([True, False, False], [True, True, False])

    markdown_path, _json_path = write_report(
        measurement,
        tmp_path,
        verdict(measurement),
    )
    text = markdown_path.read_text(encoding="utf-8")

    assert MODEL in text
    assert BASE_URL in text
    assert RESPONSE_FORMAT in text
    assert FIXTURES_VERSION in text
    assert str(PRICE) in text
    assert str(BUDGET) in text
    assert GENERATED_AT.isoformat() in text
    assert WORKSPACES_DIR in text
    assert CRITERION in text


def test_the_report_has_the_detail_per_task_and_the_aggregate(tmp_path) -> None:
    """El informe lleva una fila por tarea y modo, y el agregado de los dos modos."""
    measurement = _three_tasks([True, False, False], [True, True, False])

    markdown_path, json_path = write_report(measurement, tmp_path, verdict(measurement))
    text = markdown_path.read_text(encoding="utf-8")
    payload = json.loads(json_path.read_text(encoding="utf-8"))

    for task in measurement.tasks:
        assert task.task_id in text
    assert "## Agregado" in text
    assert SINGLE_AGENT_MODE in text
    assert TEAM_CONTRACT_MODE in text
    assert [task["task_id"] for task in payload["tasks"]] == ["suma", "iban", "notas"]
    assert payload["tasks"][0]["aggregate"][TEAM_CONTRACT_MODE]["runs"] == 1
    assert payload["totals"][TEAM_CONTRACT_MODE]["tasks"] == 3
    assert payload["totals"][TEAM_CONTRACT_MODE]["tasks_passed"] == 2


def test_the_verdict_says_the_team_wins_when_it_passes_more_tasks() -> None:
    """Si el equipo pasa los criterios en más tareas, el veredicto dice que gana el equipo."""
    report = verdict(_three_tasks([True, False, False], [True, True, False]))

    assert report.winner == WINNER_TEAM
    assert report.tasks_passed == {SINGLE_AGENT_MODE: 1, TEAM_CONTRACT_MODE: 2}
    assert report.tasks_total == 3
    assert report.sentence == (
        "Gana el equipo con contrato: pasa los criterios en 2 de 3 tareas, "
        "frente a 1 de 3 del agente solo."
    )


def test_the_verdict_says_they_tie_when_both_pass_the_same_tasks() -> None:
    """Si los dos modos pasan los criterios en las mismas tareas, el informe dice que empatan."""
    report = verdict(_three_tasks([True, True, False], [True, False, True]))

    assert report.winner == WINNER_TIE
    assert report.tasks_passed == {SINGLE_AGENT_MODE: 2, TEAM_CONTRACT_MODE: 2}
    assert report.sentence == (
        "Empatan: los dos modos pasan los criterios en 2 de 3 tareas."
    )


def test_the_verdict_says_the_single_agent_wins_when_it_passes_more_tasks() -> None:
    """Si el agente solo pasa los criterios en más tareas, el informe lo dice tal cual."""
    report = verdict(_three_tasks([True, True, True], [True, False, False]))

    assert report.winner == WINNER_SINGLE
    assert report.tasks_passed == {SINGLE_AGENT_MODE: 3, TEAM_CONTRACT_MODE: 1}
    assert report.sentence == (
        "Gana el agente solo: pasa los criterios en 3 de 3 tareas, "
        "frente a 1 de 3 del equipo con contrato."
    )


def test_a_task_counts_as_passed_only_if_every_repetition_passes() -> None:
    """Una tarea cuenta como pasada por un modo solo si pasa en todas sus repeticiones."""
    measurement = _measurement(
        [
            _task("suma", [True, False], [True, True]),
            _task("iban", [True, True], [False, True]),
        ],
        repeats=2,
    )

    report = verdict(measurement)

    assert report.tasks_passed == {SINGLE_AGENT_MODE: 1, TEAM_CONTRACT_MODE: 1}
    assert report.winner == WINNER_TIE


def test_the_verdict_is_derived_from_the_numbers_and_not_written_by_hand(tmp_path) -> None:
    """Dos medidas distintas dan dos veredictos distintos, y el informe usa el derivado."""
    team_wins = _three_tasks([True, False, False], [True, True, False])
    single_wins = _three_tasks([True, True, True], [True, False, False])

    team_report = verdict(team_wins)
    single_report = verdict(single_wins)

    assert team_report.sentence != single_report.sentence
    assert team_report.winner != single_report.winner
    markdown_path, json_path = write_report(team_wins, tmp_path, team_report)
    assert team_report.sentence in markdown_path.read_text(encoding="utf-8")
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["verdict"]["sentence"] == team_report.sentence
    assert payload["verdict"]["rule"] == VERDICT_RULE
    assert payload["verdict"]["winner"] == WINNER_TEAM


def test_the_json_has_the_numbers_of_every_run_and_unit(tmp_path) -> None:
    """El fichero de datos lleva cada ejecución con sus números y sus unidades."""
    measurement = _three_tasks([True, False, False], [True, True, False])

    _markdown_path, json_path = write_report(measurement, tmp_path, verdict(measurement))
    payload = json.loads(json_path.read_text(encoding="utf-8"))

    assert payload["experiment"] == "ab-composicion"
    assert payload["model"] == MODEL
    assert payload["response_format"] == RESPONSE_FORMAT
    assert payload["price_per_million_tokens"] == PRICE
    assert payload["repair_budget"] == BUDGET
    assert payload["repeats"] == 1
    assert payload["fixtures_version"] == FIXTURES_VERSION
    assert payload["generated_at"] == GENERATED_AT.isoformat()
    assert payload["workspaces_dir"] == WORKSPACES_DIR
    assert payload["tasks"][0]["criteria"] == [CRITERION]
    team_run = payload["tasks"][0]["modes"][TEAM_CONTRACT_MODE]["runs"][0]
    assert team_run["passed"] is True
    assert team_run["attempts"] == 1
    assert team_run["retries"] == 0
    assert team_run["tokens"] == {"input": 100, "output": 50, "total": 150}
    assert team_run["cost"] == 0.000023
    assert team_run["duration_seconds"] == 2.0
    assert team_run["files"] == ["sumar.py"]
    assert team_run["reason"] is None
    assert team_run["criteria"] == [{"criterion": CRITERION, "passed": True, "log": ""}]
    assert team_run["units"] == [
        {
            "unit_id": "u1",
            "agent_id": "ag-1",
            "status": "entregada",
            "attempts": 1,
            "reason": None,
        }
    ]
    assert payload["tasks"][0]["modes"][SINGLE_AGENT_MODE]["members"] == ["ag-1"]
    assert payload["totals"][SINGLE_AGENT_MODE]["runs"] == 3


def test_the_report_declares_what_the_experiment_cannot_conclude(tmp_path) -> None:
    """El informe declara sus límites, y los declara los dos ficheros."""
    measurement = _three_tasks([True, False, False], [True, True, False])

    markdown_path, json_path = write_report(measurement, tmp_path, verdict(measurement))
    text = markdown_path.read_text(encoding="utf-8")
    payload = json.loads(json_path.read_text(encoding="utf-8"))

    assert "NO puede concluir" in text
    assert len(NOT_CONCLUDED) == 10
    for item in NOT_CONCLUDED:
        assert item in text
    assert payload["not_concluded"] == list(NOT_CONCLUDED)


def test_the_report_declares_the_path_rule_of_the_two_modes(tmp_path) -> None:
    """El informe dice que la ruta de los ficheros es la misma regla para los dos modos."""
    measurement = _three_tasks([True, False, False], [True, True, False])

    markdown_path, _json_path = write_report(measurement, tmp_path, verdict(measurement))
    text = markdown_path.read_text(encoding="utf-8")

    assert "La ruta de los ficheros es la misma regla para los dos modos" in text
    assert "sin carpetas" in text
    assert "respeta la lista de ficheros" in text


def test_the_report_explains_the_reason_of_a_failed_run(tmp_path) -> None:
    """El informe legible dice por qué falló cada ejecución, no solo que falló."""
    measurement = _measurement([_task_of("suma", [_failed_call_run()], [_run(passed=True)])])

    markdown_path, _json_path = write_report(measurement, tmp_path, verdict(measurement))
    text = markdown_path.read_text(encoding="utf-8")

    assert "## Detalle por tarea y modo" in text
    assert FAILED_REASON in text
    assert "Motivo del fallo" in _header(text)


def test_the_report_shows_the_state_attempts_and_reason_of_every_unit(tmp_path) -> None:
    """En el modo de equipo el informe dice el estado, los intentos y el motivo de cada unidad."""
    units = [
        UnitMeasurement(unit_id="u1", agent_id="ag-1", status="entregada", attempts=1, reason=None),
        UnitMeasurement(
            unit_id="u2",
            agent_id="ag-2",
            status="escalada",
            attempts=3,
            reason=FAILED_REASON,
        ),
    ]
    run = _run(passed=False, attempts=3, units=units, with_reason=False)
    measurement = _measurement([_task_of("calculadora", [_run(passed=True)], [run])])

    markdown_path, _json_path = write_report(measurement, tmp_path, verdict(measurement))
    text = markdown_path.read_text(encoding="utf-8")

    assert "`u1` · ag-1 · entregada · 1 intento · sin motivo" in text
    assert f"`u2` · ag-2 · escalada · 3 intentos · motivo: {FAILED_REASON}" in text
    assert FAILED_REASON in _row(text, "calculadora", TEAM_CONTRACT_MODE)[11]


def test_the_report_says_a_criterion_was_not_executed_when_the_run_did_not_judge(
    tmp_path,
) -> None:
    """Un modo que no llegó a juzgarse dice «sin ejecutar», no un cero que parezca un fallo."""
    measurement = _measurement([_task_of("suma", [_failed_call_run()], [_run(passed=True)])])

    markdown_path, _json_path = write_report(measurement, tmp_path, verdict(measurement))
    text = markdown_path.read_text(encoding="utf-8")

    assert _row(text, "suma", SINGLE_AGENT_MODE)[5] == "sin ejecutar"
    assert "Criterios: sin ejecutar (la ejecución no llegó a juzgarse)" in text
    assert _row(text, "suma", TEAM_CONTRACT_MODE)[5] == "1.0/1"


def test_the_criteria_cell_marks_the_repetitions_that_did_not_judge(tmp_path) -> None:
    """Con repeticiones mixtas, la celda dice en cuántas no se llegó a juzgar."""
    measurement = _measurement(
        [_task_of("suma", [_failed_call_run(), _run(passed=True)], [_run(passed=True)])],
        repeats=2,
    )

    markdown_path, _json_path = write_report(measurement, tmp_path, verdict(measurement))
    text = markdown_path.read_text(encoding="utf-8")

    assert _row(text, "suma", SINGLE_AGENT_MODE)[5] == "1.0/1 (sin ejecutar en 1 de 2)"


def test_the_criteria_cell_shows_the_numbers_of_its_own_mode(tmp_path) -> None:
    """Cada fila lleva los criterios pasados de su modo, no los del otro."""
    measurement = _measurement([_task("suma", [True], [False])])

    markdown_path, _json_path = write_report(measurement, tmp_path, verdict(measurement))
    text = markdown_path.read_text(encoding="utf-8")

    assert _row(text, "suma", SINGLE_AGENT_MODE)[5] == "1.0/1"
    assert _row(text, "suma", TEAM_CONTRACT_MODE)[5] == "0.0/1"


def test_the_report_warns_when_a_run_spent_no_tokens_with_an_attempt(tmp_path) -> None:
    """El informe avisa de que un cero de tokens con intentos puede ser una llamada pagada."""
    measurement = _measurement([_task_of("suma", [_failed_call_run()], [_run(passed=True)])])

    markdown_path, _json_path = write_report(measurement, tmp_path, verdict(measurement))
    text = markdown_path.read_text(encoding="utf-8")

    assert ZERO_TOKENS_WARNING in text
    assert text.count("**Aviso**") == 1
    assert _row(text, "suma", SINGLE_AGENT_MODE)[8] == "0.0"
    assert _row(text, "suma", TEAM_CONTRACT_MODE)[8] == "150.0"

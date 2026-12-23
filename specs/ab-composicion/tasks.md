# Tasks — Feature #15 `ab-composicion`

> El `implementer` marca `[x]` cada task al completarla. El `reviewer` rechaza si queda alguna `[ ]`
> sin justificación documentada.
>
> Orden sugerido: fixtures (T1–T3) → base en memoria (T4) → barra común y medidas (T5) → modo (a)
> (T6–T7) → modo (b) (T8–T9) → experimento (T10) → informe (T11–T12) → comando (T13–T14) →
> tests (T15–T20) → informe real (T21) → verificación (T22–T26).
>
> **Precondiciones**: ninguna. La feature **no toca el producto** (ni `src/`, ni `tests/` de los
> módulos existentes, ni `alembic/`, ni `openapi.yaml`) y no depende de ninguna feature
> `in_progress`.
>
> Regla de oro: **el experimento reutiliza el producto, no lo reimplementa**. `compose_team`,
> `CreateContract`, `LaunchExecution`, `RunExecution`, `GetExecution`, `LlmAgentRunner`,
> `ShellCriterionVerifier`, los repositorios SQLAlchemy y las reglas puras de reparación se **usan**.
> Si crees que falta una costura en `src/coetus/`, para y avisa: es una decisión de diseño, no de
> implementación.

## Fixtures

- [x] T1 — Crear `scripts/ab_composicion/__init__.py` (docstring del paquete, sin lógica) y
  `scripts/ab_composicion/fixtures.py` con `FIXTURES_VERSION = "1"`, los tipos `UnitFixture` (`id`,
  `title`, `level`, `artifacts`, `depends_on`, `criterion`), `InterfaceFixture` (`signature`,
  `produces`, `consumes`, `artifact`) y `TaskFixture` (`id`, `title`, `difficulty`, `statement`,
  `required_profile`, `criticity`, `units`, `interfaces`, `criteria`) como `@dataclass(frozen=True)`,
  con las propiedades `files` (unión de los artefactos de sus unidades) y `criterion_text`
  (`" && ".join(self.criteria)`), los dos errores del experimento (`UnknownTaskError` y
  `MissingLevelError`, que llevan el id de la tarea y el nivel en su mensaje) y la constante
  `CATALOG: tuple[Agent, ...]` con los agentes del experimento (perfiles fijos, arquetipos de
  `VALID_ARCHETYPES`, ids estables). Cubre: R35.
- [x] T2 — Añadir a `scripts/ab_composicion/fixtures.py` la constante `TASKS: tuple[TaskFixture, ...]`
  con **las seis tareas del diseño** (`suma`, `calculadora`, `iban`, `notas`, `login`, `csv`), cada una
  con su `statement` (el enunciado de la tabla del `design.md` §5), su `required_profile`, su
  `criticity`, sus unidades con nivel/artefactos/dependencias/criterio, sus interfaces y sus
  `criteria` (los comandos de la barra común, con `python3`). El catálogo y los perfiles requeridos
  tienen que hacer que **cada tarea componga un equipo que cubra los niveles que sus unidades
  declaran** (lo comprueba T15 y lo comprueba el comando en T9). Cubre: R13, R14, R35, R36.
- [x] T3 — Añadir a `scripts/ab_composicion/fixtures.py` el helper
  `def find_tasks(ids: Sequence[str]) -> tuple[TaskFixture, ...]` que devuelve las tareas pedidas y
  lanza `UnknownTaskError` con los ids desconocidos y los disponibles si alguno no existe. Cubre: R2.

## Base en memoria

- [x] T4 — Crear `scripts/ab_composicion/database.py` con `SQLITE_URL = "sqlite+aiosqlite:///:memory:"`,
  `async def create_in_memory_database() -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]` (motor
  con `create_async_engine(SQLITE_URL)` y factoría con el `create_session_factory` del producto),
  `async def create_schema(engine: AsyncEngine) -> None` (`Base.metadata.create_all` con los modelos
  de los cuatro módulos importados, como hace `tests/conftest.py`) y
  `async def seed_catalog_and_task(session_factory, fixtures: Sequence[TaskFixture]) -> None` que
  guarda el catálogo con `SQLAlchemyAgentRepository.save` y cada tarea con
  `SQLAlchemyTaskRepository.save` (`Task` con `id=fixture.id`, `text=fixture.statement`,
  `title=fixture.title`, su perfil, su criticidad, `PENDING_STATUS`, `needs_review=False`,
  `confidence=1.0` y timestamps UTC). Cubre: R5.

## La barra común y las medidas

- [x] T5 — Crear `scripts/ab_composicion/measurement.py` con los nombres de los modos
  (`SINGLE_AGENT_MODE = "single_agent"`, `TEAM_CONTRACT_MODE = "team_contract"`), los DTOs
  `CriterionMeasurement`, `UnitMeasurement`, `RunMeasurement` (con la propiedad `passed`),
  `ArmMeasurement`, `TaskMeasurement` y `ExperimentMeasurement` (`@dataclass(frozen=True)`, solo datos
  primitivos) y la función
  `async def judge(verifier: CriterionVerifier, workspace: str, criteria: Sequence[str]) -> list[CriterionMeasurement]`
  que ejecuta **todos** los criterios con el verificador recibido y devuelve una entrada por criterio
  con su log. `judge` es el único camino de juicio de los dos modos. **Sin importar los modos** (si no,
  habría un ciclo `experiment → single_agent → experiment`). Cubre: R18, R19, R25.

## El modo de un solo agente

- [x] T6 — Crear `scripts/ab_composicion/single_agent.py` con
  `NO_SECOND_AGENT_REASON = "el modo de un solo agente no tiene un segundo agente a quien cambiar"` y
  `async def run_single_agent(task, agent, runner, verifier, workspace_root, workspace, repair_budget) -> ArmMeasurement`:
  un único `AgentContext` (`unit_id=f"{task.id}-completa"`, `title=task.statement`, `agent_id=agent.id`,
  `artifacts=list(task.files)`, `criterion=task.criterion_text`, `interfaces=[]`) y el bucle de
  intentos que **reutiliza** `judge` (T5), `UnitAttempt`, `budget_exhausted`, `next_level`,
  `ORIGINAL_ATTEMPT`, `RETRY_WITH_CONTEXT` y los motivos `AGENT_FAILED_REASON`,
  `CRITERION_FAILED_REASON` y `BUDGET_EXHAUSTED_REASON`: primer intento original; si el runner lanza,
  intento fallido con `f"{AGENT_FAILED_REASON}: {exc}"` y **parada**; si no, se suma el uso, se juzga,
  y si no pasa: presupuesto agotado → parada con `BUDGET_EXHAUSTED_REASON`; `next_level` distinto de
  `RETRY_WITH_CONTEXT` → parada con `NO_SECOND_AGENT_REASON`; y si no, siguiente intento `n1` con el
  log de los criterios fallidos en `previous_error`. Mide intentos, reintentos, tokens, coste, tiempo,
  ficheros escritos, el resultado de cada criterio y el motivo de la parada. Cubre: R6, R7, R9, R10,
  R11, R12, R18, R19, R20, R21, R22, R23, R24, R25.
- [x] T7 — Añadir a `scripts/ab_composicion/single_agent.py` el helper
  `def hard_agent(required: RequiredProfile, catalog: Sequence[Agent]) -> Agent` que devuelve el
  agente que la composición real asigna al nivel `hard` (leyendo los `CandidateScore` con `selected`
  de `compose_team`) y lanza `MissingLevelError` (de `fixtures.py`) si nadie lo cubre. Cubre: R8, R16.

## El modo de equipo con contrato

- [x] T8 — Crear `scripts/ab_composicion/team_contract.py` con el helper
  `def assign_units(task: TaskFixture, evaluated: Sequence[CandidateScore]) -> dict[str, str]` que
  devuelve el agente elegido por la composición para cada nivel
  (`{score.level: score.agent_id for score in evaluated if score.selected}`) y lanza
  `MissingLevelError(task.id, level)` (de `fixtures.py`) si una unidad declara un nivel que la
  composición no cubrió. Cubre: R15, R16.
- [x] T9 — Añadir a `scripts/ab_composicion/team_contract.py` la función
  `async def run_team_contract(task, session_factory, runner, verifier, workspace_root, workspace, price_per_million_tokens, repair_budget, allowed_commands) -> ArmMeasurement`
  con el flujo real del producto: `compose_team(task.required_profile, list(CATALOG))`; `assign_units`;
  `SQLAlchemyTeamRepository(session).save(team, task.id)`;
  `CreateContract(task_reader=TaskReadAdapter(session), team_reader=TeamReadAdapter(session),
  contract_repository=SQLAlchemyContractRepository(session), event_bus=InMemoryEventBus())` con las
  unidades e interfaces de la fixture convertidas a `UnitDraft` / `InterfaceDraft`;
  `LaunchExecution(contract_repository, execution_repository, price_per_million_tokens).execute(contract_id, workspace)`;
  `RunExecution(...)` con `ReserveArtifact`, `DeliverUnit`, el `runner` y el `verifier` recibidos,
  `commit_fn=session.commit`, `TaskReadAdapter`, `AgentCatalogAdapter`, `repair_budget`,
  `repair_global_budget=repair_budget`, `max_tokens=0` y `allowed_commands`;
  `GetExecution(execution_repository, price_per_million_tokens)` para leer el resultado; y `judge`
  (T5) para la barra común. Devuelve el `ArmMeasurement` con los miembros del equipo, los intentos,
  reintentos, tokens, coste, tiempo, ficheros escritos, el resultado de cada criterio y el
  `UnitMeasurement` de cada unidad (agente, estado, intentos y motivo). Cubre: R5, R6, R13, R14,
  R17, R18, R19, R22, R23, R24, R25, R26, R39.

## El experimento

- [x] T10 — Crear `scripts/ab_composicion/experiment.py` con la clase `Experiment` y el constructor del
  diseño (`runner`, `verifier`, `session_factory`, `workspace_root`, `model`, `base_url`,
  `response_format`, `price_per_million_tokens`, `repair_budget`, `allowed_commands`,
  `fixtures_version`, `clock`, `timer`) y
  `async def run(self, tasks: Sequence[TaskFixture] = TASKS, repeats: int = 1) -> ExperimentMeasurement`:
  siembra el catálogo y las tareas una vez, y por tarea y repetición ejecuta los dos modos en
  workspaces distintos (`f"{task.id}/single_agent/r{n}"` y `f"{task.id}/team_contract/r{n}"`),
  midiendo el tiempo de pared con `timer` y componiendo la cabecera de la medida con `clock`. Cubre:
  R1, R3, R5, R6, R18, R19, R22, R23, R24, R27, R32.

## El informe

- [x] T11 — Crear `scripts/ab_composicion/report.py` con `WINNER_TEAM`, `WINNER_SINGLE`, `WINNER_TIE`,
  `VERDICT_RULE`, la constante `NOT_CONCLUDED: tuple[str, ...]` con los **nueve** límites del
  `design.md` §13, el DTO `Verdict` (`winner`, `tasks_passed`, `tasks_total`, `sentence`) y
  `def verdict(measurement: ExperimentMeasurement) -> Verdict` que deriva el ganador y la frase con
  las tres plantillas del diseño (§10). Una tarea cuenta como pasada por un modo solo si pasa en
  **todas** sus repeticiones. Cubre: R29, R30, R31, R32.
- [x] T12 — Añadir a `scripts/ab_composicion/report.py`
  `def render_markdown(measurement, verdict) -> str` (cabecera con modelo, formato, versión de las
  fixtures, precio, presupuesto, repeticiones, marca de tiempo, workspaces y criterios; «Qué se mide y
  con qué regla»; la tabla por tarea y modo; el agregado; el veredicto; «Lo que este experimento NO
  puede concluir»; y la trazabilidad) y
  `def write_report(measurement, report_dir, verdict) -> tuple[Path, Path]` que escribe
  `ab_composicion.md` y `ab_composicion.json` con la estructura del diseño (§10, incluidos
  `not_concluded`, `verdict`, `tasks` con cada ejecución y `totals`) y devuelve las dos rutas. Cubre:
  R22, R23, R24, R25, R26, R27, R28, R33, R34.

## El comando

- [x] T13 — Crear `scripts/ab_composicion/__main__.py` con `DEFAULT_REPORT_DIR = Path("progress")`,
  `def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace` (`--tasks`, `--repeats` por
  defecto 1, `--report-dir` por defecto `progress`, `--workspaces-dir`), la inserción de `src/` en
  `sys.path` como hace `scripts/export_openapi.py`, y
  `def build_experiment(settings: Settings, workspaces_dir: str) -> Experiment` que cablea los
  adaptadores **reales** (`LlmAgentRunner` y `ShellCriterionVerifier` con el mismo `workspaces_dir`,
  `create_in_memory_database`, `InMemoryEventBus`) y rellena la cabecera desde `Settings`. Cubre: R4,
  R5, R19, R20, R28.
- [x] T14 — Añadir a `scripts/ab_composicion/__main__.py`
  `async def main(argv: Sequence[str] | None = None, experiment: Experiment | None = None) -> Path`:
  lee los argumentos, resuelve las tareas con `find_tasks` (T3), crea un directorio temporal
  (`tempfile.mkdtemp(prefix="ab-composicion-")`) cuando no se indica `--workspaces-dir` y lo **borra**
  al terminar, construye el experimento (o usa el inyectado), ejecuta, deriva el veredicto, escribe el
  informe con `write_report` y devuelve la ruta del informe legible. Con
  `if __name__ == "__main__": asyncio.run(main())`. Cubre: R1, R2, R3, R4, R5, R6.

## Tests

- [x] T15 — Crear `tests/scripts/__init__.py` y `tests/scripts/test_ab_composicion_fixtures.py` con
  `test_the_sample_has_six_tasks_of_varied_difficulty` (seis tareas y al menos tres dificultades
  distintas), `test_every_task_declares_units_with_artifacts_dependencies_and_a_criterion`,
  `test_the_files_of_a_task_are_the_union_of_its_units`,
  `test_every_task_composes_a_team_that_covers_its_units` (con `compose_team` real y el catálogo, sin
  red), `test_a_task_whose_level_is_not_covered_stops_with_its_name_and_level`,
  `test_every_task_builds_a_valid_contract` (construye el `Contract` real: dueño único, dependencias
  conocidas y sin ciclos, interfaces con artefacto de la unidad que las produce) y
  `test_every_criterion_starts_with_an_allowed_interpreter` (con `check_criterion` y
  `DEFAULT_ALLOWED_COMMANDS`). Cubre: R13, R14, R15, R16, R35, R36, R39.
- [x] T16 — Crear `tests/scripts/test_ab_composicion_single_agent.py` con los dobles a nivel de módulo
  (`FakeAgentRunner` que registra los contextos y escribe sus artefactos, `FakeCriterionVerifier`
  configurable por comando y `RecordingAgentRunner` con uso fijo) y los tests
  `test_gives_the_agent_the_whole_task_and_every_file_of_the_task`,
  `test_the_single_agent_has_no_declared_interfaces`,
  `test_the_single_agent_is_the_one_the_composition_assigns_to_hard`,
  `test_the_agent_writes_in_its_own_workspace`,
  `test_judges_the_task_with_the_criteria_of_the_task`,
  `test_retries_with_the_criterion_log_in_the_context`,
  `test_stops_with_the_budget_reason_when_the_budget_is_exhausted`,
  `test_stops_with_its_reason_when_the_policy_would_change_the_agent`,
  `test_a_failed_agent_call_is_recorded_and_not_retried`,
  `test_records_the_attempts_the_retries_the_tokens_the_cost_and_the_time` y
  `test_records_the_result_of_every_criterion`. Cubre: R6, R7, R8, R9, R10, R11, R12, R18, R19, R20,
  R21, R22, R23, R24, R25.
- [x] T17 — Crear `tests/scripts/test_ab_composicion_team_contract.py` con SQLite en memoria
  (`create_in_memory_database`, `create_schema`, `seed_catalog_and_task`) y los dobles de T16:
  `test_composes_the_team_with_the_pure_composition`,
  `test_assigns_every_unit_to_the_member_that_covers_its_level`,
  `test_builds_the_contract_of_the_fixture` (unidades, artefactos, dependencias, interfaces y
  criterios tal cual), `test_runs_the_contract_with_the_product_execution_task` (la unidad con el
  criterio fallido queda registrada con su motivo y sus intentos),
  `test_records_each_unit_status_attempts_and_reason`,
  `test_judges_the_task_with_the_criteria_of_the_task`,
  `test_the_two_modes_use_different_workspaces`,
  `test_records_the_tokens_the_cost_and_the_time` y
  `test_stores_the_contract_and_the_execution_in_the_in_memory_database`. Cubre: R5, R6, R13, R14,
  R15, R17, R18, R19, R22, R23, R24, R25, R26, R39.
- [x] T18 — Crear `tests/scripts/test_ab_composicion_report.py` con medidas sintéticas construidas a
  mano (sin llamar al modelo): `test_writes_the_markdown_and_the_json_in_the_given_directory`,
  `test_the_report_declares_the_model_the_format_the_fixtures_version_the_price_the_budget_the_time_the_workspaces_and_the_criteria`,
  `test_the_report_has_the_detail_per_task_and_the_aggregate`,
  `test_the_verdict_says_the_team_wins_when_it_passes_more_tasks`,
  `test_the_verdict_says_they_tie_when_both_pass_the_same_tasks`,
  `test_the_verdict_says_the_single_agent_wins_when_it_passes_more_tasks`,
  `test_a_task_counts_as_passed_only_if_every_repetition_passes`,
  `test_the_verdict_is_derived_from_the_numbers_and_not_written_by_hand` (dos medidas distintas dan
  dos frases distintas), `test_the_json_has_the_numbers_of_every_run_and_unit` y
  `test_the_report_declares_what_the_experiment_cannot_conclude`. Cubre: R22, R23, R24, R25, R26,
  R27, R28, R29, R30, R31, R32, R33, R34.
- [x] T19 — Crear `tests/scripts/test_ab_composicion_cli.py` con el experimento inyectado (dobles de
  T16 y SQLite en memoria): `test_the_command_runs_every_task_of_the_fixture_in_the_two_modes`,
  `test_the_command_limits_the_run_to_the_requested_tasks`,
  `test_the_command_rejects_an_unknown_task_id`,
  `test_the_command_repeats_every_task_the_requested_times`,
  `test_the_command_writes_the_report_where_it_is_told`,
  `test_the_command_leaves_no_temporary_directory_behind` (sin `--workspaces-dir` el directorio
  temporal no queda), `test_the_default_wiring_uses_the_real_adapters` (`isinstance` de
  `LlmAgentRunner` y `ShellCriterionVerifier`, **sin ejecutarlos**),
  `test_the_default_wiring_takes_the_model_from_the_settings` y
  `test_the_default_database_is_sqlite_in_memory`. Cubre: R1, R2, R3, R4, R5, R6, R19, R20, R28.
- [x] T20 — Crear `tests/scripts/test_ab_composicion_scope.py` con
  `test_the_experiment_reuses_the_product_pieces` (el paquete importa `compose_team`, `CreateContract`,
  `LaunchExecution`, `RunExecution`, `GetExecution`, `budget_exhausted` y `next_level`),
  `test_the_experiment_does_not_reimplement_the_affinity` (ningún fichero de `scripts/ab_composicion/`
  contiene `ARCHETYPE_RELATIONS`, `AFFINITY_WEIGHTS` ni `ARCHETYPE_PAIRS`),
  `test_the_experiment_does_not_call_the_classifier` (ni `LlmTaskClassifier` ni el puerto
  `TaskClassifier`), `test_the_experiment_does_not_wire_the_api` (ningún fichero importa
  `coetus.*.infrastructure.presentation`) y
  `test_the_tests_of_the_experiment_do_not_use_the_network_or_processes` (ningún fichero de
  `tests/scripts/` importa `httpx`, `subprocess`, `LlmAgentRunner` ni `ShellCriterionVerifier`).
  Cubre: R21, R37, R38, R39.

## Informe real y verificación

- [x] T21 — Ejecutar el experimento de verdad (`python -m scripts.ab_composicion`) con el modelo
  configurado, y dejar `progress/ab_composicion.md` y `progress/ab_composicion.json` con el resultado
  **real**: sin retocar números y sin adornar la conclusión. Si el equipo no gana o empata, se deja
  dicho tal cual (es el resultado, no un problema). Anotar en `progress/impl_ab-composicion.md` la
  fecha, el modelo, el coste y las incidencias de la ejecución. Cubre: R1, R29, R30, R31, R33, R34.
  **Hecho** con `python -m scripts.ab_composicion --repeats 2` sobre la muestra con la tarea grande
  (7 tareas × 2 repeticiones × 2 modos = 28 ejecuciones, 42 827 tokens, 0.006425 USD, 3:01 de reloj;
  2026-12-15 21:37 UTC). Resultado real: **gana el agente solo, 6 de 7 tareas frente a 4 de 7 del
  equipo con contrato**; por tamaño, las seis pequeñas dan agente solo 6/6 frente a equipo 4/6 y la
  grande (`gestor`, 8 unidades) **empata: los dos modos fallan la barra** (ver
  `progress/impl_ab-composicion.md`).
  **Actualización (2026-12-22):** el comando se ha vuelto a ejecutar después con otros modelos, así que
  el informe **vigente** en `progress/ab_composicion.md` es otra pasada (`deepseek/deepseek-v4.1-flash`,
  2026-12-21: «gana el agente solo **7 de 7** frente a 6 de 7 del equipo»). La **dirección del resultado
  no cambia** con ninguno de los motores probados. La anotación de arriba queda como la primera pasada
  de referencia (gpt-4o-mini).
- [x] T22 — `./init.sh` en verde y la suite completa (los tests de `tests/scripts/` nuevos y **ningún**
  test existente tocado). Anotar el número de tests de partida y el final. Cubre: R37.
- [x] T23 — `ruff check src tests alembic scripts` limpio. Cubre: R39.
- [x] T24 — `alembic check` = 0 y `git status --short alembic/versions/` vacío (ninguna migración
  nueva). Cubre: R37.
- [x] T25 — `git diff openapi.yaml` vacío y `tests/layout/test_http_contract.py` +
  `tests/layout/test_openapi.py` verdes sin tocarlos: el experimento no cambia el contrato HTTP.
  Cubre: R37.
- [x] T26 — Escribir `progress/impl_ab-composicion.md` con el mapa de trazabilidad `R<n> → test` (los
  39 requirements) y la nota de las decisiones que se hayan desviado del diseño. Cubre: R1–R39.

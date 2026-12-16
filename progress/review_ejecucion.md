# Review — feature #5 `ejecucion`

**Veredicto:** APPROVED

> Feature #5 (`ejecucion`, `in_progress` en `feature_list.json`; #1–#4 en `done`).
> Spec `specs/ejecucion/{requirements,design,tasks}.md` (R1–R43, T1–T47).
> No me he fiado de `progress/impl_ejecucion.md`: he abierto los tests, leído los asertos,
> inspeccionado el adaptador y ejecutado yo mismo todo lo de abajo. **No he editado nada** y
> **no he hecho `git commit`**.

## Comandos ejecutados (salida real, esta pasada)

| Comando | Resultado |
|---|---|
| `./init.sh` | verde, `0` `[FAIL]`; termina `[OK] Entorno listo. Puedes empezar a trabajar.` |
| `pytest tests/ -q` | `383 passed, 1 warning in 2.36s` |
| `ruff check src tests alembic` | `All checks passed!` (exit 0) |
| `alembic upgrade head` | exit 0; `0001_arranque -> 0002_contrato -> 0003_ejecucion` |
| `alembic check` | **`No new upgrade operations detected.` (exit 0)** |
| `alembic downgrade 0002_contrato && alembic upgrade head` | ida y vuelta sin errores (exit 0) |
| `python scripts/export_openapi.py` ×2 + `md5` | `230619e2…` las dos veces ⇒ **idempotente** |
| `git diff --stat openapi.yaml` | `542 insertions(+), 0 deletions(-)` |
| `git diff openapi.yaml \| grep -c "^-[^-]"` | `0` ⇒ ninguna ruta/método/respuesta existente tocada |

## Verificación de los puntos calientes

1. **Aislamiento del contexto (R13/R14).** `LlmAgentRunner._context_payload`
   (`llm_agent_runner.py:104-125`) solo serializa `unit_id`, `title`, `agent_id`, `artifacts`,
   `criterion` y las `interfaces` de esa unidad. `AgentContext` (`agent_context.py:9-18`) **no
   tiene ningún campo** para las demás unidades ni el contrato: lo comprueba
   `test_agent_context.py::test_has_no_field_for_the_other_units_nor_the_contract` (asertos sobre
   `set(dataclasses.asdict(context))`) y `::test_does_not_carry_anything_from_the_other_units`
   (marcadores `unidad u2/u3`, `a-u2/u3`, `src/u2/u3.py`, `criterio de u2/u3`, `"unidades"`,
   `"contrato"`). El cuerpo real de la petición lo lee
   `test_llm_agent_runner.py::test_the_request_carries_only_the_context_of_that_unit`
   (`json.loads(calls[0].content)`, y `"src/u2.py"`/`"unidad u2"` fuera). Y en el caso de uso,
   `test_run_execution.py::test_the_agent_only_sees_its_own_unit_and_its_interfaces` asierta sobre
   `str(second)`. ✔
2. **Escribir fuera se rechaza sin escribir NADA (R16/R17).** `llm_agent_runner.py:157-160`
   valida **todas** las rutas (`context.assert_can_write` + `resolve_artifact_path`) en un primer
   bucle y solo **después** escribe en el segundo (162-166). Los tests asertan que
   `tmp_path/WORKSPACE` **no existe** tras el rechazo: `test_a_foreign_file_writes_nothing`,
   `test_a_path_that_escapes_writes_nothing` (`../../fuera.py`), `test_an_absolute_path_writes_nothing`
   (`/tmp/fuera.py`). `".."` a secas también se rechaza (`workspace_paths.py:14`,
   `test_agent_context.py::TestResolveArtifactPath` parametriza `".."`). ✔
3. **El criterio es el código de salida (R19/R20/R23/R24).** `shell_criterion_verifier.py:55,64-68`:
   `passed = returncode == 0`; log = `stdout+stderr` o `f"el criterio salió con código {returncode}"`;
   `wait_for` con tiempo límite → `CRITERION_TIMEOUT_LOG`. **Nunca lanza**: comando inexistente
   (`test_an_unknown_command_does_not_raise`) y `cwd` inexistente
   (`test_a_missing_workspace_does_not_raise`) son resultados con log. `create_subprocess_shell`
   corre en `tmp_path` y `grep` confirma que **es el único test de la suite que lanza procesos**
   (los demás hits de `subprocess` en `tests/` son listas de nombres prohibidos). ✔
4. **Dependencia no entregada (R26) y unidad ya entregada (R18).**
   `test_a_missing_dependency_does_not_ask_the_agent`: con `u1` en rojo, `runner.contexts == ["u1"]`
   y `u2`/`u3` fallan con `DEPENDENCY_BLOCKED_REASON: …` sin llamar al agente.
   `test_an_already_delivered_unit_is_not_asked_again`: `contexts == ["u2","u3"]`, `u1` queda
   `entregada` sin reservarla. ✔
5. **Un resultado por unidad (R28), motivo no vacío (R29), commit por unidad (R30), cierre (R27).**
   Dominio: `execution.py:66-75` (`DuplicateUnitOutcomeError`/`UnknownUnitError`), `unit_outcome.py:31-37`
   (`EmptyFailureReasonError`), `execution.py:85-103` (`finish()` → `completada` solo si
   `delivered == set(unit_ids)`). Persistencia: `UNIQUE (execution_id, unit_id)` + `mark_running`/`finish`
   guardados. `test_commits_after_every_unit` asierta el diario **exacto** de commits (uno tras arrancar
   y uno por unidad, más el de cierre). ✔
6. **Arquitectura.** Verificado con `grep`, no solo con los tests: `domain/` y `application/` de
   `execution` **no** importan `httpx`, `subprocess`, `sqlalchemy`, `structlog` ni `logging`; los
   **únicos** ficheros de `execution` que usan red/procesos son
   `infrastructure/adapters/llm_agent_runner.py` (httpx) y
   `infrastructure/adapters/shell_criterion_verifier.py` (`asyncio.create_subprocess_shell`, sin
   `import subprocess`). El dominio no importa de `infrastructure/` ni de `application/`; la
   aplicación no importa de `infrastructure/`. Los tests de layout (T45) lo afirman. ✔
7. **Contrato HTTP existente intacto y rutas de `executions` exactas.**
   `test_http_contract.py::test_the_existing_http_contract_is_frozen` (EXISTING_PAIRS intacto) y
   `test_the_execution_routes_do_not_collide_with_the_existing_ones`
   (`executions == {("POST","/api/v1/executions"), ("GET","/api/v1/executions/{execution_id}")}`);
   `test_executions_routes.py::TestExecutionsRouterScope` confirma que el router solo declara
   GET/POST. `test_contracts_routes.py` (de la #4) sigue verde. ✔
8. **Migración `0003_ejecucion`.** `down_revision = "0002_contrato"` (`0003_ejecucion.py:12`);
   `upgrade`/`downgrade` sin errores; `alembic/env.py:21` **sí** importa
   `coetus.execution.infrastructure.persistence.models`, así que **`alembic check` sale 0**
   (el defecto de la #4 no se repite). Modelo y migración coinciden. ✔
9. **Trazabilidad dura R1–R43:** abajo, con el test concreto y el aserto clave. ✔
10. **47 tasks en `[x]`** (`grep -c "^- \[x\]"` = 47; `0` en `[ ]`). ✔
11. **`CHECKPOINTS.md` C1–C24:** abajo. ✔
12. **Ejecutado por mí:** tabla de arriba. ✔
13. **Ningún test sale a la red:** un barrido `ast` sobre `tests/` confirma que **todos** los
    `httpx.AsyncClient`/`Client` llevan `transport=` (`MockTransport`); los HTTP usan
    `ASGITransport`; la suite tarda 2.36 s. ✔

## Trazabilidad requirements ↔ tests

- R1: [x] `test_launch_execution.py::test_creates_a_pending_execution_with_the_plan_in_dependency_order`; `test_executions_routes.py::test_creates_the_execution_and_schedules_it` (202 + id)
- R2: [x] `test_launch_execution.py::test_an_unknown_contract_is_not_persisted` (`executions.saved == []`); `test_executions_routes.py::test_returns_404_when_the_contract_does_not_exist`
- R3: [x] `test_workspace_path.py::test_rejects_empty_absolute_or_escaping_names`; `test_launch_execution.py::test_an_invalid_workspace_is_not_persisted` (`["", "   ", "/tmp/fuera", "../fuera"]` → `saved == []`); `test_executions_routes.py::test_returns_422_when_the_workspace_is_invalid`
- R4: [x] `test_creates_a_pending_execution_with_the_plan_in_dependency_order` (`unit_ids == ["u1","u2","u3"]`); `test_the_plan_is_the_same_every_time`; `test_execution_repository.py::test_saves_and_reconstructs_the_aggregate`
- R5: [x] `test_dependency_order.py::TestPurity::test_the_service_is_synchronous` + `::test_the_module_does_not_import_frameworks_or_logging`; `test_launch_execution.py::test_does_not_import_network_or_processes`
- R6: [x] `test_dependency_order.py::test_resolves_a_tie_by_declaration_order`, `::test_is_deterministic`, `::test_keeps_the_declaration_order_of_independent_units`
- R7: [x] `test_executions_routes.py::test_creates_the_execution_and_schedules_it` (encola el id y `real_background_calls == []`)
- R8: [x] `test_run_execution.py::test_runs_the_plan_in_order_and_delivers_every_unit` (`contexts == ["u1","u2","u3"]`), `::test_commits_after_every_unit`
- R9: [x] `test_run_execution.py::test_a_running_execution_is_not_executed_twice` (`contexts == []`, sin eventos, estado sin cambiar); `test_execution_entity.py::test_starting_twice_is_rejected`; `test_execution_repository.py::test_mark_running_wins_only_once`
- R10: [x] `test_run_execution.py::test_an_agent_failure_keeps_the_execution_going` (`artifact_statuses["src/u1.py"] == RESERVED_STATUS`); `::test_an_unavailable_artifact_fails_the_unit_without_asking_the_agent`
- R11: [x] `test_an_unavailable_artifact_fails_the_unit_without_asking_the_agent` (`runner.contexts == []`, motivo `ARTIFACT_UNAVAILABLE_REASON`)
- R12: [x] `test_llm_agent_runner.py::test_makes_exactly_one_request_per_unit` (`len(calls) == 1`); `test_run_execution.py::test_runs_the_plan_in_order_and_delivers_every_unit`
- R13: [x] `test_agent_context.py::test_carries_the_data_of_its_unit`, `::test_carries_only_the_interfaces_its_unit_produces_or_consumes`; `test_run_execution.py::test_the_agent_only_sees_its_own_unit_and_its_interfaces`; `test_llm_agent_runner.py::test_the_request_carries_only_the_context_of_that_unit`
- R14 (**NO DEBE**): [x] `test_agent_context.py::test_does_not_carry_anything_from_the_other_units` (marcadores), `::test_has_no_field_for_the_other_units_nor_the_contract`; `test_llm_agent_runner.py::test_the_request_carries_only_the_context_of_that_unit`
- R15: [x] `test_llm_agent_runner.py::test_writes_the_files_of_the_unit_under_the_workspace` (UTF-8 bajo `workspace_root/workspace`); `test_agent_context.py::test_accepts_its_own_artifact`
- R16 (**NO DEBE**): [x] `test_llm_agent_runner.py::test_a_foreign_file_writes_nothing` (`not (tmp_path/WORKSPACE).exists()`); `test_agent_context.py::test_rejects_a_foreign_artifact_without_touching_state`; `test_run_execution.py::test_a_foreign_file_from_the_agent_fails_the_unit`
- R17 (**NO DEBE**): [x] `test_llm_agent_runner.py::test_a_path_that_escapes_writes_nothing`, `::test_an_absolute_path_writes_nothing`; `test_agent_context.py::TestResolveArtifactPath::test_rejects_absolute_or_escaping_paths`
- R18: [x] `test_run_execution.py::test_an_already_delivered_unit_is_not_asked_again`
- R19: [x] `test_shell_criterion_verifier.py::test_the_command_runs_inside_the_workspace` (lee `marca.txt` del cwd)
- R20: [x] `test_shell_criterion_verifier.py::test_a_command_that_exits_zero_passes`, `::test_a_command_that_fails_carries_its_code_and_its_output`
- R21: [x] `test_run_execution.py::test_delivers_the_units_and_finishes_the_execution`; `test_execution_status.py::TestOutcomeStatus`
- R22: [x] `test_run_execution.py::test_a_red_criterion_does_not_deliver_the_unit` (unidad sigue `PENDING_UNIT_STATUS`, resultado `fallida` con motivo y log); `test_unit_outcome.py::test_a_failed_outcome_needs_a_reason`
- R23: [x] `test_shell_criterion_verifier.py::test_a_silent_failure_logs_the_exit_code` (`log == "el criterio salió con código 3"`)
- R24: [x] `test_shell_criterion_verifier.py::test_a_command_that_exceeds_the_time_limit_fails` (`log == CRITERION_TIMEOUT_LOG`)
- R25: [x] `test_run_execution.py::test_an_agent_failure_keeps_the_execution_going`, `::test_an_unexpected_agent_error_does_not_break_the_run`; `test_llm_agent_runner.py::TestLlmAgentRunnerFailures` (3 tests)
- R26: [x] `test_run_execution.py::test_a_missing_dependency_does_not_ask_the_agent` (`contexts == ["u1"]`, motivo de dependencia)
- R27: [x] `test_execution_entity.py::TestExecutionFinish` (4 tests: completada solo con todo entregado, fallida si falta o falla, sella `finished_at`); `test_run_execution.py::test_runs_the_plan_in_order_and_delivers_every_unit`, `::test_a_red_criterion_does_not_deliver_the_unit`
- R28: [x] `test_execution_entity.py::test_a_second_outcome_for_the_same_unit_is_rejected`; `test_execution_repository.py::test_rejects_a_second_outcome_for_the_same_unit` (UNIQUE)
- R29: [x] `test_unit_outcome.py::test_a_failed_outcome_needs_a_reason`, `::test_an_outcome_without_unit_is_rejected`, `::test_a_delivered_outcome_with_a_reason_is_rejected`; `test_run_execution.py::test_a_failed_unit_always_carries_a_reason`
- R30: [x] `test_run_execution.py::test_commits_after_every_unit` (diario exacto)
- R31: [x] `test_run_execution.py::test_delivers_the_units_and_finishes_the_execution` (`UnitDelivered` por unidad)
- R32: [x] `test_run_execution.py::test_a_red_criterion_does_not_deliver_the_unit` (`CriterionFailed` con su log); `test_execution_events.py::test_carries_the_execution_the_unit_and_its_log`
- R33: [x] `test_delivers_the_units_and_finishes_the_execution` (`ExecutionFinished` con `status/delivered/failed`); `test_execution_events.py::test_carries_the_status_and_the_count_of_units`
- R34: [x] `test_get_execution.py::test_returns_the_status_the_plan_and_every_outcome`, `::test_an_unknown_execution_raises`; `test_executions_routes.py::TestGetExecutionEndpoint` (200 con motivo y log; 404)
- R35: [x] `test_execution_repository.py` (6 tests, SQLite in-memory); `alembic/versions/0003_ejecucion.py`; `alembic upgrade head` + `alembic check` (exit 0, reproducido)
- R36 (**NO DEBE**): [x] `test_run_execution.py::TestRunExecutionContractScope` (2 tests, `_snapshot` de unidades/interfaces/títulos/agentes/artefactos/criterios/dependencias intacto); `test_executions_routes.py::TestExecutionsRouterScope`; `test_execution_scope.py::test_launching_an_execution_does_not_write_the_structure`
- R37 (**NO DEBE**): [x] `test_run_execution.py::TestRunExecutionScope::test_exposes_no_messaging_port_between_units` (firma sin `messages/mailbox/…` + ningún fichero con esos nombres)
- R38: [x] `test_run_execution.py::test_needs_both_ports_and_a_commit_function`; `test_llm_agent_runner.py` (19 tests); `test_execution_scope.py::test_only_the_adapters_use_the_network_or_launch_processes`
- R39: [x] `test_shell_criterion_verifier.py` (8 tests); `test_run_execution.py::test_needs_both_ports_and_a_commit_function`
- R40 (**NO DEBE**): [x] `test_execution_scope.py` (4 tests) + `test_layer_dependencies.py` (3 tests); `test_dependency_order.py::TestPurity`; `test_run_execution.py::test_does_not_import_network_or_processes`; `test_launch_execution.py::test_does_not_import_network_or_processes`
- R41: [x] `test_run_execution.py` (fakes de los dos puertos, sin red ni procesos); `test_executions_routes.py` (fakes + encolado falso)
- R42: [x] `test_shell_criterion_verifier.py` (`tmp_path` + `python -c`; único test que lanza procesos)
- R43 (**NO DEBE**): [x] `test_http_contract.py` (2 tests); `test_contracts_routes.py` intacto y verde

## Tasks completas

T1–T47: **[x]** (47/47). `grep -c "^- \[x\]" specs/ejecucion/tasks.md` = 47; `[ ]` = 0.

## Checkpoints

- C1: [x] `pytest tests/ -q` → `383 passed`
- C2: [x] `./init.sh` verde (exit 0)
- C3: [x] sin `print()` de debug en `src/`
- C4: [x] sin `TODO`/`FIXME` en `src/` ni `tests/`
- C5: [x] sin ficheros temporales sin borrar
- C6: [x] `domain/` de `execution` no importa de `infrastructure/` ni `application/` (grep: NONE)
- C7: [x] `application/` de `execution` no importa de `infrastructure/` (grep: NONE)
- C8: [x] comunicación por puertos locales + adaptadores (los únicos cruces con otros módulos están en `infrastructure/adapters/task_read_adapter.py` y `team_read_adapter.py`, que envuelven los repositorios de `tasks`/`teams`)
- C9: [x] entidades `@dataclass` (`Execution`), VOs y `UnitOutcome`/`AgentContext` `frozen=True`
- C10: [x] las excepciones nuevas heredan de `EntityNotFoundError`/`InvalidStateError`/`ValidationError` del shared kernel
- C11: [x] `AgentRunDTO`, `CriterionResultDTO`, `ExecutionDTO`, `UnitOutcomeDTO` `frozen=True` con datos primitivos
- C12: [x] `LaunchExecution.execute`/`GetExecution.execute` `async`; la query no publica eventos
- C13: [x] `SQLAlchemyExecutionRepository(ExecutionRepository)`; ports `ABC` con `@abstractmethod`
- C14: [x] comandos imperativos, query interrogativa, repo `SQLAlchemy*`; nota: los dos adaptadores nuevos se llaman `LlmAgentRunner`/`ShellCriterionVerifier` (sin sufijo `Adapter`) porque así lo fijan T13/T22/T23 y el design §5.3–5.4, con el precedente de `LlmTaskClassifier`
- C15: [x] los DTOs nuevos llevan sufijo `DTO`
- C16: [x] no se añaden handlers de eventos (N/A)
- C17: [x] logging con `get_logger(__name__)` (adaptadores)
- C18: [x] ni `structlog` ni `logging` en `domain/` ni `application/` (grep: NONE)
- C19: [x] cada `R1`–`R43` tiene al menos un test que lo verifica (tabla de arriba)
- C20: [x] las 47 tasks en `[x]`
- C21: [x] mapa `R<n> → test` documentado en `progress/impl_ejecucion.md` §2
- C22: [x] migración `0003_ejecucion` existe y funciona (upgrade/downgrade/upgrade)
- C23: [x] `alembic upgrade head` sin errores; `alembic check` exit 0
- C24: [x] `openapi.yaml` regenerado e **idempotente** (dos ejecuciones idénticas); diff puramente aditivo

## Hallazgos (no bloqueantes)

1. **C14 — nombre de los adaptadores.** `LlmAgentRunner` y `ShellCriterionVerifier` no llevan el
   sufijo `Adapter` que pide `docs/conventions.md:62`. Lo dejo pasar porque la propia spec fija
   esos nombres (T13/T22/T23, design §5.3–5.4) y existe precedente (`LlmTaskClassifier`, de la #1).
   Si el humano quiere alinearlo, sería un cambio de spec + renombrado, fuera del alcance de la
   revisión.
2. **C8 — acoplamiento heredado de la #4.** `execution/application/interfaces/task_reader.py` y
   `team_reader.py` importan entidades de dominio de `tasks`/`teams`. Es el patrón cross-module
   documentado en `conventions.md` §306 y es **anterior** a esta feature (no lo introduce la #5);
   no afecta a R36–R40.
3. **`_run_unit` captura `Exception`** en la llamada al agente (`run_execution.py:117`). Es
   deliberado (R25: cualquier fallo del agente es el fallo de esa unidad, la ejecución sigue) y
   está cubierto por `test_an_unexpected_agent_error_does_not_break_the_run`.

Sin cambios requeridos. **APPROVED.**

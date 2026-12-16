# Implementación — Feature #5 `ejecucion`

> Mapa `R<n>` → test. Spec: `specs/ejecucion/{requirements,design,tasks}.md` (R1–R43, T1–T47).
> Suite: **383 tests verdes** (252 de partida + 131 nuevos) y `./init.sh` en verde.
> `openapi.yaml` regenerado e idempotente. `alembic upgrade head` y `alembic check` (exit 0) OK.

## 1. Ficheros

**Nuevos (dominio, puro):**

| Fichero | Qué aporta |
|---|---|
| `execution/domain/value_objects/execution_status.py` | `ExecutionStatus` + los cuatro estados |
| `execution/domain/value_objects/outcome_status.py` | `OutcomeStatus` + los dos estados |
| `execution/domain/value_objects/workspace_path.py` | `WorkspacePath` (nombre relativo) |
| `execution/domain/value_objects/agent_context.py` | `AgentContext` + `assert_can_write` |
| `execution/domain/entities/unit_outcome.py` | `UnitOutcome` + las cinco constantes |
| `execution/domain/entities/execution.py` | Agregado `Execution` (plan, resultados, cierre) |
| `execution/domain/services/dependency_order.py` | `order_units` (Kahn estable) |
| `execution/domain/services/agent_context_builder.py` | `build_agent_context` |
| `execution/domain/services/workspace_paths.py` | `resolve_artifact_path` |
| `execution/domain/exceptions/execution.py` | Excepciones nuevas de la ejecución |
| `execution/domain/events/criterion_failed.py` | `CriterionFailed` |
| `execution/domain/events/execution_finished.py` | `ExecutionFinished` |

**Nuevos (aplicación):** `interfaces/{agent_runner,criterion_verifier,execution_repository}.py`,
`exceptions.py`, `dtos/{agent_run_dto,criterion_result_dto,execution_dto}.py`,
`commands/launch_execution.py`, `queries/get_execution.py`, `tasks/run_execution.py`
(+ `tasks/__init__.py`, que el paquete necesita).

**Nuevos (infraestructura):** `repositories/execution_repository.py`,
`adapters/llm_agent_runner.py`, `adapters/shell_criterion_verifier.py`,
`presentation/routes_executions.py`, `alembic/versions/0003_ejecucion.py`.

**Modificados (solo añadiendo, como indica el §2 del design):**
`infrastructure/persistence/models.py`, `presentation/{schemas,deps,exception_handlers}.py`,
`main.py` (cierre `_build_run_execution_fn`, `app.state.run_execution_fn` y el router nuevo),
`config/settings.py`, `.env.example`, `.gitignore` (`.workspace/`), `tests/conftest.py`,
`tests/layout/test_execution_scope.py`, `tests/layout/test_http_contract.py`, `openapi.yaml`.

## 2. Mapa `R<n>` → test

| R | Qué exige | Test |
|---|---|---|
| R1 | `POST /executions` crea en `pendiente` y devuelve 202 con el id | `test_use_cases/test_launch_execution.py::TestLaunchExecution::test_creates_a_pending_execution_with_the_plan_in_dependency_order`; `test_presentation/test_executions_routes.py::TestLaunchExecutionEndpoint::test_creates_the_execution_and_schedules_it` |
| R2 | Contrato inexistente → 404 y ninguna ejecución | `test_launch_execution.py::test_an_unknown_contract_is_not_persisted`; `test_executions_routes.py::test_returns_404_when_the_contract_does_not_exist` |
| R3 | Workspace vacío/absoluto/con escape → 422 y ninguna ejecución | `test_domain/test_workspace_path.py::TestWorkspacePath::test_rejects_empty_absolute_or_escaping_names`; `test_launch_execution.py::test_an_invalid_workspace_is_not_persisted`; `test_executions_routes.py::test_returns_422_when_the_workspace_is_invalid` |
| R4 | El plan son los ids en orden de dependencias, persistido | `test_launch_execution.py::test_creates_a_pending_execution_with_the_plan_in_dependency_order`, `::test_the_plan_is_the_same_every_time`; `test_infrastructure/test_execution_repository.py::test_saves_and_reconstructs_the_aggregate` |
| R5 | El orden se calcula con una función pura | `test_domain/test_dependency_order.py::TestPurity::test_the_service_is_synchronous`, `::test_the_module_does_not_import_frameworks_or_logging`; `test_launch_execution.py::TestLaunchExecutionScope::test_does_not_import_network_or_processes` |
| R6 | Orden determinista (empate por declaración) | `test_dependency_order.py::TestOrderUnits::test_resolves_a_tie_by_declaration_order`, `::test_is_deterministic`, `::test_keeps_the_declaration_order_of_independent_units` |
| R7 | Tarea de fondo fuera del request; 202 sin esperar | `test_executions_routes.py::test_creates_the_execution_and_schedules_it` (encola el id y la tarea real **no** corre) |
| R8 | Recorrido en el orden del plan | `test_use_cases/test_run_execution.py::TestRunExecutionHappyPath::test_runs_the_plan_in_order_and_delivers_every_unit`, `::test_commits_after_every_unit` |
| R9 | Si ya no está `pendiente`, no ejecuta nada ni cambia el estado | `test_run_execution.py::TestRunExecutionAlreadyDelivered::test_a_running_execution_is_not_executed_twice`; `test_domain/test_execution_entity.py::TestExecutionStart::test_starting_twice_is_rejected`; `test_execution_repository.py::test_mark_running_wins_only_once` |
| R10 | Reservar antes de pedir nada al agente | `test_run_execution.py::test_an_agent_failure_keeps_the_execution_going` (los artefactos quedan `reservado` aunque el agente falle); `::test_an_unavailable_artifact_fails_the_unit_without_asking_the_agent` |
| R11 | Artefacto no libre → `fallida` con motivo y sin llamar al agente | `test_run_execution.py::TestRunExecutionFailures::test_an_unavailable_artifact_fails_the_unit_without_asking_the_agent` |
| R12 | Exactamente **una** llamada al modelo por unidad | `test_infrastructure/test_llm_agent_runner.py::TestLlmAgentRunnerWrites::test_makes_exactly_one_request_per_unit`; `test_run_execution.py::test_runs_the_plan_in_order_and_delivers_every_unit` |
| R13 | Contexto = su unidad + las interfaces que produce o consume | `test_domain/test_agent_context.py::TestAgentContext::test_carries_the_data_of_its_unit`, `::test_carries_only_the_interfaces_its_unit_produces_or_consumes`; `test_run_execution.py::test_the_agent_only_sees_its_own_unit_and_its_interfaces`; `test_llm_agent_runner.py::test_the_request_carries_only_the_context_of_that_unit` |
| R14 | Sin las demás unidades ni el contrato completo | `test_agent_context.py::test_does_not_carry_anything_from_the_other_units`, `::test_has_no_field_for_the_other_units_nor_the_contract`; `test_llm_agent_runner.py::test_the_request_carries_only_the_context_of_that_unit` |
| R15 | Solo escribe sus artefactos | `test_llm_agent_runner.py::TestLlmAgentRunnerWrites::test_writes_the_files_of_the_unit_under_the_workspace`; `test_agent_context.py::TestAgentContextOwnership::test_accepts_its_own_artifact` |
| R16 | Fichero ajeno → se rechaza y **no se escribe nada** | `test_llm_agent_runner.py::TestLlmAgentRunnerOwnership::test_a_foreign_file_writes_nothing`; `test_agent_context.py::test_rejects_a_foreign_artifact_without_touching_state`; `test_run_execution.py::test_a_foreign_file_from_the_agent_fails_the_unit` |
| R17 | Ruta que sale del workspace → rechazo y nada escrito | `test_llm_agent_runner.py::test_a_path_that_escapes_writes_nothing`, `::test_an_absolute_path_writes_nothing`; `test_agent_context.py::TestResolveArtifactPath::test_rejects_absolute_or_escaping_paths` |
| R18 | Unidad ya entregada → `entregada`, sin reservar ni pedirla | `test_run_execution.py::TestRunExecutionAlreadyDelivered::test_an_already_delivered_unit_is_not_asked_again` |
| R19 | El criterio se ejecuta como comando con el workspace como `cwd` | `test_infrastructure/test_shell_criterion_verifier.py::test_the_command_runs_inside_the_workspace`; `test_run_execution.py::test_runs_the_plan_in_order_and_delivers_every_unit` |
| R20 | Decide el código de salida (`0` = pasa) | `test_shell_criterion_verifier.py::test_a_command_that_exits_zero_passes`, `::test_a_command_that_fails_carries_its_code_and_its_output` |
| R21 | Criterio en verde → entrega la unidad | `test_run_execution.py::TestRunExecutionHappyPath::test_delivers_the_units_and_finishes_the_execution`; `test_domain/test_execution_status.py::TestOutcomeStatus` |
| R22 | Criterio en rojo → no entrega, `fallida` con motivo y log | `test_run_execution.py::test_a_red_criterion_does_not_deliver_the_unit`; `test_domain/test_unit_outcome.py::TestUnitOutcome::test_a_failed_outcome_needs_a_reason` |
| R23 | Criterio mudo → el log lleva el código de salida | `test_shell_criterion_verifier.py::test_a_silent_failure_logs_the_exit_code` |
| R24 | Tiempo límite → fallido y anotado en el log | `test_shell_criterion_verifier.py::test_a_command_that_exceeds_the_time_limit_fails` |
| R25 | Fallo del agente → `fallida` y la ejecución sigue | `test_run_execution.py::test_an_agent_failure_keeps_the_execution_going`, `::test_an_unexpected_agent_error_does_not_break_the_run`; `test_llm_agent_runner.py::TestLlmAgentRunnerFailures` (3 tests) |
| R26 | Dependencia no entregada → `fallida` sin llamar al agente | `test_run_execution.py::test_a_missing_dependency_does_not_ask_the_agent` |
| R27 | Cierre: `completada` si todo el plan está entregado; si no, `fallida` | `test_execution_entity.py::TestExecutionFinish` (4 tests); `test_run_execution.py::test_runs_the_plan_in_order_and_delivers_every_unit`, `::test_a_red_criterion_does_not_deliver_the_unit` |
| R28 | Un resultado por unidad; el segundo se rechaza | `test_execution_entity.py::TestExecutionOutcomes::test_a_second_outcome_for_the_same_unit_is_rejected`; `test_execution_repository.py::test_rejects_a_second_outcome_for_the_same_unit` (UNIQUE) |
| R29 | Unidad fallida siempre con motivo no vacío | `test_unit_outcome.py::test_a_failed_outcome_needs_a_reason`, `::test_an_outcome_without_unit_is_rejected`, `::test_a_delivered_outcome_with_a_reason_is_rejected`; `test_run_execution.py::test_a_failed_unit_always_carries_a_reason` |
| R30 | Confirmar la transacción antes de la unidad siguiente | `test_run_execution.py::test_commits_after_every_unit` (diario exacto de commits) |
| R31 | `UnitDelivered` al entregar | `test_run_execution.py::test_delivers_the_units_and_finishes_the_execution` |
| R32 | `CriterionFailed` cuando el criterio falla | `test_run_execution.py::test_a_red_criterion_does_not_deliver_the_unit`; `test_domain/test_execution_events.py::TestCriterionFailed` |
| R33 | `ExecutionFinished` al terminar | `test_run_execution.py::test_delivers_the_units_and_finishes_the_execution`; `test_execution_events.py::TestExecutionFinished` |
| R34 | `GET /executions/{id}` → 200 con estado y resultado por unidad; 404 si no existe | `test_use_cases/test_get_execution.py` (2 tests); `test_executions_routes.py::TestGetExecutionEndpoint` (2 tests) |
| R35 | Persistencia con entidad propia y migración Alembic | `test_execution_repository.py` (6 tests); `alembic/versions/0003_ejecucion.py` + `alembic upgrade head` y `alembic check` |
| R36 | No crea, modifica ni borra unidades ni interfaces | `test_run_execution.py::TestRunExecutionContractScope` (2 tests); `test_executions_routes.py::TestExecutionsRouterScope`; `tests/layout/test_execution_scope.py::test_launching_an_execution_does_not_write_the_structure` |
| R37 | Ningún puerto de mensajería entre unidades | `test_run_execution.py::TestRunExecutionScope::test_exposes_no_messaging_port_between_units` |
| R38 | Puerto `AgentRunner` en aplicación, adaptador en infraestructura | `test_run_execution.py::test_needs_both_ports_and_a_commit_function`; `test_llm_agent_runner.py` (19 tests); `tests/layout/test_execution_scope.py::test_only_the_adapters_use_the_network_or_launch_processes` |
| R39 | Puerto `CriterionVerifier` en aplicación, adaptador en infraestructura | `test_shell_criterion_verifier.py` (8 tests); `test_run_execution.py::test_needs_both_ports_and_a_commit_function` |
| R40 | Dominio puro y aplicación sin `httpx` ni `subprocess` | `tests/layout/test_execution_scope.py` (4 tests); `tests/layout/test_layer_dependencies.py` (3 tests); `test_dependency_order.py::TestPurity`; `test_run_execution.py::test_does_not_import_network_or_processes`; `test_launch_execution.py::test_does_not_import_network_or_processes` |
| R41 | Dominio, casos de uso y endpoints con fakes, sin red ni procesos | `test_run_execution.py` (fakes de los dos puertos); `test_executions_routes.py` (fakes + encolado falso) |
| R42 | El adaptador del criterio se verifica con un comando trivial en un directorio temporal | `test_shell_criterion_verifier.py` (`tmp_path` + `python -c`) |
| R43 | El contrato HTTP existente no cambia | `tests/layout/test_http_contract.py` (2 tests); `tests/execution/test_presentation/test_contracts_routes.py` (intacto y verde) |

## 3. Decisiones y desviaciones (documentadas, sin cambiar el diseño)

1. **`resolve_artifact_path` devuelve `workspace / ruta`.** La firma recibe el workspace y el
   design (§5.3) dice que el adaptador escribe bajo `raíz / workspace`; devolver la ruta ya
   compuesta es lo que hace útil el parámetro y lo que el adaptador usa tal cual.
2. **`".."` a secas también se rechaza** en `WorkspacePath` y en `resolve_artifact_path`.
   El §3.1 del design enumera `"."` y `"../…"`; añadir `".."` cierra el único caso en que una
   ruta saldría de la raíz sin disparar ninguna de las dos condiciones (R3 y R17 lo exigen).
3. **No se envuelven los errores de BD en `DatabaseQueryError`** (T21 lo pedía «como manda
   `conventions.md`»): esa excepción **no existe** en el shared kernel (`shared/infrastructure/`
   no tiene `exceptions.py`) y el design prohíbe ampliar el kernel. Se sigue el §5.2 del design
   y el estilo del `SQLAlchemyContractRepository` de la #4. El test del `UNIQUE` inserta el
   modelo directamente y espera `IntegrityError`, igual que en la #4.
4. **`reason` de `execution_outcomes` es `Text`** (el design solo dice «nullable»): el motivo
   incluye el mensaje de la excepción del agente y no cabe con garantías en un `String`.
   Modelo y migración coinciden, así que `alembic check` sale 0.
5. **`_run_unit` sigue el pseudocódigo del §4.5 al pie de la letra**: la única llamada sin
   `try` es la del criterio, cuyo puerto garantiza que **nunca** lanza (§5.4). El resto
   (`build_agent_context` + agente, reserva y entrega) sí convierte cualquier fallo en el
   `UnitOutcome` de esa unidad.
6. **El test de alcance `test_execution_scope.py` se estrecha y se amplía** (§11.13 del design):
   los dos tests de red y procesos pasan a `domain/` + `application/`, se añade
   `test_only_the_adapters_use_the_network_or_launch_processes` y la lista de comandos pasa a
   los cuatro, con `test_launching_an_execution_does_not_write_the_structure` conservando la
   intención («solo `create_contract` escribe la estructura»).

## 4. Verificación

```bash
python scripts/export_openapi.py     # idempotente: dos ejecuciones dan el mismo fichero
alembic upgrade head                 # 0001 → 0002 → 0003 sin errores
alembic check                        # "No new upgrade operations detected." (exit 0)
alembic downgrade 0002_contrato && alembic upgrade head   # ida y vuelta
./init.sh                            # 383 passed, entorno listo
```

- **Sin red y sin procesos** en la suite salvo `test_shell_criterion_verifier.py`, que es
  exactamente el adaptador que existe para lanzarlos (R42) y corre en `tmp_path`.
- El runner del agente se verifica con `httpx.MockTransport` y un `TemporaryDirectory` real.
- La tarea de fondo **no** se ejecuta en los tests HTTP: la función de encolado se sustituye y
  se comprueba que la real no se llama.

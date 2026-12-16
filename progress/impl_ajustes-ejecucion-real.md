# Implementación — Feature #7 `ajustes-ejecucion-real`

> Estado: **implementada y verde**, con la ronda de cambios del reviewer aplicada. Pendiente de
> re-revisión. **No** se marca `done`.
> `./init.sh` → `[OK] Entorno listo`, **527 tests** en verde (472 de las features #1–#6 intactos + 55
> nuevos, salvo las aserciones que el spec manda actualizar: `design.md` §10.1).
> `ruff check src tests` limpio. `alembic check` → exit 0 (`No new upgrade operations detected.`).
> `openapi.yaml` regenerado e **idempotente** (mismo `md5` en dos exportaciones).

Las 32 tasks de `specs/ajustes-ejecucion-real/tasks.md` están en `[x]`.

## 0. Ronda de cambios del reviewer (`progress/review_ajustes-ejecucion-real.md`)

| # | Cambio pedido | Hecho |
|---|---|---|
| 1 (bloqueante) | `InterfaceArtifactNotOwnedError` respondía **500** en vez de **422** | `src/coetus/execution/infrastructure/presentation/exception_handlers.py`: la excepción se **registra** en `UNPROCESSABLE_EXCEPTIONS` (con su import). El handler de `execution` registra **clase a clase** (`_register` itera la tupla) y Starlette resuelve por MRO contra los handlers registrados, así que **heredar de `ValidationError` no bastaba**. Tests que lo fijan: `test_contracts_routes.py::TestCreateContractEndpoint::test_returns_422_when_the_artifact_is_not_owned_by_the_producing_unit` (con `FakeCreateContract(error=InterfaceArtifactNotOwnedError("u1", "src/ajeno.py"))`) y `::TestCreateContractEndpointWithTheRealUseCase::test_rejects_a_foreign_artifact_with_the_real_use_case` (caso de uso real). **Comprobado que no son vacíos**: quitando el registro, los dos fallan (500); con él, los dos pasan (422). Razonamiento falso corregido en `design.md` §4.4 y `exception_handlers.py` añadido a la tabla de ficheros de `design.md` §3 |
| 4 (menor) | `design.md` §10.1 afirmaba «las líneas de liberación de `u1` y `u2`» | Corregida la fila: es **una** línea (`u1` escala y el `break` impide que `u2` reserve), con el porqué. Ver §4.1 de este informe |
| 5 (menor) | `impl §4.2` decía «`httpx` 0.28» | Corregido a **0.27.0** (la instalada) |
| 6 (menor) | Docstring obsoleto en `test_run_execution.py` («queda reservada») | Corregido: «queda pendiente, con su log y su artefacto libre» |
| 7 (menor) | `_contract_result` construía `produces="u1", consumes="u1"` | `consumes="u2"`. Además `_body()` (mismo defecto) pasa a ser **válido para el dominio** (dos unidades, `u1` produce y `u2` consume), porque los tests nuevos lo ejecutan con el caso de uso real |
| 6 del reviewer (matiz de R4) | `R4` en la capa HTTP se verificaba con un fake que devolvía el artefacto ya resuelto | **Cerrado**: `TestCreateContractEndpointWithTheRealUseCase` cablea el **caso de uso real** (`CreateContract` con lectores mínimos y un repositorio que captura) y comprueba por HTTP la resolución real (`src/a.py`), el respeto de un `artifact` explícito y el **422** del artefacto ajeno. Se mantienen los tests con fake (fijan el contrato del borde) |

`progress/review_ajustes-ejecucion-real.md` §Hallazgos 2, 3 y 7 se dan por buenos tal cual: el 2 era la
desviación §4.1 (ya documentada), el 3 es esta misma corrección y el 7 (falta un test de layout para
«la aplicación no importa `infrastructure/`») es un **hueco preexistente** de las features #1–#6, fuera
del alcance de la #7.

## 1. Ficheros tocados

| Fichero | Cambio |
|---|---|
| `src/coetus/execution/domain/value_objects/interface_declaration.py` | `artifact: str = ""` (al final y con defecto); invariantes actuales intactos |
| `src/coetus/execution/domain/entities/artifact.py` | `release()` (`reservado → libre`) |
| `src/coetus/execution/domain/entities/contract.py` | resolución + validación del artefacto en `__post_init__`; `release_reserved_artifacts()` |
| `src/coetus/execution/domain/exceptions/contract.py` | `InterfaceArtifactNotOwnedError(ValidationError)` |
| `src/coetus/execution/application/dtos/unit_draft.py` | `InterfaceDraft.artifact: str \| None = None` |
| `src/coetus/execution/application/dtos/contract_result.py` | `InterfaceResult.artifact: str` + `ContractResult.from_entity` |
| `src/coetus/execution/application/commands/create_contract.py` | `artifact=interface.artifact or ""` |
| `src/coetus/execution/application/interfaces/contract_repository.py` | puerto `release_reserved_artifacts(contract_id) -> list[str]` |
| `src/coetus/execution/application/tasks/run_execution.py` | liberación en el `finally`, tras `finish()` y antes del `commit` y del evento |
| `src/coetus/execution/infrastructure/repositories/contract_repository.py` | guarda/lee `artifact` (`item.get("artifact", "")`); implementa `release_reserved_artifacts` |
| `src/coetus/execution/infrastructure/adapters/llm_agent_runner.py` | `"artefacto"` en el payload; `_error_message` |
| `src/coetus/tasks/infrastructure/adapters/llm_task_classifier.py` | `_error_message` |
| `src/coetus/execution/infrastructure/presentation/schemas.py` | `InterfaceRequest.artifact` (opcional) y `InterfaceResponse.artifact` |
| `src/coetus/execution/infrastructure/presentation/routes.py` | pasa `artifact` al `InterfaceDraft` |
| `src/coetus/execution/infrastructure/presentation/exception_handlers.py` | registra `InterfaceArtifactNotOwnedError` en `UNPROCESSABLE_EXCEPTIONS` (**ronda del reviewer**) |
| `openapi.yaml` | regenerado (solo el campo `artifact`) |

**No tocados**: `src/coetus/agents/`, `src/coetus/teams/`, `src/coetus/shared/`, `docs/`,
`tests/conftest.py`, `tests/layout/**`, `alembic/**` (esta feature **no** añade migración),
`application/commands/` (siguen siendo **cuatro** comandos, R21).

## 2. Trazabilidad `R<n>` → test

### Corrección 1 — el artefacto de la interfaz

| R | Test |
|---|---|
| R1 | `test_domain/test_interface_declaration.py::TestInterfaceDeclaration::test_keeps_the_artifact_of_the_signature`, `::test_exposes_the_artifact_as_a_field`; `test_domain/test_contract_creation.py::TestInterfaceArtifactResolution::test_resolves_an_empty_artifact_to_the_first_of_the_producing_unit`, `::test_keeps_an_explicit_artifact_of_the_producing_unit`; `test_use_cases/test_create_contract.py::TestCreateContractInterfaceArtifact::test_the_persisted_contract_carries_the_artifact` |
| R2 | `test_domain/test_contract_creation.py::TestInterfaceArtifactResolution::test_resolves_an_empty_artifact_to_the_first_of_the_producing_unit`; `test_use_cases/test_create_contract.py::TestCreateContractInterfaceArtifact::test_resolves_an_empty_artifact_to_the_first_of_the_producing_unit`; `test_domain/test_interface_declaration.py::TestInterfaceDeclaration::test_defaults_to_an_empty_artifact` |
| R3 | `test_domain/test_contract_creation.py::TestInterfaceArtifactResolution::test_rejects_an_artifact_of_another_unit`, `::test_rejects_an_unknown_producing_unit_before_the_artifact`; `test_use_cases/test_create_contract.py::TestCreateContractInterfaceArtifact::test_rejects_an_artifact_of_another_unit_without_persisting`; **HTTP**: `test_presentation/test_contracts_routes.py::TestCreateContractEndpoint::test_returns_422_when_the_artifact_is_not_owned_by_the_producing_unit` (422, no 500) y `::TestCreateContractEndpointWithTheRealUseCase::test_rejects_a_foreign_artifact_with_the_real_use_case` |
| R4 | `test_presentation/test_contracts_routes.py::TestCreateContractEndpoint::test_returns_201_without_the_artifact_and_the_resolved_one`, `::test_passes_an_explicit_artifact_to_the_draft`, `::test_leaves_the_artifact_of_the_draft_empty_when_it_is_missing`; **con el caso de uso real**: `::TestCreateContractEndpointWithTheRealUseCase::test_resolves_the_artifact_with_the_real_use_case` (la resolución ocurre en el camino HTTP, no en el fake), `::test_keeps_an_explicit_artifact_with_the_real_use_case`; `test_use_cases/test_create_contract.py::TestCreateContractInterfaceArtifact::*` |
| R5 | `test_infrastructure/test_contract_repository.py::TestSQLAlchemyContractRepositoryInterfaceArtifact::test_the_interface_artifact_survives_the_round_trip`, `::test_reads_a_contract_saved_without_the_artifact_key` |
| R6 | `test_domain/test_agent_context.py::TestAgentContextInterfaceArtifact::test_carries_the_artifact_of_every_interface_it_touches`, `::test_keeps_the_declared_artifact_of_each_interface` |
| R7 | `test_infrastructure/test_llm_agent_runner.py::TestLlmAgentRunnerInterfaceArtifact::test_the_request_carries_the_artifact_of_each_interface`, `::test_an_interface_without_an_artifact_sends_an_empty_one` |
| R8 | `test_domain/test_agent_context.py::TestAgentContext::test_does_not_carry_anything_from_the_other_units`, `::test_has_no_field_for_the_other_units_nor_the_contract`; `::TestAgentContextInterfaceArtifact::test_the_interface_artifact_is_the_only_foreign_path`; `test_use_cases/test_run_execution.py::TestRunExecutionHappyPath::test_the_agent_only_sees_its_own_unit_and_its_interfaces` |
| R9 | `test_domain/test_interface_declaration.py::TestInterfaceDeclaration::test_still_rejects_an_empty_signature`, `::test_still_rejects_producing_and_consuming_the_same_unit`, `::test_is_immutable`; `test_domain/test_contract_creation.py::TestInterfaceArtifactResolution::*` (función pura: el `Contract` resuelve y valida sin IO) |

### Corrección 2 — mensajes de error no vacíos

| R | Test |
|---|---|
| R10 | `test_infrastructure/test_llm_agent_runner.py::TestLlmAgentRunnerErrorMessages::test_a_timeout_without_a_message_reports_its_type`; `test_use_cases/test_run_execution.py::TestRunExecutionAgentFailureReason::test_the_reason_carries_the_adapter_message_and_is_never_empty` |
| R11 | `tests/tasks/test_infrastructure/test_llm_task_classifier.py::TestLlmTaskClassifierErrorMessages::test_a_timeout_without_a_message_reports_its_type` |
| R12 | `test_infrastructure/test_llm_agent_runner.py::TestLlmAgentRunnerErrorMessages::test_a_failure_with_a_message_keeps_it`; `tests/tasks/.../test_llm_task_classifier.py::TestLlmTaskClassifierErrorMessages::test_a_failure_with_a_message_keeps_it`, `::test_an_http_status_failure_keeps_a_non_empty_message`; `test_use_cases/test_run_execution.py::TestRunExecutionAgentFailureReason::test_the_reason_keeps_the_message_when_there_is_one` |
| R13 | `test_use_cases/test_run_execution.py::TestRunExecutionAgentFailureReason::test_the_reason_carries_the_adapter_message_and_is_never_empty`, `::test_the_reason_keeps_the_message_when_there_is_one`; `TestRunExecutionFailures::test_a_failed_unit_always_carries_a_reason` |

### Corrección 3 — artefactos colgados

| R | Test |
|---|---|
| R14 | `test_domain/test_contract_registry.py::TestReleaseReservedArtifacts::test_releases_the_reserved_artifacts_of_a_not_delivered_unit`, `::test_adds_one_line_per_unit_to_the_handoff`, `::test_releasing_twice_only_writes_once`; `test_use_cases/test_run_execution.py::TestRunExecutionRelease::test_a_failed_unit_releases_its_reserved_artifacts`, `::test_an_escalated_unit_releases_its_reserved_artifacts`; `test_infrastructure/test_contract_repository.py::TestSQLAlchemyContractRepositoryRelease::test_releases_the_reserved_artifacts_and_writes_the_line` |
| R15 | `test_domain/test_contract_registry.py::TestReleaseReservedArtifacts::test_does_not_touch_the_artifacts_of_a_delivered_unit`; `test_use_cases/test_run_execution.py::TestRunExecutionRelease::test_the_artifacts_of_an_already_delivered_unit_are_untouched`; `test_infrastructure/test_contract_repository.py::TestSQLAlchemyContractRepositoryRelease::test_does_not_touch_a_delivered_unit` |
| R16 | `test_domain/test_contract_registry.py::TestReleaseReservedArtifacts::test_adds_one_line_per_unit_to_the_handoff`, `::test_returns_nothing_and_writes_nothing_without_reservations`; `test_use_cases/test_run_execution.py::TestRunExecutionRelease::test_a_failed_unit_releases_its_reserved_artifacts`; `test_infrastructure/test_contract_repository.py::TestSQLAlchemyContractRepositoryRelease::test_releases_the_reserved_artifacts_and_writes_the_line`, `::test_returns_nothing_when_there_is_nothing_reserved` |
| R17 | `test_use_cases/test_run_execution.py::TestRunExecutionRelease::test_a_later_execution_reserves_and_delivers_the_released_artifact` |
| R18 | `test_use_cases/test_run_execution.py::TestRunExecutionRelease::test_the_release_is_persisted_before_the_finish_event` (el bus fotografía el handoff y los estados al publicar `ExecutionFinished`), `::test_the_release_does_not_add_a_commit`, `::test_a_complete_execution_writes_no_release_line`; `TestRunExecutionHappyPath::test_commits_after_every_unit` (5 commits: arranque + uno por unidad + cierre) |
| R19 | `test_domain/test_contract_registry.py::TestReleaseReservedArtifacts::test_keeps_the_owner_and_the_declared_structure`; `test_infrastructure/test_contract_repository.py::TestSQLAlchemyContractRepositoryRelease::*` (el dominio calcula la transición y las líneas; el repositorio solo las persiste) |

### Alcance y no regresión

| R | Test / verificación |
|---|---|
| R20 | `tests/layout/test_http_contract.py::test_the_existing_http_contract_is_frozen`, `::test_the_execution_routes_do_not_collide_with_the_existing_ones` (**sin cambios**); `test_presentation/test_contracts_routes.py::TestContractsRouterScope::test_only_declares_get_and_post`, `::TestGetContractEndpoint::test_returns_the_artifact_of_each_interface`; `openapi.yaml` idempotente (solo añade el campo `artifact`) |
| R21 | `tests/layout/test_execution_scope.py::test_creation_is_the_only_writer_of_the_structure` (**sin cambios**: siguen los **cuatro** comandos), `::test_launching_an_execution_does_not_write_the_structure`; `test_use_cases/test_run_execution.py::TestRunExecutionScope::test_needs_both_ports_and_a_commit_function` (el `__init__` no gana dependencias) |
| R22 | `tests/layout/test_execution_scope.py::test_execution_domain_and_application_do_not_import_network_or_processes`, `::test_execution_domain_and_application_do_not_shell_out_or_call_a_model`, `::test_only_the_adapters_use_the_network_or_launch_processes`, `::test_the_execution_adapters_are_the_two_that_do_io` (**sin cambios**); `tests/layout/test_layer_dependencies.py::test_domain_does_not_import_outer_layers`, `::test_domain_does_not_import_frameworks_or_logging`, `::test_domain_does_not_use_print` (**sin cambios**); `test_use_cases/test_run_execution.py::TestRunExecutionScope::test_does_not_import_network_or_processes` |
| R23 | Toda la suite de `tests/execution/**` y `tests/tasks/test_infrastructure/test_llm_task_classifier*.py` usa fakes: `httpx.MockTransport` (sin red), repositorios en memoria y SQLite in-memory; el único proceso es el del verificador de comandos, que ya existía (`tests/execution/test_infrastructure/test_shell_criterion_verifier.py`) |
| R24 | Ver §3: las cinco aserciones que el spec manda actualizar, más el constructor del DTO de `test_contracts_routes` y el método nuevo del `InMemoryContractRepository` |

## 3. Aserciones existentes actualizadas (`design.md` §10.1, R24)

| Test | Antes | Después |
|---|---|---|
| `test_run_execution.test_a_red_criterion_does_not_deliver_the_unit` | `artifact_statuses["src/u1.py"] == RESERVED_STATUS` | `== FREE_STATUS` |
| `test_run_execution.test_an_agent_failure_keeps_the_execution_going` | `artifact_statuses["src/u1.py"] == RESERVED_STATUS` | `== FREE_STATUS` |
| `test_run_execution.test_a_foreign_file_from_the_agent_fails_the_unit` | `handoff_log == []` | `== ["u1 liberada: src/u1.py"]` |
| `test_run_execution.test_the_structure_survives_a_failed_run` | `handoff_log == []` | `== ["u1 liberada: src/u1.py"]` (**ver §4.1**) |
| `test_run_execution.test_the_agent_only_sees_its_own_unit_and_its_interfaces` | `"src/u1.py" not in str(second)` | `"src/u1.py"` **sí** aparece, y solo como el artefacto declarado de la interfaz `saluda(nombre)` (`interfaces[0].artifact == "src/u1.py"`); el título (`"unidad u1"`) y el agente (`"a-u1"`) de `u1` siguen sin aparecer |
| `test_contracts_routes._contract_result` | `InterfaceResult(...)` sin `artifact` | `artifact="src/u1.py"` (constructor del DTO) |
| `test_run_execution.InMemoryContractRepository` | — | implementa `release_reserved_artifacts` (el ABC no se puede instanciar sin él) |

`tests/execution/test_domain/test_agent_context.py` y
`tests/execution/test_infrastructure/test_llm_agent_runner.py` construyen interfaces **sin** artefacto
(`artifact=""`), así que sus aserciones actuales de «nada de las otras unidades» siguen pasando; se les
**añadieron** casos que fijan el artefacto declarado (`TestAgentContextInterfaceArtifact`,
`TestLlmAgentRunnerInterfaceArtifact`).

## 4. Desviaciones documentadas (sin cambiar el diseño, `design.md` §9)

### 4.1 `test_the_structure_survives_a_failed_run`: **una** línea de liberación, no dos

`design.md` §10.1 dice que el handoff de ese test «lleva las líneas de liberación de `u1` y `u2`».
Medido, no es así, y no por esta implementación: el test cablea `_wiring(...)` **sin** `task_reader` ni
`agent_catalog`, así que la reparación de `u1` no puede calcular el siguiente candidato y `u1`
**escala**; el bucle de `execute` hace `break` en la escalada, de modo que **`u2` nunca se ejecuta** y
sus artefactos nunca llegan a `reservado`. Consecuencia: `handoff_log == ["u1 liberada: src/u1.py"]`.

La aserción se ha fijado al comportamiento real (una línea), que es el que exige R16 («una línea por
unidad **cuyos artefactos se liberaron**»). Las dos líneas sí se cubren donde el escenario existe:
`test_run_execution.TestRunExecutionRelease::test_the_artifacts_of_an_already_delivered_unit_are_untouched`
y `test_domain/test_contract_registry.py::TestReleaseReservedArtifacts::test_adds_one_line_per_unit_to_the_handoff`
(dos unidades con reservas → dos líneas, en orden de declaración).

El reviewer reprodujo el mismo resultado (`outcomes: [('u1','escalada')]`,
`handoff_log: ['u1 liberada: src/u1.py']`) y, tras la corrección, `design.md` §10.1 ya dice «una línea».

### 4.2 `httpx.ReadTimeout()` exige el argumento `message`

La evidencia de `requirements.md` describe «un `httpx.ReadTimeout()` sin argumentos» con `str(exc) == ""`.
En `httpx` **0.27.0** (la instalada) el constructor exige `message`, así que los tests usan
`httpx.ReadTimeout("")`, cuya `str()` es igualmente `""`. El comportamiento que fija R10/R11 es el mismo:
el mensaje pasa a ser el **tipo** (`"ReadTimeout"`).

### 4.3 `Wiring` gana dos parámetros opcionales (solo en tests)

Para poder inyectar el adaptador real (`LlmAgentRunner` con `httpx.MockTransport`) y el bus que
fotografía el estado al publicar el cierre, el grafo de prueba acepta `agent_runner` y `bus_factory`
(ambos opcionales, por defecto los fakes de siempre). No cambia ningún test existente ni el
comportamiento del sistema.

## 5. Verificación ejecutada

```
./init.sh                                            # [OK] Entorno listo — 527 passed
ruff check src tests                                 # All checks passed!
DB_URL="sqlite+aiosqlite:///…" python3 -m alembic upgrade head
DB_URL="sqlite+aiosqlite:///…" python3 -m alembic check   # No new upgrade operations detected. (exit 0)
grep execution alembic/env.py                        # importa coetus.execution.infrastructure.persistence.models
DB_URL=… python3 scripts/export_openapi.py           # md5 idéntico en dos exportaciones (idempotente)
python3 -m pytest tests/layout -q                    # 12 passed, sin cambios en tests/layout/**
```

Comprobación extra del bloqueante (que el test **no** es vacío): quitando temporalmente
`InterfaceArtifactNotOwnedError` de `UNPROCESSABLE_EXCEPTIONS`, los dos tests del 422 **fallan** (500);
con el registro, los dos **pasan** (422).

## 6. Nota de alcance sobre `exception_handlers.py`

`design.md` §3 no listaba `exception_handlers.py` entre los ficheros a modificar, porque §4.4 daba por
hecho que la herencia de `ValidationError` bastaba para el 422. Era falso (el handler de `execution`
registra **clase a clase** y Starlette resuelve por MRO contra lo registrado), así que esta feature
**sí** toca `infrastructure/presentation/exception_handlers.py` con una línea (más el import).
`design.md` §3 y §4.4 quedan corregidos. No cambia ninguna ruta, método ni campo del contrato HTTP
(R20): es el **código de estado** de una excepción nueva, y `docs/conventions.md` ya fija
`ValidationError → 422`.

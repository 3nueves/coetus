# Implementación — Feature #6 `rectificacion`

> Mapa `R<n>` → test. Spec: `specs/rectificacion/{requirements,design,tasks}.md` (R1–R43, T1–T49).
> Suite: **472 tests verdes** (383 de partida + 89 nuevos) y `./init.sh` en verde.
> `ruff check src tests alembic` limpio. `openapi.yaml` regenerado e **idempotente**.
> `alembic upgrade head` + `alembic check` (**exit 0**, «No new upgrade operations detected»).

## 1. Ficheros

**Nuevos (dominio, puro):**

| Fichero | Qué aporta |
|---|---|
| `execution/domain/value_objects/unit_attempt.py` | `UnitAttempt` + los cuatro niveles (`original`, `n1`, `n2`, `n3`) |
| `execution/domain/services/repair.py` | Las reglas puras: `is_interface_failure`, `retries_used`, `budget_exhausted`, `next_level`, `unit_level`, `next_best_agent`, `recompose_unit` |
| `execution/domain/events/unit_repaired.py` | `UnitRepaired` (nivel + agente) |
| `execution/domain/events/unit_escalated.py` | `UnitEscalated` (motivo) |

**Nuevos (aplicación):** `application/interfaces/agent_catalog.py` (puerto `AgentCatalog`).

**Nuevos (infraestructura):** `infrastructure/adapters/agent_catalog_adapter.py`,
`alembic/versions/0004_rectificacion.py`.

**Nuevos (tests):** `tests/execution/test_domain/test_unit_attempt.py`,
`tests/execution/test_domain/test_repair_rules.py`,
`tests/execution/test_infrastructure/test_agent_catalog_adapter.py`.

**Modificados (siempre añadiendo, como indica el §3 del design):**
`domain/value_objects/{outcome_status,execution_status,agent_context}.py`,
`domain/entities/{unit_outcome,execution}.py`,
`domain/services/agent_context_builder.py`, `domain/exceptions/execution.py`,
`application/dtos/execution_dto.py`, `application/tasks/run_execution.py`,
`infrastructure/persistence/models.py`, `infrastructure/repositories/execution_repository.py`,
`infrastructure/adapters/llm_agent_runner.py`, `infrastructure/presentation/schemas.py`,
`config/settings.py`, `.env.example`, `main.py`, `openapi.yaml`, y los tests que la spec
marca como **ampliar** (§10).

**Sin tocar** (la spec lo prohíbe): `src/coetus/{agents,tasks,teams}/`, `docs/`,
`tests/conftest.py`, `tests/layout/test_execution_scope.py`,
`tests/layout/test_http_contract.py` y `tests/layout/test_layer_dependencies.py`
(los tres siguen **verdes sin cambios**, T47).

## 2. Mapa `R<n>` → test

| R | Qué exige | Test |
|---|---|---|
| R1 | El criterio en rojo dispara la reparación antes de registrar el resultado | `test_use_cases/test_run_execution.py::TestRunExecutionRepairN1::test_a_red_criterion_is_retried_with_the_same_agent_and_the_log`, `::test_the_outcome_records_the_two_attempts_and_delivers_the_unit` |
| R2 | Un fallo del agente, un artefacto no libre o una dependencia no entregada **no** se reintentan | `::TestRunExecutionRepairScope::test_an_agent_failure_is_not_retried`, `::test_an_unavailable_artifact_is_not_retried`, `::test_a_missing_dependency_is_not_retried` |
| R3 | La reserva no se repite en los reintentos | `::TestRunExecutionRepairScope::test_the_artifacts_are_reserved_only_once_per_unit` |
| R4 | Primer fallo → reintento con el **mismo** agente | `::TestRunExecutionRepairN1::test_a_red_criterion_is_retried_with_the_same_agent_and_the_log` |
| R5 | El reintento lleva el log del criterio en el contexto | `::TestRunExecutionRepairN1::test_a_red_criterion_is_retried_with_the_same_agent_and_the_log`; `test_domain/test_agent_context.py::TestAgentContextRetry::test_carries_the_previous_error_of_its_own_unit`, `::test_carries_no_previous_error_on_the_first_attempt`; `test_infrastructure/test_llm_agent_runner.py::TestLlmAgentRunnerRetryContext::test_the_retry_carries_the_previous_error`, `::test_the_first_attempt_does_not_carry_the_key` |
| R6 | Si N1 no arregla → N2 al siguiente mejor candidato del score | `::TestRunExecutionRepairN2::test_the_second_retry_changes_the_agent_to_the_next_best_candidate` |
| R7 | El candidato se calcula sobre el nivel que el agente actual cubre mejor | `test_domain/test_repair_rules.py::TestUnitLevel::test_takes_the_level_the_agent_covers_best`, `::test_a_three_way_tie_is_resolved_hard_then_medium_then_soft`, `::test_a_tie_between_medium_and_soft_is_resolved_by_the_medium`; `::TestNextBestAgent::test_takes_the_best_candidate_for_the_level` |
| R8 | No se propone un agente ya probado en la unidad | `::TestNextBestAgent::test_excludes_the_agents_already_tried`; `::TestRunExecutionRepairN2::test_the_changed_agent_is_not_one_already_tried` |
| R9 | Si nadie cubre el nivel → recomponer esa unidad | `::TestRunExecutionRepairN3::test_without_a_candidate_the_unit_is_recomposed`; `test_repair_rules.py::TestRecomposeUnit::test_returns_none_when_the_composition_assigns_nobody_to_the_level` |
| R10 | El agente de la recomposición lo elige la composición pura de `teams` | `::TestRecomposeUnit::test_returns_the_agent_the_composition_assigns_to_that_level`; `::TestRunExecutionRepairN3::test_without_a_candidate_the_unit_is_recomposed` |
| R11 | Si la recomposición no cubre el nivel → escalar | `::TestRunExecutionRepairN3::test_an_uncovered_recomposition_escalates_the_unit`; `::TestRecomposeUnit::test_propagates_the_uncovered_hard_error` |
| R12 | N2 y N3 **después** de que N1 falle | `test_repair_rules.py::TestNextLevel::test_the_first_retry_is_n1_and_the_second_is_n2`; `::TestRunExecutionRepairN2::test_the_second_retry_changes_the_agent_to_the_next_best_candidate` (niveles `original → n1 → n2` en orden) |
| R13 | Reutiliza las funciones puras de afinidad y composición | `test_repair_rules.py::TestRepairReusesTeams::test_it_imports_the_pure_functions_of_teams`, `::test_it_uses_the_same_levels_as_teams` |
| R14 | No reimplementa afinidad, cobertura ni puntuación | `::TestRepairReusesTeams::test_it_does_not_define_its_own_weights_pairs_or_coverage` |
| R15 | Dos reintentos por unidad | `test_repair_rules.py::TestBudget::test_budget_exhausted_with_two_retries`; `::TestRunExecutionRepairBudget::test_the_unit_budget_stops_at_three_attempts_and_escalates` |
| R16 | Presupuesto agotado → `escalada` con ese motivo | `::TestRunExecutionRepairBudget::test_the_unit_budget_stops_at_three_attempts_and_escalates` |
| R17 | Techo global configurable de reintentos por ejecución | `::TestRunExecutionRepairGlobalBudget::test_the_global_budget_stops_the_execution_and_escalates`, `::test_the_global_budget_is_shared_by_the_whole_execution`, `::test_the_global_budget_is_reset_for_each_execution` |
| R18 | Techo global agotado → `escalada` con su motivo | `::TestRunExecutionRepairGlobalBudget::test_the_global_budget_stops_the_execution_and_escalates` |
| R19 | Una unidad escalada para el plan | `::TestRunExecutionRepairBudget::test_the_remaining_units_of_the_plan_are_not_processed`; `::TestRunExecutionRepairInterface::test_an_interface_failure_escalates_without_any_retry`; `test_domain/test_execution_entity.py::TestExecutionEscalation::test_units_without_an_outcome_do_not_break_the_closure` |
| R20 | La ejecución queda `escalada` | `test_domain/test_execution_entity.py::TestExecutionEscalation::test_an_escalated_unit_closes_the_execution_as_escalated`, `::test_the_escalation_wins_over_failed`, `::test_the_escalation_wins_over_completed`; `::TestRunExecutionRepairBudget::test_the_remaining_units_of_the_plan_are_not_processed` |
| R21 | El motivo de una unidad escalada es un texto no vacío | `test_domain/test_unit_outcome.py::TestUnitOutcomeEscalated::test_an_escalated_outcome_needs_a_reason` |
| R22 | No se admite una unidad escalada sin motivo | `::TestUnitOutcomeEscalated::test_an_escalated_outcome_without_a_reason_is_rejected` |
| R23 | Fallo de interfaz → escalada al humano | `::TestRunExecutionRepairInterface::test_an_interface_failure_escalates_without_any_retry` |
| R24 | Fallo de interfaz → **ningún** nivel de reparación | `::TestRunExecutionRepairInterface::test_an_interface_failure_escalates_without_any_retry` (un intento, una llamada, `UnitRepaired` vacío) |
| R25 | El código `2` es interfaz rota; otro distinto de cero es fallo ordinario | `test_repair_rules.py::TestInterfaceFailure::test_the_reserved_code_means_a_broken_interface`; `::TestRunExecutionRepairInterface::test_another_non_zero_code_is_repaired` |
| R26 | Si no se puede calcular el candidato ni recomponer → escalada con ese motivo | `::TestRunExecutionRepairUnavailable::test_without_a_readable_task_the_unit_escalates`, `::test_without_a_catalog_the_unit_escalates` |
| R27 | Cada intento se registra con nivel, agente, si pasó y motivo | `test_domain/test_unit_attempt.py::TestUnitAttemptLevels::test_accepts_the_four_repair_levels`, `::TestUnitAttemptValidation::test_an_attempt_that_failed_needs_a_reason`; `::TestRunExecutionRepairN1::test_the_outcome_records_the_two_attempts_and_delivers_the_unit` |
| R28 | La entrega registra `entregada` con sus intentos | `::TestRunExecutionRepairN1::test_the_outcome_records_the_two_attempts_and_delivers_the_unit`; `test_domain/test_unit_outcome.py::TestUnitOutcomeAttempts::test_a_delivered_outcome_keeps_its_attempts` |
| R29 | `UnitRepaired` al aplicar cada nivel | `test_domain/test_execution_events.py::TestUnitRepaired::test_carries_the_level_and_the_agent_of_the_attempt`, `::test_the_three_repair_levels_travel_in_the_payload`; `::TestRunExecutionRepairN1::test_the_repair_is_published_with_its_level_and_agent`; `::TestRunExecutionRepairN2::test_the_changed_agent_is_not_one_already_tried`; `::TestRunExecutionRepairN3::test_without_a_candidate_the_unit_is_recomposed` |
| R30 | `UnitEscalated` al escalar | `test_domain/test_execution_events.py::TestUnitEscalated::test_carries_the_reason_of_the_escalation`; `::TestRunExecutionRepairBudget::test_the_escalation_and_the_closure_are_published` |
| R31 | `GET /executions/{id}` devuelve los intentos de cada unidad | `test_presentation/test_executions_routes.py::TestGetExecutionEndpoint::test_returns_the_attempts_of_each_unit` |
| R32 | Persistir `escalada` y los intentos, con su migración | `test_infrastructure/test_execution_repository.py::TestSQLAlchemyExecutionRepositoryAttempts::test_reconstructs_the_attempts_of_each_unit_in_order`, `::test_an_escalated_outcome_survives_the_round_trip`, `::test_an_outcome_without_attempts_is_stored_with_an_empty_list`; `alembic/versions/0004_rectificacion.py` + `alembic check` exit 0 |
| R33 | No se tocan las unidades ni las interfaces al cambiar de agente o recomponer | `::TestRunExecutionRepairScope::test_the_contract_is_untouched_by_a_repaired_run`, `::test_the_contract_is_untouched_by_an_escalated_run`; `test_domain/test_agent_context.py::TestAgentContextRetry::test_does_not_touch_the_unit_nor_its_artifacts`, `::test_accepts_the_effective_agent_of_the_attempt` |
| R34 | Una unidad ya entregada no se reserva, ni se pide, ni se verifica | `::TestRunExecutionRepairScope::test_a_delivered_unit_is_not_asked_nor_verified_again` |
| R35 | Al reparar no se vuelve a pedir ni verificar lo ya entregado | `::TestRunExecutionRepairScope::test_a_delivered_unit_is_not_asked_nor_verified_again` |
| R36 | El dominio de `execution` es puro | `tests/layout/test_layer_dependencies.py` (**sin cambios**) + `test_repair_rules.py::TestRepairPurity::test_the_module_does_not_import_frameworks_network_or_logging`, `::test_the_rules_are_synchronous` |
| R37 | La aplicación no importa `httpx` ni `subprocess` | `tests/layout/test_execution_scope.py` (**sin cambios**) + `::TestRunExecutionScope::test_does_not_import_network_or_processes` |
| R38 | Bucle verificado con fakes, sin red y sin procesos | `test_use_cases/test_run_execution.py` (todo el fichero: `FakeAgentRunner`, `FakeCriterionVerifier`, `FakeTaskReader`, `FakeAgentCatalog`) — `TestRunExecutionRepairN1/N2/N3/Budget/GlobalBudget/Interface/Unavailable/Scope` |
| R39 | El puerto `AgentCatalog` en la capa de aplicación | `::TestRunExecutionScope::test_the_repair_reads_through_its_two_ports`; `application/interfaces/agent_catalog.py` |
| R40 | El adaptador del puerto en infraestructura | `test_infrastructure/test_agent_catalog_adapter.py::TestAgentCatalogAdapter::test_find_by_id_returns_the_agent_with_its_profile`, `::test_find_by_id_returns_none_when_the_agent_is_not_there`, `::test_list_agents_returns_the_whole_catalog` |
| R41 | Ninguna ruta, método ni campo existente cambia | `tests/layout/test_http_contract.py` (**sin cambios**); `test_executions_routes.py::TestExecutionsRouterScope::test_only_declares_get_and_post`, `::test_declares_exactly_the_two_execution_endpoints`, `::test_the_repair_does_not_add_any_route` |
| R42 | El campo `attempts` en la respuesta de la consulta | `::TestGetExecutionEndpoint::test_returns_the_attempts_of_each_unit`, `::test_returns_an_empty_attempts_list_when_there_were_none` |
| R43 | El estado `escalada` en los `status` de la ejecución y de la unidad | `::TestGetExecutionEndpoint::test_returns_the_escalated_status_of_the_execution_and_of_the_unit`; `test_domain/test_execution_status.py::TestOutcomeStatus::test_escalated_is_a_status_of_both_the_execution_and_the_outcome` |

## 3. Verificación (T48, T49)

```bash
./init.sh                                   # [OK] Entorno listo (472 tests verdes)
ruff check src tests alembic                # All checks passed!
python scripts/export_openapi.py            # idempotente (dos ejecuciones, mismo fichero)
DB_URL="sqlite+aiosqlite:////tmp/x.db" alembic upgrade head   # 0001 → 0004_rectificacion
DB_URL="sqlite+aiosqlite:////tmp/x.db" alembic check          # exit 0, sin operaciones pendientes
```

- `alembic check` **exit 0** («No new upgrade operations detected») porque el
  `server_default` de la migración **no** se declara en el modelo (§6.5 del design).
- La migración se probó además sobre una tabla **con filas**: la fila de la #5 recibe
  `attempts = '[]'` al añadir la columna `NOT NULL`, y `downgrade` la elimina.
- `openapi.yaml` cambia **solo** con el campo nuevo: `UnitAttemptResponse`, el
  `attempts` de `UnitOutcomeResponse` y la descripción del schema. Ninguna ruta, método
  ni campo existente se toca (el `diff` no muestra nada más).
- `postgres`/`asyncpg` no están disponibles en esta máquina, así que `alembic` se verificó
  contra SQLite (mismo procedimiento que en la #4 y la #5).

## 4. Desviaciones (ajustes documentados, sin cambiar el diseño)

1. **`self._deliver` → `self._deliver_unit` (atributo privado del constructor).**
   El design nombra `_deliver` a la **rama de éxito** (`self._deliver(execution, contract,
   unit, result, attempts)`) y, a la vez, la #5 guardaba el caso de uso `DeliverUnit` en
   `self._deliver`. Son el mismo nombre: renombré **el atributo** (el parámetro del
   constructor sigue siendo `deliver_unit`, como exige el test de alcance) para que el
   método pueda llamarse `_deliver` como pide T18.
2. **`_next_repair` distingue los dos motivos de escalada (R11 vs R26).**
   El pseudo-código del §5.3 devuelve `None` en los dos casos y el bucle escala siempre con
   `REPAIR_UNAVAILABLE_REASON`, pero T37 pide «el motivo de nivel sin cubrir» para la
   recomposición que no cubre el nivel y T41 «el motivo de reparación imposible» para la que
   no se puede calcular. Para que **las dos** sean literales (y `UNCOVERED_LEVEL_REASON`, que
   T5 obliga a declarar, no quede muerta), `_next_repair` devuelve `None` cuando no puede
   calcular el candidato y **el motivo** cuando la recomposición no cubre el nivel; el bucle
   escala con ese motivo. Todo lo demás del bucle es idéntico al design.
3. **`UnitOutcomeDTO.attempts` lleva `field(default_factory=list)`.**
   El design lo declara sin valor por defecto; con el defecto, las construcciones de la #5
   (`UnitOutcomeDTO(unit_id=..., status=..., reason=..., criterion_log=...)` en
   `test_executions_routes.py`) siguen siendo válidas, igual que en la entidad (§4.3).
   El schema de presentación sí lleva el `Field(default_factory=list)` que pide el §7.2.
4. **Tests de la #5 actualizados dentro de los ficheros que la spec marca como «ampliar».**
   El bucle cambia el desenlace de tres tests que codificaban el comportamiento anterior
   (la spec no los marca como «sin cambios»; solo lo hace con los tres de `tests/layout/`):
   - `test_run_execution.py::test_a_red_criterion_does_not_deliver_the_unit`: el criterio en
     rojo ya no deja la unidad `fallida` sin más: sin catálogo ni tarea cableados la
     reparación no puede seguir y la unidad **escala** (R26). Se conservan las aserciones que
     siguen siendo verdad (no se entrega, el artefacto queda `reservado`, el log del criterio
     viaja, `CriterionFailed` se publica) y se actualiza el estado y el recuento de eventos
     (dos intentos ⇒ dos `CriterionFailed`, §2.7 del design).
   - `test_run_execution.py::test_a_missing_dependency_does_not_ask_the_agent`: usaba un
     criterio en rojo para dejar la dependencia sin entregar; con la reparación eso escala y
     para la ejecución. Se cambia el disparador por un fallo del agente (que R2 deja **sin**
     reintentar) para seguir verificando lo mismo: las unidades dependientes no se piden al
     agente.
   - `test_run_execution.py::test_needs_both_ports_and_a_commit_function`: el constructor gana
     cuatro parámetros, así que el conjunto exacto se amplía con ellos.
   - `test_agent_context.py::test_has_no_field_for_the_other_units_nor_the_contract` y las dos
     aserciones de catálogo de estados (`test_execution_status.py`) se amplían con el campo y
     el valor nuevos.
   Ningún test perdió su intención: solo se actualizó lo que el comportamiento nuevo cambia.
5. **T41 («sin ningún reintento») se cumple salvo el N1 obligatorio.** R4 y R12 exigen que el
   primer reintento (N1) ocurra siempre antes de decidir N2/N3, y el §5.3 lo confirma
   (`next_level(attempts) == RETRY_WITH_CONTEXT` es la primera comprobación de `_next_repair`).
   Por eso, sin tarea legible o sin catálogo, la unidad hace **un** intento original y **un**
   N1 y luego escala: lo que no se aplica es ningún N2 ni ningún N3 (`UnitRepaired` solo
   publica `n1`). El test lo fija así.

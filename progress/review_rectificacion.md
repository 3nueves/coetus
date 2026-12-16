# Review — feature #6 `rectificacion`

**Veredicto:** APPROVED

> Feature #6 (`rectificacion`, la única `in_progress` en `feature_list.json`; #1–#5 en `done`).
> Spec `specs/rectificacion/{requirements,design,tasks}.md` (R1–R43, T1–T49).
> No me he fiado de `progress/impl_rectificacion.md`: he abierto los tests, leído los asertos,
> inspeccionado el código y ejecutado yo mismo todo lo de abajo. **No he editado nada** y **no he
> hecho `git commit`**.

## Comandos ejecutados (salida real, esta pasada)

| Comando | Resultado |
|---|---|
| `./init.sh` | verde, `0` `[FAIL]`; termina `[OK] Entorno listo. Puedes empezar a trabajar.` |
| `pytest tests/ -v` | `472 passed, 1 warning in 2.49s` (exit 0; 472 `PASSED`, 0 `FAILED`/`ERROR`) |
| `ruff check src tests alembic` | `All checks passed!` (exit 0) |
| `python scripts/export_openapi.py` ×2 (con `DB_URL` válido) | mismas dos salidas, `diff` vacío ⇒ **idempotente**; el fichero regenerado **coincide** con el commiteado |
| `alembic upgrade head` (SQLite) | exit 0; `0001_arranque → 0002_contrato → 0003_ejecucion → 0004_rectificacion` |
| `alembic check` | **`No new upgrade operations detected.` (exit 0)** |
| `alembic downgrade 0003_ejecucion && alembic upgrade head` | ida y vuelta sin errores (exit 0) |
| migración sobre tabla **con filas** | `0003` + fila en `execution_outcomes` → `upgrade head` → la fila queda `attempts = '[]'` |
| `python -c` sobre `openapi.yaml` | `UnitOutcomeResponse.required` = `[unit_id, status, reason, criterion_log]` (sin `attempts`) y las 13 rutas son las mismas que en `HEAD` (0 nodos eliminados) |
| `grep -c '^- \[x\]' specs/rectificacion/tasks.md` | `49` (`[ ]` = `0`) |

## Verificación de los puntos calientes

1. **Orden N1 → N2 → N3 y la regla de R12.**
   `run_execution.py:258-294` (`_next_repair`): la **primera** comprobación es
   `next_level(attempts) == RETRY_WITH_CONTEXT` (mismo agente + `attempts[-1].criterion_log`); N2
   (`next_best_agent` sobre `contract.member_ids`) y N3 (`recompose_unit` sobre el catálogo) solo se
   calculan cuando ya hay un reintento gastado. El bucle (`:171-256`) va `original → n1 → n2 → n3`
   sin saltos. Lo fijan `test_repair_rules.py::TestNextLevel` (`next_level([original]) == "n1"`,
   `next_level([original, n1]) == "n2"`) y
   `test_run_execution.py::TestRunExecutionRepairN2::test_the_second_retry_changes_the_agent_to_the_next_best_candidate`
   (`[attempt.level for attempt in outcome.attempts] == ["original","n1","n2"]`).
2. **N2 nunca propone un agente ya probado (R8).** `repair.py:67` filtra `agent.id not in tried` y el
   bucle pasa `tried = {attempt.agent_id for attempt in attempts}` (`run_execution.py:279`).
   `TestNextBestAgent::test_excludes_the_agents_already_tried` (`next_best_agent(..., {"a1","a2"}) is None`)
   y `TestRunExecutionRepairN2::test_the_changed_agent_is_not_one_already_tried`
   (`contexts == ["a-u1","a-u1","a-u2"]`). ✔
3. **Fallo de interfaz = código 2 ⇒ un solo intento, ninguna reparación (R23/R24/R25).**
   `run_execution.py:208-216` escala con `INTERFACE_BROKEN_REASON` **antes** de mirar el techo global,
   el presupuesto y `_next_repair`, así que no se publica ningún `UnitRepaired`.
   `TestRunExecutionRepairInterface::test_an_interface_failure_escalates_without_any_retry`:
   `contexts == ["u1"]`, `len(verifier.calls) == 1`, `attempts == ["original"]`,
   `bus.of_type("UnitRepaired") == []`, `status == "escalada"`, ejecución `escalada`.
   `TestInterfaceFailure::test_the_reserved_code_means_a_broken_interface` (`is_interface_failure(2) is True`,
   y `0/1/3/127` → `False`) + `::test_another_non_zero_code_is_repaired` (código 1 sí se repara). ✔
4. **Presupuesto: exactamente tres intentos (R15/R16).** `budget_exhausted(attempts, 2)` se evalúa
   **después** de registrar el intento (`run_execution.py:226`): con `retries_used` 0 → N1, 1 → N2,
   2 → escalada. `TestBudget::test_budget_exhausted_with_two_retries` y
   `TestRunExecutionRepairBudget::test_the_unit_budget_stops_at_three_attempts_and_escalates`
   (`len(contexts) == 3`, `len(verifier.calls) == 3`, niveles `["original","n1","n2"]`, motivo
   `BUDGET_EXHAUSTED_REASON`). Techo global: `run_execution.py:217-225`, contador **reiniciado en
   `execute`** (`:115`), incrementado solo cuando el reintento se va a ejecutar (`:255`);
   `TestRunExecutionRepairGlobalBudget` (3 tests: para, compartido y reiniciado por ejecución). ✔
5. **Escalada del plan y cierre (R19/R20).** `execute` hace `break` tras registrar la unidad escalada
   (`run_execution.py:124-125`) y el `finally` cierra con `finish()`.
   `TestRunExecutionRepairBudget::test_the_remaining_units_of_the_plan_are_not_processed`
   (`contexts == ["u1","u1","u1"]`, `outcomes == [("u1", 0)]`, `persisted_status == "escalada"`) y
   `test_execution_entity.py::TestExecutionEscalation` (la escalada manda sobre `fallida` y sobre
   `completada`; las unidades sin resultado no rompen el cierre). ✔
6. **Lo que no es el criterio no se reintenta (R2) y la reserva no se repite (R3).**
   `_run_unit` conserva intactas las tres salidas de la #5 (`:140-157`: entregada / dependencia /
   artefacto) y la reserva ocurre **antes** de entrar en el bucle; el fallo del agente sale del bucle
   con `UnitOutcome.failed` sin reintentar (`:180-191`).
   `TestRunExecutionRepairScope`: `test_an_agent_failure_is_not_retried`, `test_an_unavailable_artifact_is_not_retried`,
   `test_a_missing_dependency_is_not_retried` (los tres con `UnitRepaired == []`) y
   `test_the_artifacts_are_reserved_only_once_per_unit` (`ArtifactReserved` de `u1` una sola vez). ✔
7. **Las unidades ya entregadas no se tocan (R34/R35).** `_run_unit:141-142` devuelve
   `UnitOutcome.delivered(unit_id)` sin reservar, sin llamar al agente y sin verificar.
   `test_a_delivered_unit_is_not_asked_nor_verified_again` (`contexts == ["u2","u2","u3"]`,
   `calls == [criterio de u2, criterio de u2, criterio de u3]`, `u1` con `attempts == []`). ✔
8. **Nada reimplementado (R13/R14).** `repair.py:15-21` **importa** `LEVELS`, `NO_MATCH_SCORE`,
   `coverage` y `level_coverage` de `coetus.teams.domain.services.affinity` y `compose_team` de
   `coetus.teams.domain.services.composition`. `grep -nE "ARCHETYPE_PAIRS|ARCHETYPE_RELATIONS|AFFINITY_WEIGHTS|RELATION_FACTOR|EXACT_MATCH_SCORE|def coverage|def level_coverage|def team_score|def compose_team|LEVELS = |NO_MATCH_SCORE = "`
   sobre `repair.py` → **vacío**: no define pesos, pares ni cobertura propios.
   `TestRepairReusesTeams` (3 tests) lo fija, incluido `LEVELS == ("hard","medium","soft")` de `teams`. ✔
9. **Arquitectura (R36/R37).** `grep` sobre `src/coetus/execution/` sin `httpx|requests|aiohttp|subprocess`
   fuera de `infrastructure/adapters/` → **vacío** (los dos únicos son `llm_agent_runner.py` y
   `shell_criterion_verifier.py`); `grep infrastructure` en `application/` → **vacío**; `grep logging|structlog`
   en `domain/`+`application/` → **vacío**. `tests/layout/` pasa **sin cambios** (12/12 verdes, ver
   hallazgo 4). ✔
10. **Contrato HTTP (R41/R42/R43).** Comparación nodo a nodo de `openapi.yaml` contra `HEAD`: **0**
    nodos de `paths`/`components.schemas` eliminados o alterados; lo nuevo de esta feature es
    `UnitAttemptResponse` y el `attempts` de `UnitOutcomeResponse` (con `$ref`, y **fuera** de
    `required` ⇒ con valor por defecto). `status` es `str`, así que `escalada` no cambia el esquema.
    Rutas: `/api/v1/executions` = `[post]`, `/api/v1/executions/{execution_id}` = `[get]` (idénticas a
    `HEAD`). `test_http_contract.py` y `TestExecutionsRouterScope::test_the_repair_does_not_add_any_route`
    (`paths == {"/api/v1/executions", "/api/v1/executions/{execution_id}"}`) lo fijan. ✔
11. **Migración `0004_rectificacion`.** `down_revision = "0003_ejecucion"`; `upgrade` añade
    `attempts` JSON `nullable=False` con `server_default=sa.text("'[]'")`; `downgrade` la elimina.
    Ejecutado por mí: upgrade → check (exit 0) → downgrade → upgrade, y además sobre una tabla con
    filas (la fila de la #5 recibe `'[]'`). El `server_default` no se declara en el modelo
    (`models.py:91`: `default=list`), que es justo por lo que `alembic check` sale limpio. ✔
12. **Trazabilidad dura R1–R43:** tabla de abajo, con el test concreto y el aserto clave. ✔
13. **49 tasks en `[x]`** (`grep -c` = 49; `0` en `[ ]`) y el trabajo existe. ✔
14. **`CHECKPOINTS.md` C1–C24:** abajo. ✔
15. **Ningún test sale a la red ni lanza procesos** salvo el del adaptador del criterio: todos los
    `httpx` de los tests usan `transport=` (`MockTransport` en `test_llm_agent_runner.py:81` y en los
    del clasificador) o `ASGITransport`; `grep "subprocess"` en `tests/` solo devuelve listas de
    nombres prohibidos, y el único test que ejecuta un comando real es
    `test_shell_criterion_verifier.py` (el adaptador del criterio, que existe para eso). La suite
    entera tarda ~2,5 s. ✔

## Trazabilidad requirements ↔ tests

- R1: [x] `test_run_execution.py::TestRunExecutionRepairN1::test_a_red_criterion_is_retried_with_the_same_agent_and_the_log`, `::test_the_outcome_records_the_two_attempts_and_delivers_the_unit` (el resultado que se registra ya lleva los dos intentos ⇒ la reparación fue antes)
- R2 (**NO DEBE**): [x] `TestRunExecutionRepairScope::test_an_agent_failure_is_not_retried` (`contexts == ["u1","u2","u3"]`, `UnitRepaired == []`), `::test_an_unavailable_artifact_is_not_retried` (`runner.contexts == []`), `::test_a_missing_dependency_is_not_retried`
- R3 (**NO DEBE**): [x] `::test_the_artifacts_are_reserved_only_once_per_unit` (`ArtifactReserved` de `u1` == `["src/u1.py"]` con un reintento de por medio)
- R4: [x] `TestRunExecutionRepairN1::test_a_red_criterion_is_retried_with_the_same_agent_and_the_log` (`[context.agent_id for context in contexts] == ["a-u1","a-u1"]`)
- R5: [x] `TestRunExecutionRepairN1::test_a_red_criterion_is_retried_with_the_same_agent_and_the_log` (`contexts[1].previous_error == "1 failed"`); `test_agent_context.py::TestAgentContextRetry::test_carries_the_previous_error_of_its_own_unit`, `::test_carries_no_previous_error_on_the_first_attempt`; `test_llm_agent_runner.py::TestLlmAgentRunnerRetryContext::test_the_retry_carries_the_previous_error` (`sent["intento_anterior"] == {"error": "1 failed"}`), `::test_the_first_attempt_does_not_carry_the_key`
- R6: [x] `TestRunExecutionRepairN2::test_the_second_retry_changes_the_agent_to_the_next_best_candidate` (`contexts[2].agent_id == "a-u2"`)
- R7: [x] `test_repair_rules.py::TestUnitLevel::test_takes_the_level_the_agent_covers_best` (`"hard"` para philosopher/astronaut/planner), `::test_a_three_way_tie_is_resolved_hard_then_medium_then_soft`, `::test_a_tie_between_medium_and_soft_is_resolved_by_the_medium`; `::TestNextBestAgent::test_takes_the_best_candidate_for_the_level`
- R8 (**NO DEBE**): [x] `TestNextBestAgent::test_excludes_the_agents_already_tried` (`{"a1","a2"}` → `None`); `TestRunExecutionRepairN2::test_the_changed_agent_is_not_one_already_tried`
- R9: [x] `TestRunExecutionRepairN3::test_without_a_candidate_the_unit_is_recomposed` (niveles `["original","n1","n3"]`, agente `a-u9` del catálogo); `test_repair_rules.py::TestRecomposeUnit::test_returns_none_when_the_composition_assigns_nobody_to_the_level`
- R10: [x] `TestRecomposeUnit::test_returns_the_agent_the_composition_assigns_to_that_level` (`hard` → `a1`, `medium` → `a2`); `TestRunExecutionRepairN3::test_without_a_candidate_the_unit_is_recomposed`
- R11: [x] `TestRunExecutionRepairN3::test_an_uncovered_recomposition_escalates_the_unit` (`reason == UNCOVERED_LEVEL_REASON`, `UnitEscalated` con ese motivo); `TestRecomposeUnit::test_propagates_the_uncovered_hard_error` (`pytest.raises(UncoveredHardArchetypeError)`)
- R12 (**NO DEBE**): [x] `TestNextLevel::test_the_first_retry_is_n1_and_the_second_is_n2`; `TestRunExecutionRepairN2::test_the_second_retry_changes_the_agent_to_the_next_best_candidate` (`["original","n1","n2"]` en orden) y `TestRunExecutionRepairN3::test_without_a_candidate_the_unit_is_recomposed` (`["original","n1","n3"]`)
- R13: [x] `TestRepairReusesTeams::test_it_imports_the_pure_functions_of_teams` (asertos sobre el fuente: los dos imports y `LEVELS/NO_MATCH_SCORE/coverage/level_coverage`), `::test_it_uses_the_same_levels_as_teams`
- R14 (**NO DEBE**): [x] `TestRepairReusesTeams::test_it_does_not_define_its_own_weights_pairs_or_coverage` (9 nombres prohibidos ausentes) + mi `grep` sobre `repair.py`
- R15: [x] `TestBudget::test_budget_exhausted_with_two_retries`; `TestRunExecutionRepairBudget::test_the_unit_budget_stops_at_three_attempts_and_escalates` (`len(contexts) == 3` **y** `len(verifier.calls) == 3`)
- R16: [x] `::test_the_unit_budget_stops_at_three_attempts_and_escalates` (`status == "escalada"`, `reason == BUDGET_EXHAUSTED_REASON`)
- R17: [x] `TestRunExecutionRepairGlobalBudget::test_the_global_budget_stops_the_execution_and_escalates` (`repair_global_budget=1` ⇒ 2 intentos), `::test_the_global_budget_is_shared_by_the_whole_execution`, `::test_the_global_budget_is_reset_for_each_execution`; el valor es configurable (`settings.execution_repair_global_budget`, `.env.example`, `main.py`)
- R18: [x] `::test_the_global_budget_stops_the_execution_and_escalates` (`reason == GLOBAL_BUDGET_EXHAUSTED_REASON`, `UnitEscalated` publicado)
- R19 (**NO DEBE**): [x] `TestRunExecutionRepairBudget::test_the_remaining_units_of_the_plan_are_not_processed` (`contexts == ["u1","u1","u1"]`, `outcomes == [("u1", 0)]`); `test_execution_entity.py::TestExecutionEscalation::test_units_without_an_outcome_do_not_break_the_closure` (`outcome_for("u2") is None`)
- R20: [x] `TestExecutionEscalation::test_an_escalated_unit_closes_the_execution_as_escalated`, `::test_the_escalation_wins_over_failed`, `::test_the_escalation_wins_over_completed`; `test_execution_status.py::TestOutcomeStatus::test_escalated_is_a_status_of_both_the_execution_and_the_outcome`; `TestRunExecutionRepairBudget::test_the_remaining_units_of_the_plan_are_not_processed` (`persisted_status == "escalada"`)
- R21: [x] `test_unit_outcome.py::TestUnitOutcomeEscalated::test_an_escalated_outcome_needs_a_reason` (`""`/`"   "` → `EmptyEscalationReasonError`)
- R22 (**NO DEBE**): [x] `::test_an_escalated_outcome_without_a_reason_is_rejected` (`None` → `EmptyEscalationReasonError`); `EmptyEscalationReasonError(ValidationError)` en `domain/exceptions/execution.py:49-54`
- R23: [x] `TestRunExecutionRepairInterface::test_an_interface_failure_escalates_without_any_retry` (`reason == INTERFACE_BROKEN_REASON`, ejecución `escalada`)
- R24 (**NO DEBE**): [x] el mismo test: `len(verifier.calls) == 1`, `attempts == ["original"]`, `bus.of_type("UnitRepaired") == []`
- R25: [x] `TestInterfaceFailure::test_the_reserved_code_means_a_broken_interface` (`2` sí; `0/1/3/127` no); `TestRunExecutionRepairInterface::test_another_non_zero_code_is_repaired` (código 1 ⇒ `["original","n1"]` y un `UnitRepaired`)
- R26: [x] `TestRunExecutionRepairUnavailable::test_without_a_readable_task_the_unit_escalates`, `::test_without_a_catalog_the_unit_escalates` (`reason == REPAIR_UNAVAILABLE_REASON`, ejecución `escalada`) — ver hallazgo 1
- R27: [x] `test_unit_attempt.py::TestUnitAttemptLevels::test_accepts_the_four_repair_levels` (`VALID_REPAIR_LEVELS == {"original","n1","n2","n3"}`), `::TestUnitAttemptValidation::test_an_attempt_that_failed_needs_a_reason`, `::test_an_attempt_that_passed_carries_no_reason`; `TestRunExecutionRepairN1::test_the_outcome_records_the_two_attempts_and_delivers_the_unit`
- R28: [x] `::test_the_outcome_records_the_two_attempts_and_delivers_the_unit` (`status == "entregada"` con `attempts`); `test_unit_outcome.py::TestUnitOutcomeAttempts::test_a_delivered_outcome_keeps_its_attempts`
- R29: [x] `test_execution_events.py::TestUnitRepaired::test_carries_the_level_and_the_agent_of_the_attempt` (payload y `aggregate_type == "Execution"`), `::test_the_three_repair_levels_travel_in_the_payload`; `TestRunExecutionRepairN1::test_the_repair_is_published_with_its_level_and_agent`, `TestRunExecutionRepairN2::test_the_changed_agent_is_not_one_already_tried`, `TestRunExecutionRepairN3::test_without_a_candidate_the_unit_is_recomposed`
- R30: [x] `test_execution_events.py::TestUnitEscalated::test_carries_the_reason_of_the_escalation`; `TestRunExecutionRepairBudget::test_the_escalation_and_the_closure_are_published` (`UnitEscalated` con motivo + `ExecutionFinished` con `status == "escalada"`)
- R31: [x] `test_executions_routes.py::TestGetExecutionEndpoint::test_returns_the_attempts_of_each_unit` (nivel, agente, `passed`, motivo y log de cada intento)
- R32: [x] `test_execution_repository.py::TestSQLAlchemyExecutionRepositoryAttempts::test_reconstructs_the_attempts_of_each_unit_in_order`, `::test_an_escalated_outcome_survives_the_round_trip`, `::test_an_outcome_without_attempts_is_stored_with_an_empty_list`, `::test_the_unique_still_rejects_a_second_outcome`; `alembic/versions/0004_rectificacion.py` + `alembic check` exit 0 (reproducido)
- R33 (**NO DEBE**): [x] `TestRunExecutionRepairScope::test_the_contract_is_untouched_by_a_repaired_run`, `::test_the_contract_is_untouched_by_an_escalated_run` (`_snapshot` de unidades/interfaces/agentes/artefactos/criterios/dependencias intacto); `test_agent_context.py::TestAgentContextRetry::test_does_not_touch_the_unit_nor_its_artifacts`, `::test_accepts_the_effective_agent_of_the_attempt`
- R34 (**NO DEBE**): [x] `::test_a_delivered_unit_is_not_asked_nor_verified_again` (`contexts == ["u2","u2","u3"]`, `attempts` de `u1` vacíos)
- R35 (**NO DEBE**): [x] el mismo test (`calls` sin ningún criterio de `u1`) + `TestRunExecutionRepairN1/N2/N3` (el bucle solo toca la unidad reparada)
- R36: [x] `tests/layout/test_layer_dependencies.py` (**sin cambios**, 3 tests verdes) + `test_repair_rules.py::TestRepairPurity::test_the_module_does_not_import_frameworks_network_or_logging`, `::test_the_rules_are_synchronous` (`iscoroutinefunction is False` para las 7 funciones)
- R37 (**NO DEBE**): [x] `tests/layout/test_execution_scope.py` (**sin cambios**, 6 tests verdes) + `TestRunExecutionScope::test_does_not_import_network_or_processes` (barrido `ast` del fuente) + mi `grep`
- R38: [x] `test_run_execution.py` entero con `FakeAgentRunner`, `FakeCriterionVerifier`, `FakeTaskReader`, `FakeAgentCatalog`, `InMemoryContractRepository`/`InMemoryExecutionRepository` y `RecordingEventBus` (`TestRunExecutionRepairN1/N2/N3/Budget/GlobalBudget/Interface/Unavailable/Scope`); sin red y sin procesos
- R39: [x] `application/interfaces/agent_catalog.py` (ABC con `find_by_id`/`list_agents`); `TestRunExecutionScope::test_the_repair_reads_through_its_two_ports` (`AgentCatalog.__abstractmethods__ == {"find_by_id","list_agents"}`)
- R40: [x] `test_agent_catalog_adapter.py::TestAgentCatalogAdapter::test_find_by_id_returns_the_agent_with_its_profile` (los tres arquetipos), `::test_find_by_id_returns_none_when_the_agent_is_not_there`, `::test_list_agents_returns_the_whole_catalog`; `AgentCatalogAdapter(AgentCatalog)` delega en `SQLAlchemyAgentRepository`
- R41 (**NO DEBE**): [x] `tests/layout/test_http_contract.py` (**sin cambios**: `EXISTING_PAIRS` intacto y `executions == {("POST","/api/v1/executions"), ("GET","/api/v1/executions/{execution_id}")}`); `TestExecutionsRouterScope::test_only_declares_get_and_post`, `::test_declares_exactly_the_two_execution_endpoints`, `::test_the_repair_does_not_add_any_route`; comparación de `openapi.yaml` contra `HEAD` sin nodos eliminados
- R42: [x] `TestGetExecutionEndpoint::test_returns_the_attempts_of_each_unit`, `::test_returns_an_empty_attempts_list_when_there_were_none` (`[]` como la #5); `schemas.py:186` `attempts: list[UnitAttemptResponse] = Field(default_factory=list)` (fuera de `required` en el OpenAPI)
- R43: [x] `::test_returns_the_escalated_status_of_the_execution_and_of_the_unit` (`body["status"] == "escalada"`, `units[1]["status"] == "escalada"` y su motivo); `test_execution_status.py::TestOutcomeStatus::test_escalated_is_a_status_of_both_the_execution_and_the_outcome`

## Tasks completas

T1–T49: **[x]** (49/49). `grep -c '^- \[x\]' specs/rectificacion/tasks.md` = `49`; `[ ]` = `0`.
El trabajo de cada una existe en el árbol (ficheros del §1 de `progress/impl_rectificacion.md`,
verificados uno a uno durante la revisión).

## Checkpoints

- C1: [x] `pytest tests/ -v` → `472 passed`, exit 0
- C2: [x] `./init.sh` verde (exit 0, `[OK] Entorno listo`)
- C3: [x] sin `print()` en `src/` (grep: NONE)
- C4: [x] sin `TODO`/`FIXME`/`XXX` en `src/`, `tests/` ni `alembic/` (grep: NONE)
- C5: [x] sin ficheros temporales sin borrar (nada de `.db`/`.orig`/`.rej`/`.workspace` en el repo; `.workspace/` está en `.gitignore`)
- C6: [x] el dominio de `execution` no importa `infrastructure/` ni `application/` (importa `teams/domain/services/…`, permitido por `architecture.md` «Vocabulario de dominio compartido» y exigido por R13)
- C7: [x] la aplicación de `execution` no importa `infrastructure/` (grep en `application/`: NONE)
- C8: [x] `AgentCatalog` (puerto en `application/interfaces/`) + `AgentCatalogAdapter` (en `infrastructure/adapters/`) delega en el repositorio de `agents`; ningún import directo de `infrastructure` de otro módulo
- C9: [x] `UnitAttempt` es `@dataclass(frozen=True)`; `Execution` sigue `@dataclass`; `UnitOutcome`/`AgentContext` `frozen=True`
- C10: [x] `EmptyEscalationReasonError(ValidationError)` → `ValidationError(DomainException)` del shared kernel
- C11: [x] `UnitAttemptDTO` `frozen=True` con datos primitivos y `from_entity`
- C12: [x] `RunExecution.execute` es `async def execute(...) -> ExecutionDTO`; `GetExecution` (query) no publica eventos
- C13: [x] `SQLAlchemyExecutionRepository(ExecutionRepository)`; `AgentCatalogAdapter(AgentCatalog)` con los dos `@abstractmethod` implementados
- C14: [x] `AgentCatalogAdapter` lleva el sufijo `Adapter`; el repositorio `SQLAlchemy*`; la query `GetExecution` (interrogativa). (Mismo precedente de nombres que la #5 para `LlmAgentRunner`/`ShellCriterionVerifier`, que esta feature no toca)
- C15: [x] el DTO nuevo lleva sufijo `DTO` (`UnitAttemptDTO`)
- C16: [x] no se añaden handlers de eventos (N/A)
- C17: [x] el logging nuevo (`main.py`) usa `get_logger(__name__)` de `shared.infrastructure.logger`
- C18: [x] ni `structlog` ni `logging` en `domain/` ni `application/` de `execution` (grep: NONE)
- C19: [x] cada `R1`–`R43` tiene al menos un test concreto que lo verifica (tabla de arriba)
- C20: [x] las 49 tasks en `[x]`
- C21: [x] mapa `R<n> → test` documentado en `progress/impl_rectificacion.md` §2
- C22: [x] migración `0004_rectificacion` existe y funciona (upgrade / downgrade / upgrade, y sobre tabla con filas)
- C23: [x] `alembic upgrade head` sin errores; `alembic check` exit 0
- C24: [x] `openapi.yaml` regenerado e **idempotente** (dos ejecuciones idénticas y coincidentes con el fichero commiteado)

## Hallazgos (no bloqueantes)

1. **R26 / T41 — la palabra «sin ningún reintento».** `tasks.md` T41 pide que, sin tarea legible o
   sin catálogo, la unidad escale «sin ningún reintento»; la implementación hace **un** intento
   original y **un** N1 antes de escalar (`run_execution.py:272-277`: `next_level` manda, y solo
   después se leen los puertos). Eso es lo que exigen R4 y R12 y lo que dice el pseudo-código del
   §5.3 del `design.md`, así que la implementación **obedece a los requirements y al diseño** y el
   texto de T41 es el que está de más; el implementer lo documenta como desviación 5 y el test lo
   fija (`attempts == ["original","n1"]`, `UnitRepaired == ["n1"]`, motivo
   `REPAIR_UNAVAILABLE_REASON`). No requiere cambio de código; si el humano quiere, se ajusta la
   redacción de T41 en la spec.
2. **`scripts/export_openapi.py` con el `DB_URL` por defecto.** Con el `.env` del repo
   (`postgresql+asyncpg://…`) el script revienta con `ModuleNotFoundError: No module named 'asyncpg'`
   en esta máquina, porque `create_app()` construye el engine al importar `coetus.main`. Con un
   `DB_URL` válido (`sqlite+aiosqlite:///…`) funciona y es idempotente, y el `openapi.yaml`
   commiteado coincide con lo regenerado. Es una limitación del entorno y **anterior** a esta
   feature (afecta igual a la #4 y la #5), no un defecto de la #6.
3. **`docs/architecture.md` no lista `UnitEscalated`.** El catálogo de eventos del módulo
   `execution` (`architecture.md:160`) nombra `UnitRepaired` pero no `UnitEscalated`, que es el
   nombre que el `design.md` §1 adopta «a criterio del encargo». El §3 del propio diseño prohíbe
   tocar `docs/` en esta feature, así que lo dejo pasar como nota para el humano.
4. **«Sin cambios» de los tests de layout: verificado por inspección, no por `git diff`.**
   `tests/layout/*.py` están **sin commitear** desde la #4/#5 (todo el trabajo de #3–#6 está en el
   árbol de trabajo sobre `58e04fa`), así que no puedo diferenciarlos contra su versión anterior.
   Lo que sí he comprobado: los tres ficheros existen, pasan **12/12** y siguen afirmando
   exactamente lo que fija el §10 del diseño (cuatro comandos, los dos adaptadores de IO, los pares
   HTTP congelados, `GET`+`POST` en `/api/v1/executions`), sin rastro del campo `attempts` ni de
   ninguna ruta nueva. No hay indicio de cambio; solo ausencia de evidencia de git.
5. **R17 — cobertura de la *configurabilidad*.** El techo global es configurable
   (`settings.execution_repair_global_budget`, documentado en `.env.example:68-72` y cableado en
   `main.py`), pero `tests/config/test_settings.py` no tiene un test que lea esa variable del
   entorno; la traza de R17 se apoya en el comportamiento del presupuesto
   (`TestRunExecutionRepairGlobalBudget`) y en la inspección del wiring. Es el mismo patrón que
   `execution_workspace_root` en la #5, así que no lo cuento como falta de trazabilidad, pero
   añadir el test de settings sería una mejora barata.

## Cambios requeridos

Ninguno.

Sin cambios requeridos. **APPROVED.**

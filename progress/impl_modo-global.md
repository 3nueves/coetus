# Implementación — Feature #13 `modo-global`

`POST /api/v1/teams/assign`: reparte de una sola vez todas las tareas del backlog sin equipo, en
bucle, reservando agentes y clonando solo cuando una tarea `must` se queda sin nadie libre. El modo
local (`POST /api/v1/teams/compose`) no se toca: el global reutiliza `compose_team`.

## Alcance

### Ficheros nuevos

| Fichero | Qué es |
|---|---|
| `src/coetus/teams/application/interfaces/task_backlog.py` | Puerto `TaskBacklog` |
| `src/coetus/teams/application/interfaces/agent_cloner.py` | Puerto `AgentCloner` |
| `src/coetus/teams/application/dtos/backlog_task.py` | DTO `BacklogTask` |
| `src/coetus/teams/application/dtos/assignment_dto.py` | DTOs `AssignmentDTO`, `TaskAssignmentDTO`, `CloneDTO` |
| `src/coetus/teams/application/commands/assign_teams.py` | `AssignTeams` + `candidate_count`, `order_backlog`, `plan_assignments`, `AssignmentPlan` |
| `src/coetus/teams/infrastructure/adapters/backlog_adapter.py` | `BacklogAdapter` |
| `src/coetus/teams/infrastructure/adapters/agent_cloner_adapter.py` | `AgentClonerAdapter` |
| `tests/teams/test_use_cases/test_assign_teams.py` | Orden, bucle, exclusiva, clonado y caso de uso |
| `tests/teams/test_presentation/test_teams_assign_routes.py` | Endpoint de punta a punta |
| `tests/teams/test_infrastructure/test_backlog_adapter.py` | Adaptador del backlog |
| `tests/teams/test_infrastructure/test_agent_cloner_adapter.py` | Adaptador del clonador |
| `tests/layout/test_teams_global_scope.py` | Alcance y pureza del reparto global |

### Ficheros modificados

| Fichero | Qué cambia |
|---|---|
| `src/coetus/teams/application/interfaces/team_repository.py` | `list_assigned_task_ids` |
| `src/coetus/teams/infrastructure/repositories/team_repository.py` | Implementación de `list_assigned_task_ids` |
| `src/coetus/teams/infrastructure/presentation/schemas.py` | `CloneResponse`, `TaskAssignmentResponse`, `AssignmentResponse` |
| `src/coetus/teams/infrastructure/presentation/deps.py` | `get_assign_teams` |
| `src/coetus/teams/infrastructure/presentation/routes.py` | `POST /assign` |
| `openapi.yaml` | Regenerado (operación nueva, solo adiciones) |
| `tests/teams/test_infrastructure/test_team_repository.py` | Tests de `list_assigned_task_ids` |
| `tests/layout/test_http_contract.py` | `TEAMS_ASSIGN_PAIRS` y su test |
| `tests/layout/test_openapi.py` | Incluye la operación de reparto |
| `tests/teams/test_presentation/test_teams_routes.py` | Fija la respuesta del modo local (sin tocar los tests existentes) |

**No cambian:** `main.py`, `domain/` de `teams`, `agents/`, `tasks/`, `execution/`, `shared/`,
`config/`, `alembic/`, ni el endpoint `POST /api/v1/teams/compose`.

## Trazabilidad `R<n>` → test

| Requirement | Test |
|---|---|
| R1 | `test_assign_teams.py::TestAssignTeams::test_assigns_every_task_without_a_team_in_one_operation`, `test_teams_assign_routes.py::test_returns_200_with_the_assignment_of_every_task` |
| R2 | `test_assign_teams.py::TestAssignTeams::test_tasks_that_already_have_a_team_are_left_out`, `test_team_repository.py::test_lists_the_task_ids_that_already_have_a_team`, `test_a_task_without_a_team_is_not_listed` |
| R3 | `test_teams_global_scope.py::test_the_global_reparto_reads_through_local_ports`, `test_backlog_adapter.py::test_reads_every_task_of_the_backlog` |
| R4 | `test_assign_teams.py::TestAssignTeams::test_an_empty_backlog_returns_an_empty_result`, `test_teams_assign_routes.py::test_an_empty_reparto_is_200_with_an_empty_list` |
| R5 | `test_assign_teams.py::TestAssignTeams::test_returns_the_team_its_members_its_score_and_its_explanation`, `test_teams_assign_routes.py::test_returns_200_with_the_assignment_of_every_task` |
| R6 | `test_assign_teams.py::TestAssignTeams::test_returns_the_unplaced_tasks_with_their_reason_and_keeps_assigning_the_rest`, `TestPlanAssignments::test_a_non_must_task_without_a_free_agent_is_not_placed_with_its_reason`, `test_teams_assign_routes.py::test_returns_the_unplaced_task_with_its_reason` |
| R7 | `test_assign_teams.py::TestAssignTeams::test_returns_the_unplaced_tasks_with_their_reason_and_keeps_assigning_the_rest` |
| R8 | `test_assign_teams.py::TestAssignTeams::test_returns_the_tasks_in_the_reparto_order`, `test_teams_assign_routes.py::test_returns_200_with_the_assignment_of_every_task` |
| R9 | `test_assign_teams.py::TestAssignTeams::test_saves_each_composed_team_linked_to_its_task`, `test_does_not_save_any_team_for_an_unplaced_task` |
| R10 | `test_assign_teams.py::TestAssignTeams::test_publishes_team_composed_for_every_assigned_team` |
| R11 | `test_assign_teams.py::TestOrderBacklog::test_orders_by_criticity_must_should_could` |
| R12 | `test_assign_teams.py::TestOrderBacklog::test_a_dependency_goes_before_the_task_that_depends_on_it`, `test_backlog_adapter.py::test_the_backlog_has_no_declared_dependencies_while_tasks_does_not_model_them` |
| R13 | `test_assign_teams.py::TestOrderBacklog::test_the_task_with_fewer_candidates_goes_first` |
| R14 | `test_assign_teams.py::TestOrderBacklog::test_ties_are_broken_by_task_id` |
| R15 | `test_assign_teams.py::TestOrderBacklog::test_the_candidate_count_uses_the_pure_hard_coverage` |
| R16 | `test_assign_teams.py::TestOrderBacklog::test_a_cycle_does_not_stop_the_reparto_and_keeps_a_deterministic_order` |
| R17 | `test_assign_teams.py::TestAssignTeams::test_the_order_is_computed_once_over_the_whole_catalog` |
| R18 | `test_assign_teams.py::TestPlanAssignments::test_an_agent_is_not_assigned_to_two_tasks` |
| R19 | `test_assign_teams.py::TestPlanAssignments::test_the_assigned_agents_are_not_candidates_of_the_next_task` |
| R20 | `test_assign_teams.py::TestPlanAssignments::test_a_must_task_without_a_free_agent_clones_the_best_covering_profile` |
| R21 | `test_assign_teams.py::TestPlanAssignments::test_a_non_must_task_without_a_free_agent_is_not_placed_with_its_reason` |
| R22 | `test_assign_teams.py::TestPlanAssignments::test_a_task_whose_hard_is_uncovered_is_returned_with_its_reason` |
| R23 | `test_assign_teams.py::TestPlanAssignments::test_a_must_task_whose_hard_is_uncovered_does_not_clone` |
| R24 | `test_agent_cloner_adapter.py::test_saves_the_clone_with_its_profile_and_its_name`, `test_assign_teams.py::TestAssignTeams::test_persists_the_clone_in_the_catalog` |
| R25 | `test_assign_teams.py::TestAssignTeams::test_returns_the_clone_in_the_result_of_the_cloned_task`, `test_teams_assign_routes.py::test_returns_the_clone_of_the_task_that_was_cloned` |
| R26 | `test_assign_teams.py::TestPlanAssignments::test_the_clone_is_a_different_agent_so_the_original_keeps_its_exclusivity` |
| R27 | `test_assign_teams.py::TestPlanAssignments::test_clones_at_most_one_agent_per_task` |
| R28 | `test_assign_teams.py::TestPlanAssignments::test_a_second_clone_of_the_same_source_gets_the_next_ordinal` |
| R29 | `test_teams_global_scope.py::test_the_global_reparto_reuses_the_pure_composition`, `test_assign_teams.py::TestAssignTeams::test_returns_the_team_its_members_its_score_and_its_explanation` |
| R30 | `test_teams_global_scope.py::test_the_global_reparto_reuses_the_pure_composition` |
| R31 | `test_teams_routes.py::test_the_local_composition_endpoint_keeps_its_response` (más los tests de `tests/teams/test_domain/` y `test_compose_team.py`, **sin cambios**, verdes) |
| R32 | `test_teams_global_scope.py::test_the_global_reparto_does_not_use_network_or_processes` |
| R33 | Verificación manual: `python -m alembic check` = «No new upgrade operations detected» y `git status --short alembic/` vacío |
| R34 | `test_http_contract.py::test_the_existing_http_contract_is_frozen`, `test_the_assign_route_does_not_collide_with_the_existing_ones` |
| R35 | `test_openapi.py::test_openapi_yaml_matches_the_app_schema`, `test_openapi_includes_the_assign_operation` |

## Decisiones y desvíos

- **Sin desvíos funcionales.** El reparto se implementa como «el local en bucle»: el orden se
  calcula una sola vez con el catálogo completo (R17); el origen del clon sale siempre del catálogo
  original; `UncoveredHardArchetypeError` se captura dentro del bucle, por tarea (R7); `taken` se
  actualiza con los `member_ids` del equipo elegido.
- **Ajuste necesario en `test_http_contract.py`.** El par nuevo comparte el prefijo `/api/v1/teams`
  de `EXISTING_PREFIXES`, así que el test congelado resta `TEAMS_ASSIGN_PAIRS` del conjunto
  observado. `EXISTING_PAIRS` **no se toca** y la aserción sigue siendo `existing == EXISTING_PAIRS`;
  sin esa resta, el test incluiría la ruta nueva y fallaría por diseño.
- **Dependencias del backlog.** `BacklogAdapter` devuelve `dependencies=()`, la costura explícita del
  `design.md` §5: `tasks` no modela hoy `depende_de` y añadirlo queda fuera del alcance. El criterio
  de orden por dependencias ya está implementado y probado (R12), solo espera que alguien las declare.
- **El clon se guarda antes que el equipo** en el bucle (mismo orden por plan); `teams.member_ids` es
  JSON sin clave foránea, así que el orden no cambia el resultado.
- **`require_api_key` en `POST /assign`**: se añade como en `POST /compose` (endpoint que muta); con
  `API_KEY` vacía no cambia nada.

## Verificación

- Baseline: **917 tests** verdes antes de la feature.
- Final: **960 tests** verdes (`./init.sh` exit 0).
- `ruff check src tests alembic`: limpio.
- `python -m alembic check`: 0 operaciones nuevas; `git status --short alembic/` vacío (R33).
- `openapi.yaml` regenerado con `python scripts/export_openapi.py`: solo adiciones
  (`git diff openapi.yaml | grep -c "^-"` = 0) e idempotente (R35).

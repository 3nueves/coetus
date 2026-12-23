# Review — feature 13 `modo-global`

**Veredicto:** APPROVED

**Alcance revisado:** `POST /api/v1/teams/assign` (el modo global = el local en bucle). La única
feature en `in_progress` en `feature_list.json` es la #13 `modo-global` (verificado).

**Verificación ejecutada (no solo leída):**

- `./init.sh` → **exit 0**, «Entorno listo»; `python3 -m pytest tests/ -v` → **960 passed**.
- `ruff check src tests alembic` → **All checks passed**.
- `.venv/bin/python -m alembic check` → **«No new upgrade operations detected»**;
  `git status --short alembic/` → **vacío**.
- **OpenAPI idempotente de verdad:** copia del repo en `$TMPDIR` y `python scripts/export_openapi.py`
  **dos veces** (`DB_URL=sqlite+aiosqlite:///:memory:`) → los tres ficheros (antes, run1, run2) con el
  **mismo sha256 `c9878cf…ad08b`**; contiene `/api/v1/teams/assign` (`openapi.yaml:212`).
  `git diff openapi.yaml` → **112 líneas añadidas, 0 borradas**.
- **Mutaciones en copia en `$TMPDIR`** (nunca en el repo) para comprobar que los tests no son
  decorativos: (A) sustituir el `except UncoveredHardArchetypeError` por un tipo que no se lanza →
  **6 tests en rojo**; (B) quitar `candidate_counts` de la clave de orden → **2 en rojo**, incluido
  `test_the_order_is_computed_once_over_the_whole_catalog` (el test de R17). Restaurado → 27 passed.

## Trazabilidad requirements ↔ tests

| R | Cobertura | Test(s) |
|---|---|---|
| R1 | [x] | `test_assign_teams.py::TestAssignTeams::test_assigns_every_task_without_a_team_in_one_operation` (línea 380), `test_teams_assign_routes.py::test_returns_200_with_the_assignment_of_every_task` (102) |
| R2 | [x] | `test_assign_teams.py::TestAssignTeams::test_tasks_that_already_have_a_team_are_left_out` (401), `test_team_repository.py::test_lists_the_task_ids_that_already_have_a_team` (65), `test_a_task_without_a_team_is_not_listed` (78) |
| R3 | [x] | `test_teams_global_scope.py::test_the_global_reparto_reads_through_local_ports` (43), `test_backlog_adapter.py::test_reads_every_task_of_the_backlog` (37) |
| R4 | [x] | `test_assign_teams.py::TestAssignTeams::test_an_empty_backlog_returns_an_empty_result` (554), `test_teams_assign_routes.py::test_an_empty_reparto_is_200_with_an_empty_list` (154) |
| R5 | [x] | `test_assign_teams.py::TestAssignTeams::test_returns_the_team_its_members_its_score_and_its_explanation` (418), `test_teams_assign_routes.py::test_returns_200_with_the_assignment_of_every_task` (102) |
| R6 | [x] | `test_assign_teams.py::TestAssignTeams::test_returns_the_unplaced_tasks_with_their_reason_and_keeps_assigning_the_rest` (437), `TestPlanAssignments::test_a_non_must_task_without_a_free_agent_is_not_placed_with_its_reason` (294), `test_teams_assign_routes.py::test_returns_the_unplaced_task_with_its_reason` (119) |
| R7 | [x] | `test_assign_teams.py::TestAssignTeams::test_returns_the_unplaced_tasks_with_their_reason_and_keeps_assigning_the_rest` (437) — mutación (A) lo tumba junto a otros 5 |
| R8 | [x] | `test_assign_teams.py::TestAssignTeams::test_returns_the_tasks_in_the_reparto_order` (457), `test_teams_assign_routes.py::test_returns_200_with_the_assignment_of_every_task` (102) |
| R9 | [x] | `test_assign_teams.py::TestAssignTeams::test_saves_each_composed_team_linked_to_its_task` (477), `test_does_not_save_any_team_for_an_unplaced_task` (494) |
| R10 | [x] | `test_assign_teams.py::TestAssignTeams::test_publishes_team_composed_for_every_assigned_team` (505) |
| R11 | [x] | `test_assign_teams.py::TestOrderBacklog::test_orders_by_criticity_must_should_could` (163) |
| R12 | [x] | `test_assign_teams.py::TestOrderBacklog::test_a_dependency_goes_before_the_task_that_depends_on_it` (175), `test_backlog_adapter.py::test_the_backlog_has_no_declared_dependencies_while_tasks_does_not_model_them` (47) |
| R13 | [x] | `test_assign_teams.py::TestOrderBacklog::test_the_task_with_fewer_candidates_goes_first` (186) — mutación (B) lo tumba |
| R14 | [x] | `test_assign_teams.py::TestOrderBacklog::test_ties_are_broken_by_task_id` (196) |
| R15 | [x] | `test_assign_teams.py::TestOrderBacklog::test_the_candidate_count_uses_the_pure_hard_coverage` (217) |
| R16 | [x] | `test_assign_teams.py::TestOrderBacklog::test_a_cycle_does_not_stop_the_reparto_and_keeps_a_deterministic_order` (206) |
| R17 | [x] | `test_assign_teams.py::TestAssignTeams::test_the_order_is_computed_once_over_the_whole_catalog` (562) — mutación (B) lo tumba. Ver Observación 1 |
| R18 | [x] | `test_assign_teams.py::TestPlanAssignments::test_an_agent_is_not_assigned_to_two_tasks` (234) |
| R19 | [x] | `test_assign_teams.py::TestPlanAssignments::test_the_assigned_agents_are_not_candidates_of_the_next_task` (255) |
| R20 | [x] | `test_assign_teams.py::TestPlanAssignments::test_a_must_task_without_a_free_agent_clones_the_best_covering_profile` (275) |
| R21 | [x] | `test_assign_teams.py::TestPlanAssignments::test_a_non_must_task_without_a_free_agent_is_not_placed_with_its_reason` (294) |
| R22 | [x] | `test_assign_teams.py::TestPlanAssignments::test_a_task_whose_hard_is_uncovered_is_returned_with_its_reason` (316) |
| R23 | [x] | `test_assign_teams.py::TestPlanAssignments::test_a_must_task_whose_hard_is_uncovered_does_not_clone` (326) |
| R24 | [x] | `test_agent_cloner_adapter.py::test_saves_the_clone_with_its_profile_and_its_name` (30), `test_assign_teams.py::TestAssignTeams::test_persists_the_clone_in_the_catalog` (522) |
| R25 | [x] | `test_assign_teams.py::TestAssignTeams::test_returns_the_clone_in_the_result_of_the_cloned_task` (537), `test_teams_assign_routes.py::test_returns_the_clone_of_the_task_that_was_cloned` (134) |
| R26 | [x] | `test_assign_teams.py::TestPlanAssignments::test_the_clone_is_a_different_agent_so_the_original_keeps_its_exclusivity` (337) |
| R27 | [x] | `test_assign_teams.py::TestPlanAssignments::test_clones_at_most_one_agent_per_task` (351) |
| R28 | [x] | `test_assign_teams.py::TestPlanAssignments::test_a_second_clone_of_the_same_source_gets_the_next_ordinal` (364) |
| R29 | [x] | `test_teams_global_scope.py::test_the_global_reparto_reuses_the_pure_composition` (51), `test_assign_teams.py::TestAssignTeams::test_returns_the_team_its_members_its_score_and_its_explanation` (418) |
| R30 | [x] | `test_teams_global_scope.py::test_the_global_reparto_reuses_the_pure_composition` (51) |
| R31 | [x] | `test_teams_routes.py::test_the_local_composition_endpoint_keeps_its_response` (144) + `tests/teams/test_domain/` y `test_compose_team.py` **byte-idénticos** y verdes |
| R32 | [x] | `test_teams_global_scope.py::test_the_global_reparto_does_not_use_network_or_processes` (31) |
| R33 | [x] | **Verificación** (T25, sin test pytest): `alembic check` = «No new upgrade operations detected», `git status --short alembic/` vacío, ningún `persistence/models.py` tocado. Ver Observación 2 |
| R34 | [x] | `test_http_contract.py::test_the_existing_http_contract_is_frozen` (35) y `test_the_assign_route_does_not_collide_with_the_existing_ones` (56). Ver Observación 3 |
| R35 | [x] | `test_openapi.py::test_openapi_yaml_matches_the_app_schema` (11), `test_openapi_includes_the_assign_operation` (23) + idempotencia real comprobada en `$TMPDIR` |

## Tasks completas

`specs/modo-global/tasks.md`: **26 tasks, 0 `[ ]`, 26 `[x]`** (verificado con `grep -c`.

- T1 [x] · T2 [x] · T3 [x] · T4 [x] · T5 [x] · T6 [x] · T7 [x] · T8 [x] · T9 [x] · T10 [x] ·
  T11 [x] · T12 [x] · T13 [x] · T14 [x] · T15 [x] · T16 [x] · T17 [x] · T18 [x] · T19 [x] ·
  T20 [x] · T21 [x] · T22 [x] · T23 [x] · T24 [x] · T25 [x] · T26 [x]

T20 se marca `[x]` con un **desvío documentado** (ver Observación 3): el par nuevo está en su propio
conjunto (`TEAMS_ASSIGN_PAIRS`) y `EXISTING_PAIRS` no se toca, pero el cuerpo de
`test_the_existing_http_contract_is_frozen` **sí** cambió (resta `TEAMS_ASSIGN_PAIRS` del conjunto
observado). Justificado en `progress/impl_modo-global.md` §Decisiones.

## Comprobaciones específicas del encargo

1. **El modo local NO se toca (R31).** `git diff --name-only HEAD -- src/coetus/teams/domain/`
   → **vacío**. `compose_team` (`composition.py:21`), `team_score` (`affinity.py:90`), `coverage`
   (71), `best_level_coverage` (44) y `match_score` (26) **sin cambios**; el comando global los
   **usa** (`assign_teams.py:24-29`, `37-43`, `101-117`, `158`). `tests/teams/test_domain/` y
   `test_compose_team.py` **sin cambios** y verdes.
2. **El global no reimplementa nada (R29, R30).** `assign_teams.py` llama a `compose_team(required, free)`
   (línea 158) y delega el recuento de candidatos en `best_level_coverage` (línea 42). El fichero no
   contiene `ARCHETYPE_RELATIONS` ni `AFFINITY_WEIGHTS` (lo fija `test_teams_global_scope.py:51-57`).
3. **El contrato existente no se rompe (R34).** `EXISTING_PAIRS` **idéntico** (`test_http_contract.py:4-11`);
   `git diff src/coetus/teams/infrastructure/presentation/routes.py` solo **añade** `/assign`
   (líneas 28-33). `openapi.yaml`: 112 adiciones, 0 borrados.
4. **`openapi.yaml` regenerado e idempotente (R35).** Verificado regenerando dos veces fuera del árbol:
   hashes idénticos y `/api/v1/teams/assign` presente (línea 212).
5. **Sin migración (R33).** `alembic check` = 0; `git status --short alembic/` vacío; ningún
   `persistence/models.py` modificado.
6. **Sin red ni procesos (R32).** `grep` sobre `teams/domain` y `teams/application`:
   **ningún** import de `httpx`/`subprocess`/`requests`/`aiohttp`.
7. **El orden se calcula UNA vez (R17).** `assign_teams.py:210-214`: `candidate_counts` se computa una
   sola vez sobre el **catálogo completo** (`agents`) y `order_backlog` se llama una vez, antes de
   `plan_assignments` (215). No se recalcula dentro del bucle.
8. **El origen del clon sale SIEMPRE del catálogo original (no se clona un clon).** `assign_teams.py:126`
   (`original = list(agents)`) y `:140` (`best_clone_source(required, original)`). El catálogo efectivo
   (`effective`, línea 127/153) solo se usa para componer, nunca como origen del clon.
9. **Un reparto parcial no rompe la operación (R7).** El `try/except UncoveredHardArchetypeError`
   está **dentro** del `for` por tarea (`assign_teams.py:157-170`), con `continue` a la siguiente.
   La mutación (A) —quitarlo— pone **6 tests** en rojo.
10. **`taken` se actualiza con los `member_ids` del equipo elegido** (`assign_teams.py:172`), no con los
    candidatos evaluados ni con el origen del clon.

## Checkpoints

- C1: [x] 960 tests verdes (`pytest tests/ -v`).
- C2: [x] `./init.sh` exit 0.
- C3: [x] Sin `print()` de debug en los ficheros nuevos/modificados (grep).
- C4: [x] Sin TODOs sin issue.
- C5: [x] Sin temporales sin borrar (los untracked son ficheros legítimos de la feature).
- C6: [x] `teams/domain` no importa `infrastructure/` ni `application/`.
- C7: [x] `teams/application` no importa `infrastructure/` (grep vacío; `assign_teams` solo importa puertos).
- C8: [x] Cross-module por puertos + adaptadores (`BacklogAdapter`, `AgentClonerAdapter`); wiring en `deps.py:46-57`.
- C9: [x] `BacklogTask`, `CloneDTO`, `TaskAssignmentDTO`, `AssignmentDTO` son `@dataclass(frozen=True)`.
- C10: [x] La nueva lógica reutiliza `UncoveredHardArchetypeError` (heredada de `DomainException`); no hay excepción nueva.
- C11: [x] DTOs `frozen` reutilizando DTOs anidados existentes (`TeamMemberResult`, `TeamScoreResult`, `TeamExplanation`), como el `TeamResult` del modo local; ninguna entidad de dominio.
- C12: [x] `AssignTeams.execute` es `async def`; no se añaden queries nuevas.
- C13: [x] `SQLAlchemyTeamRepository.list_assigned_task_ids` (`team_repository.py:38`) implementa el método abstracto del port (`interfaces/team_repository.py:20`).
- C14: [x] Nombres correctos (`AssignTeams`, `BacklogAdapter`, `AgentClonerAdapter`, `SQLAlchemy*`).
- C15: [x] DTOs nuevos con sufijo `DTO` (`CloneDTO`, `TaskAssignmentDTO`, `AssignmentDTO`). `BacklogTask` lo manda el diseño sin sufijo — ver Observación 4.
- C16: [x] No se añaden handlers (N/A).
- C17: [x] No se añade logging (N/A).
- C18: [x] `teams/domain` y `teams/application` sin `structlog`/`logging` (grep vacío).
- C19: [x] Cada `R1`–`R35` con cobertura (R33 por verificación T25, ver Observación 2).
- C20: [x] Las 26 tasks en `[x]`.
- C21: [x] Mapa `R<n> → test` documentado en `progress/impl_modo-global.md`.
- C22: [x] No se añaden modelos ni columnas → sin migración (N/A).
- C23: [x] `alembic check` sin operaciones nuevas.
- C24: [x] `openapi.yaml` regenerado, con la operación nueva e idempotente.

## Observaciones (ninguna bloqueante)

1. **R17 — la aserción es real pero no discrimina «una vez».** El test
   `test_the_order_is_computed_once_over_the_whole_catalog` (`test_assign_teams.py:562`) sí detecta que
   el orden usa los recuentos del **catálogo completo** (mutación (B) → rojo), pero **no** detectaría
   una reordenación por vuelta sobre los agentes libres: en su escenario la reserva de la primera tarea
   no cambia el orden relativo, así que ambas implementaciones darían `["z-task", "a-task"]`. La
   propiedad «se calcula una sola vez, antes de asignar» queda fijada por **lectura del código**
   (`assign_teams.py:210-214`), no por el test. Un escenario donde el recuento de la segunda tarea
   cambie tras la primera reserva lo cerraría del todo.
2. **R33 no tiene test pytest.** El spec lo define como **verificación** (T25: `alembic check`) y el
   checkpoint C22/C23 también. Cumplido tal cual, pero no existe ningún test en `tests/` que lo
   garantice de forma automática (`grep -rn alembic tests/` vacío).
3. **Desvío documentado en `tests/layout/test_http_contract.py`.** `EXISTING_PAIRS` **no** se toca y
   `TEAMS_ASSIGN_PAIRS` está en su propio conjunto (`test_http_contract.py:19`), pero el cuerpo de
   `test_the_existing_http_contract_is_frozen` **sí** cambió: resta `TEAMS_ASSIGN_PAIRS` del conjunto
   observado (líneas 35-41), porque la ruta nueva comparte el prefijo `/api/v1/teams` de
   `EXISTING_PREFIXES`. Es lo contrario de la letra de T20 («sigue verde tal cual»), pero **no debilita
   la congelación**: la aserción sigue siendo `existing == EXISTING_PAIRS` y el par nuevo se fija aparte
   y de forma exacta (`assign == TEAMS_ASSIGN_PAIRS`, línea 60). Está justificado en
   `progress/impl_modo-global.md` §Decisiones. Sin esta resta, el test habría fallado con la ruta nueva.
4. **`BacklogTask` sin sufijo `DTO`.** La convención `conventions.md` («Clase (DTO) nueva → `PascalCase` +
   `DTO`») sugeriría `BacklogTaskDTO`. El nombre lo fija el `design.md` §5 y `tasks.md` T1, y es un
   read-model de entrada (no una respuesta HTTP); se respeta el diseño. Anotado, no bloqueante.
5. **`test_teams_routes.py` aparece como modificado pero solo por adición.** El encargo pedía «sin
   cambios» en `test_teams_routes.py`, pero T22 **ordena** añadir ahí
   `test_the_local_composition_endpoint_keeps_its_response` (líneas 144-182). El diff es **puramente
   aditivo**: ningún test existente cambia. `tests/teams/test_domain/` y `test_compose_team.py` sí son
   **byte-idénticos**.
6. **Ruido ajeno en el árbol de trabajo.** Junto a la #13 hay cambios sin commitear de las features
   #15/#16/#18 (ya `done`) —p. ej. `src/coetus/main.py`, `execution/**`, `docs/diagramas.md`—. Se
   comprobó que **no** forman parte del diff de `modo-global`; el diff de `teams/` coincide exactamente
   con lo declarado en `progress/impl_modo-global.md`.

## Cambios requeridos

Ninguno.

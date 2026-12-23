# Implementación — Feature #20 `motivo-reparto-parcial`

Bugfix `sdd: false` (no hay `specs/`). Los «requirements» son los 7 `acceptance` de la feature en
`feature_list.json`, citados como **C1..C7**.

## El defecto y el arreglo

En el reparto global, `plan_assignments` (`assign_teams.py`) le pasa a `compose_team` **solo el
subconjunto LIBRE** del catálogo (`free`). Cuando `compose_team` lanza `UncoveredHardArchetypeError`
porque ningún agente **libre** cubre el `hard`, el motivo se construía con `str(error)`, que habla del
**catálogo**. Así, con el catálogo cubriendo el nivel pero todos sus agentes ya asignados, el motivo
decía «ningún agente del catálogo cubre…» cuando en realidad estaban **ocupados**.

El arreglo distingue las dos causas en el punto donde se conocen ambas: `plan_assignments` conserva
`original` (el catálogo completo) y `free` (los libres). Al capturar el error:

- si `candidate_count(required, original) == 0` → el catálogo **no tiene** a nadie para ese `hard`
  (causa a) → se mantiene el motivo del catálogo;
- si `candidate_count(required, original) > 0` → todos los que lo cubren están **ocupados** (causa b)
  → se usa el motivo de ocupación.

`compose_team` y las funciones puras de afinidad/cobertura **no se tocan** (siguen siendo la
composición local reutilizada). El contrato HTTP no cambia: solo cambia el **texto** del motivo.

## Los dos motivos (texto exacto)

| Causa | Texto del motivo |
|---|---|
| (a) El catálogo no tiene a nadie para ese `hard` | `ningún agente del catálogo cubre el arquetipo hard: {arquetipo}` |
| (b) Todos los que lo cubren están ocupados | `todos los agentes del catálogo que cubren el arquetipo hard: {arquetipo} están ocupados` |

Ejemplo con `hard=planner`:

- (a) `ningún agente del catálogo cubre el arquetipo hard: planner`
- (b) `todos los agentes del catálogo que cubren el arquetipo hard: planner están ocupados`

Ambos nombran el arquetipo `hard` requerido (C3).

## Alcance

### Ficheros nuevos

Ninguno.

### Ficheros modificados

| Fichero | Qué cambia |
|---|---|
| `src/coetus/teams/domain/exceptions/team.py` | Nueva excepción de dominio `CoveringAgentsBusyError` (motivo de ocupación), junto a `UncoveredHardArchetypeError` |
| `src/coetus/teams/application/commands/assign_teams.py` | En el `except UncoveredHardArchetypeError`, elegir el motivo según `candidate_count(required, original)` |
| `tests/teams/test_use_cases/test_assign_teams.py` | Se actualiza 1 test que fijaba el motivo antiguo (era el caso defectuoso) y se añaden 4 tests (dos motivos + agotamiento, en `plan_assignments` y en el caso de uso) |

**No cambian:** `compose_team` ni las funciones puras de `teams/domain/services/`, `teams/domain/`
(salvo la excepción nueva), `agents/`, `tasks/`, `execution/`, `shared/`, `config/`, `alembic/`,
`openapi.yaml`, la capa de presentación de `teams` ni el endpoint local `POST /api/v1/teams/compose`.

## Trazabilidad `C<n>` → test

| Criterio | Test |
|---|---|
| C1 — los agentes que cubren el `hard` están ocupados → el motivo dice ocupados | `test_assign_teams.py::TestUnplacedReason::test_a_task_whose_covering_agents_are_all_taken_says_they_are_busy`; `TestPlanAssignments::test_a_non_must_task_without_a_free_agent_is_not_placed_with_its_reason` |
| C2 — el catálogo no cubre el `hard` → el motivo sigue hablando del catálogo | `test_assign_teams.py::TestUnplacedReason::test_a_task_whose_hard_is_uncovered_by_the_catalog_says_the_catalog_does_not_cover_it`; `TestPlanAssignments::test_a_task_whose_hard_is_uncovered_is_returned_with_its_reason`; `TestPlanAssignments::test_a_must_task_whose_hard_is_uncovered_does_not_clone` |
| C3 — el motivo nombra el arquetipo `hard` requerido | Los dos tests de `TestUnplacedReason` comprueban `"astronaut" in reason` (además del texto exacto) |
| C4 — test de **agotamiento** (más tareas que agentes) | `test_assign_teams.py::TestUnplacedReason::test_more_tasks_than_agents_places_what_it_can_and_reports_the_rest_as_busy`; `TestAssignTeams::test_more_tasks_than_agents_returns_every_task_and_keeps_the_operation_alive` |
| C5 — el reparto parcial no tumba la operación: 200 con el resultado por tarea | `TestAssignTeams::test_more_tasks_than_agents_returns_every_task_and_keeps_the_operation_alive` (una entrada por tarea, sin excepción); `TestAssignTeams::test_returns_the_unplaced_tasks_with_their_reason_and_keeps_assigning_the_rest`; `test_teams_assign_routes.py::test_returns_the_unplaced_task_with_its_reason` (HTTP 200) |
| C6 — el contrato HTTP no cambia; `openapi.yaml` byte a byte igual | `tests/layout/test_openapi.py::test_openapi_yaml_matches_the_app_schema` y `test_openapi_includes_the_assign_operation`; `tests/layout/test_http_contract.py::test_the_existing_http_contract_is_frozen` y `test_the_assign_route_does_not_collide_with_the_existing_ones`. Verificado además: `git diff --numstat openapi.yaml` → `112 0` (idéntico al estado previo a esta feature; no se regeneró) |
| C7 — el modo local `POST /api/v1/teams/compose` no cambia | `tests/teams/test_use_cases/test_compose_team.py` y `tests/teams/test_domain/` **sin tocar** y verdes; `tests/teams/test_presentation/test_teams_routes.py::test_the_local_composition_endpoint_keeps_its_response` |

## Desvíos

- **Un test existente se actualiza.** `TestPlanAssignments::test_a_non_must_task_without_a_free_agent_is_not_placed_with_its_reason`
  fijaba el motivo antiguo (`"ningún agente del catálogo cubre el arquetipo hard: astronaut"`) para un
  caso en el que el agente **sí** cubría el `hard` y estaba tomado: era exactamente el comportamiento
  defectuoso. Se actualiza a la nueva redacción (ocupados). No es un desvío del alcance: es el bug.
- **No se registra un `exception_handler` para `CoveringAgentsBusyError`.** La excepción se usa como
  portadora del texto del motivo (igual que `str(UncoveredHardArchetypeError)`), nunca se lanza; no
  llega a la capa HTTP. El modo local sigue mapeando `UncoveredHardArchetypeError` → 409 sin cambios.
- **Fuera de alcance respetado:** no se toca que los clones hagan crecer el catálogo sin poder
  borrarlos (es de la #19).

## Verificación

- `./init.sh` → **exit 0**, «Entorno listo».
- `python3 -m pytest tests/ -q` → **964 passed** (partida: **960 passed**; +4 tests nuevos).
- `python3 -m ruff check src tests alembic` → **All checks passed**.
- `.venv/bin/python -m alembic check` → «No new upgrade operations detected»;
  `git status --short alembic/` → **vacío**.
- `git diff --numstat openapi.yaml` → `112 0` (sin cambios por esta feature).

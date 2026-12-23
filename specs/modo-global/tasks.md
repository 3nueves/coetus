# Tasks — Feature #13 `modo-global`

> El `implementer` marca `[x]` cada task al completarla. El `reviewer` rechaza si queda alguna `[ ]`
> sin justificación documentada.
>
> Orden sugerido: puertos (T1–T2) → aplicación (T3–T5) → infraestructura (T6–T8) → presentación
> (T9–T10) → OpenAPI (T11) → tests (T12–T22) → verificación (T23–T26).
>
> **Precondiciones**: ninguna. La feature solo toca el módulo `teams` (más dos adaptadores que leen y
> escriben el catálogo de `agents` por puertos locales) y no depende de ninguna feature
> `in_progress`.
>
> Regla de oro: **el modo local no se toca**. `compose_team`, `team_score`, `coverage`,
> `best_level_coverage` y `match_score` se **usan**, no se modifican; `tests/teams/test_domain/` y los
> `test_presentation/` de `teams` tienen que seguir verdes **sin tocarlos**.

## Puertos

- [x] T1 — Crear `src/coetus/teams/application/interfaces/task_backlog.py` con el puerto `TaskBacklog`
  (ABC) y el método abstracto `async def list_backlog(self) -> list[BacklogTask]`, y
  `src/coetus/teams/application/dtos/backlog_task.py` con el DTO `BacklogTask` (`@dataclass(frozen=True)`
  con `task: Task` y `dependencies: tuple[str, ...] = ()`). Docstring de una línea en español en clase
  y método. Cubre: R3.
- [x] T2 — Crear `src/coetus/teams/application/interfaces/agent_cloner.py` con el puerto `AgentCloner`
  (ABC) y el método abstracto `async def save_clone(self, agent: Agent) -> None`. Añadir a
  `src/coetus/teams/application/interfaces/team_repository.py` el método abstracto
  `async def list_assigned_task_ids(self) -> set[str]`. **No** añadir métodos a `TaskReader` ni a
  `AgentCatalog` (los doblan fakes de otras features). Cubre: R3.

## Aplicación

- [x] T3 — Crear `src/coetus/teams/application/commands/assign_teams.py` con las constantes
  `CRITICITY_RANK = {"must": 0, "should": 1, "could": 2}` y `CLONE_NAME_TEMPLATE = "{name} (clon {ordinal})"`,
  y las funciones **puras** (módulo-nivel, sin IO):
  `candidate_count(required: RequiredProfile, agents: list[Agent]) -> int` (agentes cuyo
  `best_level_coverage(required, profile, "hard")[1] > NO_MATCH_SCORE`, contados con la función pura que
  ya existe en `teams/domain/services/affinity.py`) y
  `order_backlog(backlog: list[BacklogTask], candidate_counts: dict[str, int]) -> list[BacklogTask]`
  (orden topológico estable con `Kahn` sobre `BacklogTask.dependencies`: entre las tareas listas se elige
  la menor por `(CRITICITY_RANK[criticidad], candidate_counts[task_id], task_id)`; si un ciclo impide
  liberar tareas, las restantes se añaden al final en ese mismo orden). Cubre: R11, R12, R13, R14, R15,
  R16, R17.
- [x] T4 — Añadir a `src/coetus/teams/application/commands/assign_teams.py` el tipo
  `AssignmentPlan` (`@dataclass(frozen=True)`: `task`, `team: Team | None`, `candidate_scores`,
  `clone: Agent | None`, `clone_source_id: str | None`, `reason: str | None`) y la función **pura**
  `plan_assignments(ordered_backlog: list[BacklogTask], agents: list[Agent], now: datetime) -> list[AssignmentPlan]`:
  por cada tarea, libres = catálogo efectivo menos `taken`; si la tarea es `must`, **ningún libre** cubre
  su `hard` y **alguien del catálogo original** sí lo cubre, clonar el **mejor** de esos
  (`best_level_coverage(hard)` desc, `coverage` desc, `id` asc) con `id=str(uuid4())`, nombre
  `CLONE_NAME_TEMPLATE.format(name=..., ordinal=n)` (ordinal = clones de ese origen dentro del reparto) y
  el mismo perfil, añadiéndolo al catálogo efectivo y a los libres (**como mucho un clon por tarea**);
  llamar a `compose_team(required, free)`; si lanza `UncoveredHardArchetypeError`, registrar el
  `AssignmentPlan` con `reason=str(error)` y **seguir con la siguiente tarea**; si compone, añadir los
  `member_ids` del equipo a `taken`. Cubre: R18, R19, R20, R21, R22, R23, R24, R26, R27, R28, R29.
- [x] T5 — Crear `src/coetus/teams/application/dtos/assignment_dto.py` con `CloneDTO` (`agent_id`,
  `agent_name`, `cloned_from_agent_id`), `TaskAssignmentDTO` (`task_id`, `task_title`, `criticity`,
  `team_id: str | None`, `members: list[TeamMemberResult]`, `score: TeamScoreResult | None`,
  `explanation: TeamExplanation | None`, `clone: CloneDTO | None`, `reason: str | None`) y
  `AssignmentDTO` (`assignments: list[TaskAssignmentDTO]`), los tres `@dataclass(frozen=True)`. Crear en
  `src/coetus/teams/application/commands/assign_teams.py` la clase `AssignTeams` (constructor con
  `task_backlog`, `agent_catalog`, `agent_cloner`, `team_repository` y `event_bus: EventBus | None = None`;
  `async def execute(self) -> AssignmentDTO`): leer el backlog (`TaskBacklog.list_backlog`), los ids ya
  repartidos (`TeamRepository.list_assigned_task_ids`), el catálogo (`AgentCatalog.list_agents`) y
  calcular los candidatos **una sola vez** sobre el catálogo completo; filtrar las tareas que ya tienen
  equipo; ordenar; repartir; guardar cada equipo (`TeamRepository.save(team, task.id)`); guardar cada clon
  (`AgentCloner.save_clone`); publicar `TeamComposed.for_team(...)` por cada equipo compuesto; construir
  cada `TaskAssignmentDTO` reutilizando `TeamResult.from_composition(task, team, agentes_efectivos,
  candidate_scores)` para `members`, `score` y `explanation` (sin candidatos evaluados). Cubre: R1, R2,
  R5, R6, R7, R8, R9, R10, R17, R25.

## Infraestructura

- [x] T6 — Implementar `list_assigned_task_ids` en
  `src/coetus/teams/infrastructure/repositories/team_repository.py` (`select(TeamModel.task_id).distinct()`,
  devolviendo un `set[str]`). No tocar `save`, `find_by_id` ni `list_by_task`. Cubre: R2.
- [x] T7 — Crear `src/coetus/teams/infrastructure/adapters/backlog_adapter.py` con
  `BacklogAdapter(TaskBacklog)` (constructor con `AsyncSession`, delega en `SQLAlchemyTaskRepository`):
  `list_backlog()` devuelve `[BacklogTask(task=task) for task in await self._repo.find_all()]`, con la
  docstring que dice que hoy `tasks` no declara dependencias. Cubre: R3, R12.
- [x] T8 — Crear `src/coetus/teams/infrastructure/adapters/agent_cloner_adapter.py` con
  `AgentClonerAdapter(AgentCloner)` (constructor con `AsyncSession`, delega en
  `SQLAlchemyAgentRepository`): `save_clone(agent)` → `await self._repo.save(agent)`. Cubre: R24.

## Presentación

- [x] T9 — Añadir a `src/coetus/teams/infrastructure/presentation/schemas.py` los schemas
  `CloneResponse` (`agent_id`, `agent_name`, `cloned_from_agent_id`), `TaskAssignmentResponse`
  (`task_id`, `task_title`, `criticity`, `team_id: str | None`, `members: list[TeamMemberResponse]`,
  `score: TeamScoreResponse | None`, `explanation: TeamExplanationResponse | None`,
  `clone: CloneResponse | None`, `reason: str | None`) y `AssignmentResponse`
  (`assignments: list[TaskAssignmentResponse]`), cada uno con su `from_dto` que convierte el DTO en
  respuesta. Reutilizar `TeamMemberResponse`, `TeamScoreResponse` y `TeamExplanationResponse`. **No**
  tocar `ComposeTeamRequest`, `TeamResponse` ni sus `from_dto`. Cubre: R5, R6, R8, R25.
- [x] T10 — Añadir a `src/coetus/teams/infrastructure/presentation/deps.py` la factory
  `get_assign_teams(request, repository, session) -> AssignTeams` (cablea `BacklogAdapter(session)`,
  `AgentCatalogAdapter(session)`, `AgentClonerAdapter(session)`, el repositorio de la petición y
  `request.app.state.event_bus`), y a `.../routes.py` el endpoint
  `@router.post("/assign")` → `AssignmentResponse.from_dto(await use_case.execute())` (200, **sin
  cuerpo**), con su docstring. **No** tocar `POST /compose` ni sus dependencias. Cubre: R1, R34.

## OpenAPI

- [x] T11 — Regenerar `openapi.yaml` con `python scripts/export_openapi.py` (usar `.venv/bin/python` y
  un `DB_URL` válido: el `create_app()` abre el engine al importar). El diff debe ser **solo adiciones**
  (la operación nueva `POST /api/v1/teams/assign` y sus schemas) y `git diff openapi.yaml | grep -c "^-[^-]"`
  debe dar `0`. Cubre: R34, R35.

## Tests

- [x] T12 — Crear `tests/teams/test_use_cases/test_assign_teams.py` con los fakes a nivel de módulo
  (`FakeBacklog`, `FakeAgentCatalog`, `FakeAgentCloner`, `RecordingTeamRepository`, `RecordingEventBus`)
  y los helpers de factoría (`_task`, `_agent`, `_backlog`), y el grupo `TestOrderBacklog`:
  `test_orders_by_criticity_must_should_could`,
  `test_a_dependency_goes_before_the_task_that_depends_on_it`,
  `test_the_task_with_fewer_candidates_goes_first`, `test_ties_are_broken_by_task_id`,
  `test_a_cycle_does_not_stop_the_reparto_and_keeps_a_deterministic_order` y
  `test_the_candidate_count_uses_the_pure_hard_coverage`. Cubre: R11, R12, R13, R14, R15, R16.
- [x] T13 — Añadir a `tests/teams/test_use_cases/test_assign_teams.py` el grupo
  `TestPlanAssignments`: `test_an_agent_is_not_assigned_to_two_tasks`,
  `test_the_assigned_agents_are_not_candidates_of_the_next_task`,
  `test_a_must_task_without_a_free_agent_clones_the_best_covering_profile`,
  `test_a_non_must_task_without_a_free_agent_is_not_placed_with_its_reason`,
  `test_a_task_whose_hard_is_uncovered_is_returned_with_its_reason`,
  `test_a_must_task_whose_hard_is_uncovered_does_not_clone`,
  `test_the_clone_is_a_different_agent_so_the_original_keeps_its_exclusivity`,
  `test_clones_at_most_one_agent_per_task` y
  `test_a_second_clone_of_the_same_source_gets_the_next_ordinal`. Cubre: R18, R19, R20, R21, R22, R23,
  R24, R26, R27, R28.
- [x] T14 — Añadir a `tests/teams/test_use_cases/test_assign_teams.py` el grupo `TestAssignTeams`
  (caso de uso con fakes): `test_assigns_every_task_without_a_team_in_one_operation`,
  `test_tasks_that_already_have_a_team_are_left_out`,
  `test_returns_the_team_its_members_its_score_and_its_explanation`,
  `test_returns_the_unplaced_tasks_with_their_reason_and_keeps_assigning_the_rest`,
  `test_returns_the_tasks_in_the_reparto_order`,
  `test_saves_each_composed_team_linked_to_its_task`,
  `test_does_not_save_any_team_for_an_unplaced_task`,
  `test_publishes_team_composed_for_every_assigned_team`,
  `test_persists_the_clone_in_the_catalog`,
  `test_returns_the_clone_in_the_result_of_the_cloned_task`,
  `test_an_empty_backlog_returns_an_empty_result` y
  `test_the_order_is_computed_once_over_the_whole_catalog`. Cubre: R1, R2, R4, R5, R6, R7, R8, R9, R10,
  R17, R25, R29.
- [x] T15 — Crear `tests/teams/test_presentation/test_teams_assign_routes.py` (cliente HTTP contra la app
  real, `app.dependency_overrides[get_assign_teams]` con un `FakeAssignTeams`, y el fixture `autouse` que
  limpia los overrides, como en `test_teams_routes.py`):
  `test_returns_200_with_the_assignment_of_every_task`,
  `test_returns_the_unplaced_task_with_its_reason`,
  `test_returns_the_clone_of_the_task_that_was_cloned` y
  `test_an_empty_reparto_is_200_with_an_empty_list`. Cubre: R1, R5, R6, R8, R25.
- [x] T16 — Ampliar `tests/teams/test_infrastructure/test_team_repository.py` con
  `test_lists_the_task_ids_that_already_have_a_team` (dos equipos para la misma tarea ⇒ el id aparece una
  vez; una tarea sin equipo no aparece). Cubre: R2.
- [x] T17 — Crear `tests/teams/test_infrastructure/test_backlog_adapter.py` con
  `test_reads_every_task_of_the_backlog` y
  `test_the_backlog_has_no_declared_dependencies_while_tasks_does_not_model_them` (SQLite in-memory).
  Cubre: R3, R12.
- [x] T18 — Crear `tests/teams/test_infrastructure/test_agent_cloner_adapter.py` con
  `test_saves_the_clone_with_its_profile_and_its_name` (el clon queda en la tabla `agents` con su `id`
  propio, su perfil y su nombre de clon). Cubre: R24.
- [x] T19 — Crear `tests/layout/test_teams_global_scope.py` con
  `test_the_global_reparto_does_not_use_network_or_processes` (ningún fichero de `teams/domain/` ni
  `teams/application/` importa `httpx` ni `subprocess`),
  `test_the_global_reparto_reads_through_local_ports` (el comando importa los ABC de
  `teams/application/interfaces/` y no importa `infrastructure`) y
  `test_the_global_reparto_reuses_the_pure_composition` (el comando importa `compose_team` de
  `teams/domain/services/composition.py` y no contiene cálculo propio de afinidad: sin
  `ARCHETYPE_RELATIONS` ni `AFFINITY_WEIGHTS` en el fichero). Cubre: R3, R29, R30, R32.
- [x] T20 — Ampliar `tests/layout/test_http_contract.py` con el conjunto nuevo
  `TEAMS_ASSIGN_PAIRS = {("POST", "/api/v1/teams/assign")}` y el test
  `test_the_assign_route_does_not_collide_with_the_existing_ones` (el par nuevo existe, y es disjunto de
  `EXISTING_PAIRS` y de los de `contracts`/`executions`). **`EXISTING_PAIRS` no se toca** y
  `test_the_existing_http_contract_is_frozen` sigue verde tal cual. Cubre: R34.
- [x] T21 — Crear `tests/layout/test_openapi.py` con
  `test_openapi_yaml_matches_the_app_schema` (`yaml.safe_load(openapi.yaml)` == `app.openapi()`, con los
  mismos parámetros de `yaml.dump` que `scripts/export_openapi.py`: si falla, es que falta regenerarlo) y
  `test_openapi_includes_the_assign_operation`. Si el fichero ya existe al implementar esta feature
  (p. ej. por la #12), **ampliarlo** en vez de duplicarlo. Cubre: R35.
- [x] T22 — Añadir a `tests/teams/test_presentation/test_teams_routes.py` (o al fichero que corresponda,
  sin tocar los tests existentes) `test_the_local_composition_endpoint_keeps_its_response`: el modo local
  sigue devolviendo el mismo cuerpo (equipo, puntuación, candidatos y explicación) que antes de esta
  feature. Cubre: R31.

## Verificación

- [x] T23 — `./init.sh` en verde y la suite completa (los tests de `tests/teams/test_domain/`,
  `tests/teams/test_use_cases/test_compose_team.py` y `tests/teams/test_presentation/test_teams_routes.py`
  **sin cambios**). Anotar el número de tests de partida y el final. Cubre: R31, R34.
- [x] T24 — `ruff check src tests alembic` limpio. Cubre: R29, R32.
- [x] T25 — `alembic check` = 0 y `git status --short alembic/versions/` vacío (ninguna migración
  nueva): el clon es una fila de `agents` con las columnas que ya existen. Cubre: R33.
- [x] T26 — Escribir `progress/impl_modo-global.md` con el mapa de trazabilidad `R<n> → test` (los 35
  requirements) y la nota de las decisiones que se hayan desviado del diseño. Cubre: R1–R35.

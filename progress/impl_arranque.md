# Implementación — Feature #1 `arranque`

> Mapa `R<n> → test` y notas de la implementación. Escrito por el `implementer`.
> Estado: **implementado y verificado** (`./init.sh` en verde, 124 tests).

## Resumen

- 35/35 tasks de `specs/arranque/tasks.md` marcadas `[x]`.
- 124 tests, todos en verde. `./init.sh` termina en `[OK] Entorno listo`.
- `openapi.yaml` regenerado (`python scripts/export_openapi.py`) tras añadir los endpoints.
- `alembic/versions/0001_arranque.py` verificado con `upgrade head` y `downgrade base`.
- La feature **no** se ha marcado `done` en `feature_list.json` (le corresponde al leader tras el reviewer).

## Trazabilidad

### Tasks (`tasks`)

| R | Test |
|---|---|
| R1 | `tasks/test_presentation/test_tasks_routes.py::TestCreateTaskEndpoint::test_returns_201_with_the_created_tasks`, `tasks/test_use_cases/test_classify_and_create_task.py::TestClassifyAndCreateTask::test_creates_one_task_from_one_classified_item` |
| R2 | `tasks/test_use_cases/test_classify_and_create_task.py::TestClassifyAndCreateTask::test_profile_comes_from_the_classifier_port`, `tasks/test_infrastructure/test_llm_task_classifier.py::TestLlmTaskClassifier::test_classifies_with_a_single_call` |
| R3 | `tasks/test_use_cases/test_classify_and_create_task_empty_text.py::TestEmptyTaskText::test_blank_text_creates_no_task`, `tasks/test_presentation/test_tasks_routes.py::TestCreateTaskEndpoint::test_returns_422_when_the_text_is_blank` |
| R4 | `tasks/test_use_cases/test_classify_and_create_task_low_confidence.py::TestLowConfidence::test_low_confidence_marks_the_task_for_review_and_creates_it` |
| R5 | `tasks/test_use_cases/test_invalid_profile.py::TestInvalidProfile::test_unknown_archetype_is_rejected`, `…::test_unknown_level_is_rejected`, `…::test_unknown_criticity_is_rejected`, `tasks/test_presentation/test_tasks_routes.py::TestCreateTaskEndpoint::test_returns_422_when_the_profile_is_out_of_catalog` |
| R6 | `tasks/test_infrastructure/test_task_repository.py::TestSQLAlchemyTaskRepository::test_lists_tasks_most_recent_first`, `tasks/test_presentation/test_tasks_routes.py::TestListTasksEndpoint::test_returns_the_tasks` |
| R7 | `tasks/test_infrastructure/test_task_repository.py::TestSQLAlchemyTaskRepository::test_saves_and_finds_a_task_by_id`, `tasks/test_presentation/test_tasks_routes.py::TestGetTaskEndpoint::test_returns_the_task` |
| R8 | `tasks/test_presentation/test_tasks_routes.py::TestGetTaskEndpoint::test_returns_404_when_the_task_does_not_exist` |

### Tasks (`agents`)

| R | Test |
|---|---|
| R9 | `agents/test_use_cases/test_register_agent.py::TestRegisterAgent::test_registers_the_agent_with_its_profile`, `agents/test_presentation/test_agents_routes.py::TestRegisterAgentEndpoint::test_returns_201_with_the_registered_agent` |
| R10 | `agents/test_use_cases/test_list_agents.py::TestListAgents::test_returns_the_catalog_with_the_profile_of_each_agent`, `agents/test_presentation/test_agents_routes.py::TestListAgentsEndpoint::test_returns_the_catalog_with_profiles`, `agents/test_infrastructure/test_agent_repository.py::TestSQLAlchemyAgentRepository::test_saves_and_finds_an_agent_by_id` |

### Tasks (`teams`)

| R | Test |
|---|---|
| R11 | `teams/test_use_cases/test_compose_team.py::TestComposeTeam::test_returns_the_team_its_score_and_the_explanation`, `teams/test_presentation/test_teams_routes.py::TestComposeTeamEndpoint::test_returns_the_team_its_score_and_the_explanation` |
| R12 | `teams/test_domain/test_affinity.py::TestPurity::test_affinity_functions_are_sync_and_io_free`, `…::test_affinity_results_are_deterministic`, `layout/test_layer_dependencies.py::test_domain_does_not_import_frameworks_or_logging` |
| R13 | `teams/test_domain/test_affinity.py::TestCoverage::test_coverage_exact_archetypes_is_one`, `…::test_level_coverage_exact_archetype_is_one` |
| R14 | `teams/test_domain/test_affinity.py::TestCoverage::test_coverage_related_archetype_is_between_zero_and_one`, `…::test_level_coverage_related_archetype_is_between_zero_and_one`, `teams/test_domain/test_composition.py::TestComposeTeam::test_compose_team_falls_back_to_related_archetypes` |
| R15 | `teams/test_domain/test_affinity.py::TestTeamScore::test_team_score_combines_coverage_and_conviviality`, `…::test_team_score_conviviality_is_the_mean_of_pairs` |
| R16 | `teams/test_domain/test_composition.py::TestComposeTeam::test_compose_team_greedy_prefers_the_best_candidate_per_level`, `…::test_compose_team_returns_the_score_of_every_evaluated_candidate`, `teams/test_use_cases/test_compose_team.py::TestComposeTeam::test_returns_the_score_of_every_evaluated_candidate` |
| R17 | `teams/test_domain/test_composition.py::TestComposeTeam::test_compose_team_does_not_repeat_agent`, `…::test_compose_team_leaves_out_an_already_chosen_agent` |
| R18 | `teams/test_domain/test_composition_uncovered_hard.py::TestUncoveredHardArchetype::test_compose_team_raises_when_no_agent_covers_hard`, `teams/test_presentation/test_teams_routes.py::TestComposeTeamEndpoint::test_returns_409_when_nobody_covers_the_hard_archetype` |
| R19 | `teams/test_use_cases/test_compose_team.py::TestComposeTeam::test_explanation_comes_from_a_template_with_the_score_numbers` |

Cada `R1`…`R19` tiene al menos un test concreto. Ningún `R` queda sin cobertura.

## Ficheros creados

- **`agents/`**: `domain/value_objects/{archetype,archetype_level}.py`, `domain/entities/{agent,agent_profile}.py`,
  `domain/exceptions/agent.py`, `domain/events/agent_registered.py`, `application/interfaces/agent_repository.py`,
  `application/commands/register_agent.py`, `application/queries/list_agents.py`,
  `application/dtos/{agent_result,agent_list_result}.py`, `infrastructure/persistence/models.py`,
  `infrastructure/repositories/agent_repository.py`, `infrastructure/presentation/{routes,schemas,deps,exception_handlers}.py`.
- **`tasks/`**: `domain/value_objects/{required_profile,criticity}.py`, `domain/entities/{task,task_status}.py`,
  `domain/exceptions/task.py`, `domain/events/task_classified.py`,
  `application/interfaces/{task_classifier,task_repository}.py`, `application/commands/classify_and_create_task.py`,
  `application/queries/{get_task,list_tasks}.py`, `application/dtos/{task_result,task_list_result,classified_task}.py`,
  `application/exceptions.py`, `infrastructure/adapters/llm_task_classifier.py`,
  `infrastructure/persistence/models.py`, `infrastructure/repositories/task_repository.py`,
  `infrastructure/presentation/{routes,schemas,deps,exception_handlers}.py`.
- **`teams/`**: `domain/value_objects/{affinity_weights,candidate_score}.py`,
  `domain/services/{affinity,composition}.py`, `domain/entities/team.py`, `domain/exceptions/team.py`,
  `domain/events/team_composed.py`, `application/interfaces/{team_repository,agent_catalog,task_reader}.py`,
  `application/commands/compose_team.py`, `application/dtos/{team_result,team_explanation}.py`,
  `infrastructure/adapters/{agent_catalog_adapter,task_read_adapter}.py`, `infrastructure/persistence/models.py`,
  `infrastructure/repositories/team_repository.py`, `infrastructure/presentation/{routes,schemas,deps,exception_handlers}.py`.
- **Raíz**: `alembic/versions/0001_arranque.py`, `openapi.yaml`.
- **Modificados**: `src/coetus/main.py` (wiring + routers + handlers), `alembic/env.py` (importa los modelos para autogenerate).

## Notas de implementación

Puntos donde el spec dejaba margen o donde hubo que decidir algo no enumerado en `design.md`. **Ninguno
cambia las decisiones de diseño fijadas** (cobertura con descuento, pesos de nivel, greedy, plantilla, alternativas descartadas).

1. **Taxonomía de arquetipos.** Los ocho de eklegein (`creative, symbolist, astronaut, revolutionary,
   planner, dreambuilder, philosopher, futurist`) viven en `agents/domain/value_objects/archetype.py`
   (`VALID_ARCHETYPES`). `tasks/domain` importa esos VOs para no duplicar la taxonomía: es dominio puro,
   sin IO (el diseño ya manda ese salto de módulo en `teams/domain`, que importa `RequiredProfile` y `Agent`).
2. **`ARCHETYPE_RELATIONS`.** El spec lo nombra pero no enumera el grafo. Se define como grafo simétrico de
   complementariedad (`ARCHETYPE_PAIRS` → dict simétrico) entre los ocho arquetipos.
3. **Regla de cobertura** (implementada en `teams/domain/services/affinity.py`):
   mismo nivel + arquetipo exacto → `1.0`; mismo nivel + arquetipo relacionado → `0.5`;
   distinto nivel → `AFFINITY_WEIGHTS[(nivel_requerido, nivel_agente)]` (× `0.5` si además es relacionado);
   sin relación → `0.0`. `coverage` = media de la mejor cobertura de cada uno de los tres niveles.
4. **`team_score`.** `coverage` = media de las coberturas de los tres niveles (máximo por nivel);
   `conviviality` = media de `pair_conviviality` de todos los pares; `total = coverage + conviviality`
   (la suma literal que describe `design.md`).
5. **`TeamRepository.save(team, task_id)`.** `compose_team(required, candidates)` es pura y no conoce la
   tarea (firma fijada en `design.md`), así que el comando registra la asociación tarea↔equipo al persistir.
6. **`CandidateScore`** (`teams/domain/value_objects/candidate_score.py`): VO añadido, no estaba en la tabla
   de ficheros de `design.md`, para devolver la puntuación de **cada candidato evaluado** (R16) y poder
   construir la explicación con los números reales.
7. **`TaskStatus`** es un VO `frozen` con `value: str` (mismo patrón que `Archetype`/`Criticity`); un estado
   fuera de catálogo lanza el `ValidationError` del shared kernel.
8. **Mensajes de error legibles.** `EmptyTaskTextError`, `TaskNotFoundError` y `AgentNotFoundError`
   construyen su mensaje en el `__init__` para que la respuesta HTTP no devuelva el texto crudo.
9. **Entorno de tests.** `tests/conftest.py` fija `DB_URL=sqlite+aiosqlite:///:memory:` en
   `pytest_configure`, así `./init.sh` pasa con o sin `.venv` activado y sin PostgreSQL. `asyncpg` se
   instaló en `.venv` (`pip install -r requirements.txt`). Los tests de repositorios usan la fixture
   `db_session` (SQLite in-memory). Ningún test sale a la red: el adaptador del clasificador se prueba con
   `httpx.MockTransport`.
10. **Migración.** `alembic/versions/0001_arranque.py` es dialect-agnóstica; se verificó con
    `DB_URL=sqlite+aiosqlite:///… alembic upgrade head` y `downgrade base` (fichero temporal borrado).
11. **Extra respecto a `tasks.md`.** Se añadieron `tests/layout/test_layer_dependencies.py` (C6/C7/C18) y
    tests de dominio de `tasks`/`agents` (Nivel 1 de `docs/verification.md`). Son aditivos.

## Verificación

```bash
source .venv/bin/activate && ./init.sh   # [OK] Entorno listo — 124 passed
```

- `ruff check src tests alembic` → `All checks passed!`
- Sin `print()`, sin TODOs sin contexto, sin ficheros temporales.

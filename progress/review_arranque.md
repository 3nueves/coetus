# Review — feature #1 `arranque`

**Veredicto:** APPROVED

> Reviewer: verificación ejecutada por el revisor (no se confía en `progress/impl_arranque.md`).
> No se ha editado `src/`, `tests/`, `specs/` ni `feature_list.json`. No se ha hecho `git commit`.

## Comandos ejecutados (salida real)

| Comando | Resultado |
|---|---|
| `./init.sh` | `[OK] Entorno listo. Puedes empezar a trabajar.` (exit 0) |
| `pytest tests/ -v` | `124 passed, 1 warning in 0.59s` |
| `ruff check src tests alembic` | `All checks passed!` |
| `.venv/bin/python scripts/export_openapi.py` + `git status --short openapi.yaml` | `openapi.yaml actualizado` y el fichero queda **idéntico** al previo (`diff` → sin cambios) ⇒ contrato al día |
| `alembic upgrade head` (SQLite) | exit 0, `Running upgrade -> 0001_arranque` |
| `alembic downgrade base` | exit 0 |
| `alembic check` (tras `upgrade head`) | `No new upgrade operations detected.` ⇒ modelos y migración coinciden |

Nota de entorno (no es defecto del implementador): `python scripts/export_openapi.py` con el `python3` global (pyenv) falla con `ModuleNotFoundError: No module named 'asyncpg'`; con `.venv/bin/python` funciona. `./init.sh` pasa igual porque `tests/conftest.py` fija `DB_URL=sqlite+aiosqlite:///:memory:` en `pytest_configure`, así que no necesita `asyncpg`.

## Trazabilidad requirements ↔ tests

Cada `R<n>` tiene al menos un test **existente** cuyo aserto comprueba realmente lo que dice el requisito (tests abiertos y leídos, no solo ejecutados).

- R1: [x] `tests/tasks/test_presentation/test_tasks_routes.py::TestCreateTaskEndpoint::test_returns_201_with_the_created_tasks` (201 + `id`/`hard`/`medium`/`soft`/`criticity`) y `tests/tasks/test_use_cases/test_classify_and_create_task.py::TestClassifyAndCreateTask::test_creates_one_task_from_one_classified_item`
- R2: [x] `tests/tasks/test_use_cases/test_classify_and_create_task.py::TestClassifyAndCreateTask::test_profile_comes_from_the_classifier_port` (aserta `classifier.calls` y que el perfil sale del puerto) y `tests/tasks/test_infrastructure/test_llm_task_classifier.py::TestLlmTaskClassifier::test_classifies_with_a_single_call` (1 sola llamada)
- R3: [x] `tests/tasks/test_use_cases/test_classify_and_create_task_empty_text.py::TestEmptyTaskText::test_blank_text_creates_no_task` (`repository.save` no llamado) y `tests/tasks/test_presentation/test_tasks_routes.py::TestCreateTaskEndpoint::test_returns_422_when_the_text_is_blank`
- R4: [x] `tests/tasks/test_use_cases/test_classify_and_create_task_low_confidence.py::TestLowConfidence::test_low_confidence_marks_the_task_for_review_and_creates_it` (`needs_review is True`, `status == "needs_review"` y `save` llamado) + `test_confidence_at_the_threshold_is_not_flagged` + `test_threshold_is_configurable`
- R5: [x] `tests/tasks/test_use_cases/test_invalid_profile.py::TestInvalidProfile::{test_unknown_archetype_is_rejected,test_unknown_level_is_rejected,test_unknown_criticity_is_rejected}` y `tests/tasks/test_presentation/test_tasks_routes.py::TestCreateTaskEndpoint::test_returns_422_when_the_profile_is_out_of_catalog`
- R6: [x] `tests/tasks/test_infrastructure/test_task_repository.py::TestSQLAlchemyTaskRepository::test_lists_tasks_most_recent_first` (aserta orden `["new","old"]`) y `tests/tasks/test_presentation/test_tasks_routes.py::TestListTasksEndpoint::test_returns_the_tasks`
- R7: [x] `tests/tasks/test_infrastructure/test_task_repository.py::TestSQLAlchemyTaskRepository::test_saves_and_finds_a_task_by_id` (perfil y criticidad intactos) y `tests/tasks/test_presentation/test_tasks_routes.py::TestGetTaskEndpoint::test_returns_the_task`
- R8: [x] `tests/tasks/test_presentation/test_tasks_routes.py::TestGetTaskEndpoint::test_returns_404_when_the_task_does_not_exist`
- R9: [x] `tests/agents/test_use_cases/test_register_agent.py::TestRegisterAgent::test_registers_the_agent_with_its_profile` y `tests/agents/test_presentation/test_agents_routes.py::TestRegisterAgentEndpoint::test_returns_201_with_the_registered_agent`
- R10: [x] `tests/agents/test_use_cases/test_list_agents.py::TestListAgents::test_returns_the_catalog_with_the_profile_of_each_agent`, `tests/agents/test_presentation/test_agents_routes.py::TestListAgentsEndpoint::test_returns_the_catalog_with_profiles`, `tests/agents/test_infrastructure/test_agent_repository.py::TestSQLAlchemyAgentRepository::test_saves_and_finds_an_agent_by_id`
- R11: [x] `tests/teams/test_use_cases/test_compose_team.py::TestComposeTeam::test_returns_the_team_its_score_and_the_explanation` (equipo + score + `explanation`) y `tests/teams/test_presentation/test_teams_routes.py::TestComposeTeamEndpoint::test_returns_the_team_its_score_and_the_explanation`
- R12: [x] `tests/teams/test_domain/test_affinity.py::TestPurity::test_affinity_functions_are_sync_and_io_free` (las 5 funciones no son corrutinas) + `test_affinity_results_are_deterministic` + `tests/layout/test_layer_dependencies.py::test_domain_does_not_import_frameworks_or_logging` (el dominio no importa `sqlalchemy`/`httpx`/`fastapi`). Verificado además por grep propio: sin imports de IO en `teams/domain/services/affinity.py`.
- R13: [x] `tests/teams/test_domain/test_affinity.py::TestCoverage::test_coverage_exact_archetypes_is_one` (`== 1.0`) y `test_level_coverage_exact_archetype_is_one` (`== 1.0`)
- R14: [x] `tests/teams/test_domain/test_affinity.py::TestCoverage::test_coverage_related_archetype_is_between_zero_and_one` (`0.0 < score < 1.0`) y `test_level_coverage_related_archetype_is_between_zero_and_one`, más `tests/teams/test_domain/test_composition.py::TestComposeTeam::test_compose_team_falls_back_to_related_archetypes`
- R15: [x] `tests/teams/test_domain/test_affinity.py::TestTeamScore::test_team_score_combines_coverage_and_conviviality` (cobertura de los tres niveles + `total == coverage + conviviality`) y `test_team_score_conviviality_is_the_mean_of_pairs`
- R16: [x] `tests/teams/test_domain/test_composition.py::TestComposeTeam::test_compose_team_greedy_prefers_the_best_candidate_per_level` y `test_compose_team_returns_the_score_of_every_evaluated_candidate`, más `tests/teams/test_use_cases/test_compose_team.py::TestComposeTeam::test_returns_the_score_of_every_evaluated_candidate`
- R17: [x] `tests/teams/test_domain/test_composition.py::TestComposeTeam::test_compose_team_does_not_repeat_agent` y `test_compose_team_leaves_out_an_already_chosen_agent` (`member_ids.count("perfect") == 1`)
- R18: [x] `tests/teams/test_domain/test_composition_uncovered_hard.py::TestUncoveredHardArchetype::test_compose_team_raises_when_no_agent_covers_hard` (aserta `error.value.archetype == "astronaut"`) y `tests/teams/test_presentation/test_teams_routes.py::TestComposeTeamEndpoint::test_returns_409_when_nobody_covers_the_hard_archetype` (409 + `body["archetype"]`)
- R19: [x] `tests/teams/test_use_cases/test_compose_team.py::TestComposeTeam::test_explanation_comes_from_a_template_with_the_score_numbers` (aserta las líneas exactas de la plantilla y los números del score; sin modelo)

**Ningún `R1`…`R19` queda sin test.** El mapa de `progress/impl_arranque.md` es correcto: los 124 node-ids existen con esos nombres exactos.

## Tasks completas

Las 35 tasks de `specs/arranque/tasks.md` están `[x]` y el trabajo existe (verificado fichero a fichero):

- T1–T5: [x] — `agents/domain/value_objects/{archetype,archetype_level}.py`, `teams/domain/value_objects/affinity_weights.py`, `teams/domain/services/{affinity,composition}.py`, `teams/domain/entities/team.py` + `teams/domain/exceptions/team.py`
- T6–T8: [x] — `tasks/domain/value_objects/{required_profile,criticity}.py`, `tasks/domain/entities/{task,task_status}.py`, `agents/domain/entities/{agent,agent_profile}.py`
- T9–T10: [x] — puertos ABC async en `tasks|agents|teams/application/interfaces/`
- T11–T16: [x] — `classify_and_create_task.py`, `get_task.py`/`list_tasks.py`, `register_agent.py`/`list_agents.py`, `compose_team.py`, DTOs + `team_explanation.py`, `ClassifierUnavailableError`
- T17–T22: [x] — `llm_task_classifier.py` (1 llamada, JSON, timeout), `models.py` ×3, repositorios ×3, `alembic/versions/0001_arranque.py`, presentación ×3, wiring en `main.py`
- T23–T35: [x] — los 124 tests y el mapa en `progress/impl_arranque.md`

## Checkpoints

- C1: [x] — `pytest tests/ -v` → `124 passed`
- C2: [x] — `./init.sh` → `[OK] Entorno listo` (exit 0)
- C3: [x] — sin `print()` en `src/`, `alembic/`, `tests/` (solo la cadena literal del test de layout)
- C4: [x] — sin `TODO`/`FIXME`/`XXX` en `src/`, `tests/`, `alembic/`
- C5: [x] — sin ficheros temporales (ni `.db`, `.sqlite`, `.log`, `.tmp`, `.bak`; solo caches y `egg-info`, ambos ignorados por git)
- C6: [x] — grep propio: cero imports de `.infrastructure`/`.application` desde ningún `domain/`; respaldado por `tests/layout/test_layer_dependencies.py`
- C7: [x] — grep propio: cero imports de `infrastructure` en `agents|tasks|teams/application/`; el cross-module va por puertos ABC
- C8: [x] — `teams` define `AgentCatalog`/`TaskReader` y los implementa en `infrastructure/adapters/{agent_catalog_adapter,task_read_adapter}.py`; no hay import directo de `application/` ni `infrastructure/` de otro módulo
- C9: [x] — entidades `@dataclass` (`Agent`, `Task`, `Team`), VOs `@dataclass(frozen=True)` (`Archetype`, `ArchetypeLevel`, `Criticity`, `RequiredProfile`, `TaskStatus`, `TeamScore`, `CandidateScore`)
- C10: [x] — `AgentNotFoundError`/`TaskNotFoundError` ← `EntityNotFoundError`; `InvalidProfileError`/`InvalidCriticityError`/`EmptyTaskTextError` ← `ValidationError`; `UncoveredHardArchetypeError` ← `DomainException`
- C11: [x] — todos los DTOs son `@dataclass(frozen=True)` con datos primitivos
- C12: [x] — commands (`ClassifyAndCreateTask`, `RegisterAgent`, `ComposeTeam`) exponen `async def execute(...) -> ResultType`; las queries (`GetTask`, `ListTasks`, `ListAgents`) no reciben `EventBus` ni publican eventos
- C13: [x] — `SQLAlchemyAgentRepository(AgentRepository)`, `SQLAlchemyTaskRepository(TaskRepository)`, `SQLAlchemyTeamRepository(TeamRepository)`
- C14: [x] — `RegisterAgent`/`ComposeTeam`/`ClassifyAndCreateTask` (imperativo), `GetTask`/`ListTasks`/`ListAgents` (interrogativo), `SQLAlchemy*Repository`, `AgentCatalogAdapter`/`TaskReadAdapter`
- C15: [x] — los DTOs con nombre ya fijado en `docs/architecture.md` mantienen `Result` (`AgentResult`, `AgentListResult`, `TaskResult`, `TaskListResult`, `TeamResult`), que es la excepción que contempla la convención; las vistas anidadas (`TeamMemberResult`, `TeamScoreResult`, `CandidateScoreResult`) siguen ese mismo patrón por homogeneidad. Ver *Observaciones*, punto 2.
- C16: [x] — N/A: la feature no añade handlers de eventos (publica `AgentRegistered`/`TaskClassified`/`TeamComposed`, pero no requiere suscriptores)
- C17: [x] — todo el logging usa `get_logger(__name__)` de `shared.infrastructure.logger` (`llm_task_classifier.py` y los tres `exception_handlers.py`); cero `logging.getLogger`/`structlog.get_logger` directos
- C18: [x] — grep propio: cero imports de `structlog`/`logging` en `domain/` y `application/`; respaldado por el test de layout
- C19: [x] — R1…R19 con al menos un test concreto (ver arriba)
- C20: [x] — 35/35 tasks en `[x]`
- C21: [x] — mapa `R<n> → test` documentado en `progress/impl_arranque.md`, y verificado como correcto
- C22: [x] — `alembic/versions/0001_arranque.py` crea `agents`, `tasks`, `teams`; `alembic check` tras `upgrade head` → `No new upgrade operations detected` (modelos y migración cuadran)
- C23: [x] — `alembic upgrade head` sin errores (y `downgrade base` también)
- C24: [x] — `python scripts/export_openapi.py` regenera `openapi.yaml` **byte a byte idéntico**: el contrato ya estaba al día

## Red en los tests

- [x] Ningún test sale a la red. El único punto con red del sistema (`tasks/infrastructure/adapters/llm_task_classifier.py`) se prueba con `httpx.MockTransport` en `tests/tasks/test_infrastructure/test_llm_task_classifier.py` (9 tests, incluidos HTTP 500, timeout, JSON inválido y campos ausentes). Los tests de presentación usan `httpx.ASGITransport(app=app)`. Verificado por grep: no hay `httpx.AsyncClient` sin `MockTransport` ni `requests`/`aiohttp`/`urlopen`/`socket` en `tests/`.

## Cambios requeridos

Ninguno.

## Observaciones (no bloquean)

1. **Imports de dominio cross-module.** `teams/domain/services/{affinity,composition}.py` importan `AgentProfile`/`Agent` de `agents/domain` y `RequiredProfile` de `tasks/domain`; `tasks/domain/value_objects/required_profile.py` importa `Archetype`/`ArchetypeLevel` de `agents/domain`. La tabla de `docs/architecture.md` dice que `domain/` solo importa `shared.domain` y el propio módulo, así que roza esa frontera; pero `specs/arranque/design.md` **fija esas firmas** (`coverage(required: RequiredProfile, profile: AgentProfile)`, `compose_team(required, candidates: list[Agent])`) y el `implementer` lo declara en `progress/impl_arranque.md`. C6/C8 no lo prohíben (hablan de `application/` e `infrastructure/`). Queda como tensión documentada, no como defecto.
2. **Sufijo de los DTOs anidados.** `TeamMemberResult`, `TeamScoreResult` y `CandidateScoreResult` son clases nuevas y usan `Result` en vez de `DTO`. La convención admite `Result` para DTOs "existentes" y `docs/architecture.md` ya nombraba así a `TeamResult`/`TeamExplanation`; mantener el mismo sufijo en el mismo fichero es lo más homogéneo. Si el leader quiere aplicar C15 al pie de la letra, el cambio es renombrar esas tres clases y sus usos en `team_result.py`, `schemas.py` y los tests.
3. **`alembic.ini`** conserva la URL de plantilla (`mysql+aiomysql://ikctl_user:...`) y depende de que `alembic/env.py` la sobreescriba con `DB_URL`. El fichero no lo toca esta feature (no aparece en `git status`), pero conviene limpiarlo en el arranque del repo.
4. **Extra aditivo.** `tests/layout/test_layer_dependencies.py` y los tests de dominio de `tasks`/`agents` no estaban en `tasks.md`; son aditivos y no cambian el diseño fijado.

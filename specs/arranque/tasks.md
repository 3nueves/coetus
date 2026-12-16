# Tasks — Feature #1 `arranque`

> El `implementer` marca `[x]` cada task al completarla. El `reviewer` rechaza si queda
> alguna `[ ]` sin justificación documentada.

## Dominio — `teams` (puro, sin IO)

- [x] T1 — Crear `Archetype` y `ArchetypeLevel` en `src/coetus/agents/domain/value_objects/`. Cubre: R5.
- [x] T2 — Crear `ARCHETYPE_RELATIONS` y `AFFINITY_WEIGHTS` en `src/coetus/teams/domain/value_objects/affinity_weights.py`. Cubre: R13, R14.
- [x] T3 — Crear `has_affinity`, `coverage`, `pair_conviviality` y `team_score` en `src/coetus/teams/domain/services/affinity.py`. Cubre: R12, R13, R14, R15.
- [x] T4 — Crear `compose_team` (greedy) en `src/coetus/teams/domain/services/composition.py`. Cubre: R16, R17.
- [x] T5 — Crear `Team`, `TeamScore` y `UncoveredHardArchetypeError` en `src/coetus/teams/domain/`. Cubre: R18.

## Dominio — `tasks` y `agents`

- [x] T6 — Crear `RequiredProfile` y `Criticity` en `src/coetus/tasks/domain/value_objects/`. Cubre: R5.
- [x] T7 — Crear `Task` y `TaskStatus` en `src/coetus/tasks/domain/entities/`. Cubre: R4.
- [x] T8 — Crear `Agent` y `AgentProfile` en `src/coetus/agents/domain/entities/`. Cubre: R9.

## Puertos

- [x] T9 — Definir `TaskClassifier` en `src/coetus/tasks/application/interfaces/task_classifier.py`. Cubre: R2.
- [x] T10 — Definir `TaskRepository`, `AgentRepository` y `TeamRepository` (ABCs async). Cubre: R6, R7, R10.

## Aplicación

- [x] T11 — Crear `ClassifyAndCreateTask` en `src/coetus/tasks/application/commands/`. Cubre: R1, R2, R4.
- [x] T12 — Crear `GetTask` y `ListTasks` en `src/coetus/tasks/application/queries/`. Cubre: R6, R7.
- [x] T13 — Crear `RegisterAgent` y `ListAgents` en `src/coetus/agents/application/`. Cubre: R9, R10.
- [x] T14 — Crear `ComposeTeam` en `src/coetus/teams/application/commands/`. Cubre: R11, R18.
- [x] T15 — Crear los DTOs (`TaskResult`, `TaskListResult`, `AgentResult`, `AgentListResult`, `TeamResult`) y la plantilla de explicación. Cubre: R19.
- [x] T16 — Crear `ClassifierUnavailableError` en `src/coetus/tasks/application/exceptions.py`. Cubre: R2.

## Infraestructura

- [x] T17 — Crear `LlmTaskClassifier` en `src/coetus/tasks/infrastructure/adapters/` (una llamada, salida JSON, timeout). Cubre: R2, R4.
- [x] T18 — Crear los modelos SQLAlchemy (`AgentModel`, `TaskModel`, `TeamModel`). Cubre: R6, R7, R10.
- [x] T19 — Crear los repositorios SQLAlchemy de los tres módulos. Cubre: R6, R7, R10.
- [x] T20 — Crear la migración `alembic/versions/0001_arranque.py`. Cubre: R6, R7, R10.
- [x] T21 — Crear la capa de presentación de los tres módulos (`routes.py`, `schemas.py`, `deps.py`, `exception_handlers.py`). Cubre: R1, R6, R7, R8, R9, R10, R11.
- [x] T22 — Cablear todo en `src/coetus/main.py` (Composition Root). Cubre: R1, R11.

## Tests

- [x] T23 — `tests/teams/test_domain/test_affinity.py`: cobertura exacta = 1.0, relacionada < 1.0 y > 0.0, sin relación = 0.0. Cubre: R12, R13, R14.
- [x] T24 — `tests/teams/test_domain/test_composition.py`: el equipo cubre los tres niveles, sin repetir agente. Cubre: R16, R17.
- [x] T25 — `tests/teams/test_domain/test_composition_uncovered_hard.py`: sin agente que cubra `hard` → error. Cubre: R18.
- [x] T26 — `tests/tasks/test_use_cases/test_classify_and_create_task.py`: una frase → una o más tareas; el perfil viene del fake. Cubre: R1, R2.
- [x] T27 — `tests/tasks/test_use_cases/test_classify_and_create_task_low_confidence.py`: confianza baja → marcada para revisión y creada. Cubre: R4.
- [x] T28 — `tests/tasks/test_use_cases/test_classify_and_create_task_empty_text.py`: texto vacío → error. Cubre: R3.
- [x] T29 — `tests/tasks/test_use_cases/test_invalid_profile.py`: arquetipo, nivel o criticidad fuera de catálogo → error. Cubre: R5.
- [x] T30 — `tests/agents/test_use_cases/test_register_agent.py` y `test_list_agents.py`. Cubre: R9, R10.
- [x] T31 — `tests/teams/test_use_cases/test_compose_team.py`: puntuación, candidatos evaluados y explicación sin modelo. Cubre: R11, R15, R16, R19.
- [x] T32 — `tests/tasks/test_infrastructure/test_llm_task_classifier.py`: con `httpx.MockTransport`, sin red. Cubre: R2.
- [x] T33 — `tests/*/test_infrastructure/`: repositorios contra SQLite in-memory. Cubre: R6, R7, R10.
- [x] T34 — `tests/*/test_presentation/`: endpoints con `httpx.AsyncClient` y fakes. Cubre: R1, R6, R7, R8, R9, R10, R11.
- [x] T35 — Documentar el mapa `R<n> → test` en `progress/impl_arranque.md`. Cubre: (trazabilidad).

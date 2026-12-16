# Arquitectura — coetus

> Este documento define el estándar arquitectónico de coetus. Los agentes revisores
> evalúan código contra este archivo. Si no está aquí, no es un requisito.
> Las herramientas concretas viven en `tech_stack.md`.
> Las convenciones de código viven en `conventions.md`.

## Estilo arquitectónico: Clean Architecture modular

El sistema se organiza en **módulos** bajo `src/coetus/`, cada uno con **cuatro capas
concéntricas**. La regla de dependencia es estricta: las capas internas nunca
importan las externas.

```
src/coetus/
├── shared/          ← Kernel compartido (DomainException, DomainEvent, EventBus, DB)
├── agents/          ← Catálogo de agentes y sus perfiles (arquetipos)
├── tasks/           ← Tareas: clasificación, perfil requerido y criticidad
├── teams/           ← Composición del equipo: afinidad y puntuación
└── execution/       ← Ejecución: contrato, artefactos y rectificación (feature posterior)
```

### Capas dentro de cada módulo

```
┌──────────────────────────────────────────────────────────────┐
│  Presentation                                                 │
│  routes.py · schemas.py · deps.py · exception_handlers.py     │  ← FastAPI
│  ┌──────────────────────────────────────────────────────────┐ │
│  │  Application                                              │ │
│  │  commands/ · queries/ · tasks/ · handlers/               │ │  ← Casos de uso
│  │  interfaces/ (ports) · dtos/ · exceptions.py              │ │
│  │  ┌────────────────────────────────────────────────────┐  │ │
│  │  │  Domain                                             │  │ │  ← Entidades, VOs, reglas
│  │  │  entities/ · value_objects/ · exceptions/ · events/ │  │ │
│  │  └────────────────────────────────────────────────────┘  │ │
│  └──────────────────────────────────────────────────────────┘ │
│  Infrastructure                                               │
│  repositories/ · persistence/ · adapters/ · exceptions.py     │  ← SQLAlchemy, LLM, shell
└──────────────────────────────────────────────────────────────┘
```

| Capa | Qué contiene | Puede importar |
|------|--------------|----------------|
| `domain/` | Entidades (`Agent`, `Task`, `Team`), value objects, excepciones de dominio, eventos de dominio | `shared.domain`, el propio módulo y **el `domain/` de otro módulo** (vocabulario compartido). Nunca `application/` ni `infrastructure/`. |
| `application/` | Commands, queries, tasks, handlers, DTOs, puertos (ABC) y excepciones de aplicación | `domain/`, `shared.domain`, `shared.application.interfaces` |
| `infrastructure/` | Repositories (SQLAlchemy), adapters (cross-module, LLM, shell), persistence models | `domain/`, `application/` |
| `presentation/` | Routers FastAPI, schemas Pydantic, deps, exception handlers | `application/`, `infrastructure/` (solo para wiring en `deps.py`) |

## Vocabulario de dominio compartido

La regla de dependencia prohíbe importar `application/` o `infrastructure/` de otro módulo.
**No** prohíbe importar su `domain/`: los módulos comparten un **vocabulario de dominio**.

Ejemplo real (`teams/domain/services/affinity.py`):

```python
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
```

Es deliberado. `coverage(required: RequiredProfile, profile: AgentProfile)` necesita los dos
vocabularios; esconderlos detrás de primitivas haría la función peor y más frágil. Lo que sigue
prohibido es que el dominio conozca **casos de uso** o **detalles técnicos** de otro módulo.

## Principios

1. **Regla de dependencia.** El dominio no sabe que existe FastAPI, SQLAlchemy
   ni `structlog`. Si una entidad de dominio importa una librería externa,
   es un defecto de arquitectura.

2. **Errores explícitos.** Las funciones que pueden fallar lanzan excepciones
   nombradas del dominio (heredan de `DomainException`), no devuelven `None`.
   La capa de presentación las captura y transforma en respuestas HTTP.

3. **Inmutabilidad en el dominio.** Las entidades de dominio son
   `@dataclass(frozen=True)`. Modificar = crear una nueva instancia con
   `dataclasses.replace()`.

4. **El logger vive en infraestructura.** La capa de dominio y aplicación
   nunca instancian un logger directamente. Si necesitan registrar algo,
   lanzan un evento de dominio o devuelven un resultado que la capa superior
   loguea.

5. **Atomicidad en escrituras críticas.** Toda operación que modifica estado
   (crear servidor, lanzar pipeline, ejecutar operación) debe ser transaccional.
   Nunca dejar la base de datos en estado inconsistente.

6. **CQRS.** Los casos de uso se dividen en **commands** (escritura, mutan
   estado, publican eventos) y **queries** (solo lectura, no publican eventos).
   Un caso de uso = una clase con un método `execute()`.

7. **Un módulo por contexto.** Cada módulo (`agents`, `tasks`, `teams`,
   `execution`) es un bounded context independiente. Se comunican
   entre sí mediante puertos locales y adaptadores, nunca por importación
   directa de application/infrastructure de otro módulo (ver sección
   "Comunicación cross-module").

## Shared Kernel

`src/coetus/shared/` contiene código compartido por todos los módulos. Es estable
y minimal — solo abstracciones que los módulos necesitan para inter-operar.

```
shared/
├── domain/
│   ├── exceptions.py        ← DomainException, ValidationError, EntityNotFoundError…
│   ├── events.py             ← DomainEvent (base para todos los eventos de dominio)
│   └── token_usage.py        ← Uso de tokens de una llamada al modelo (VO compartido)
├── application/
│   └── interfaces/
│       └── event_bus.py      ← EventBus (ABC), EventHandler (ABC)
└── infrastructure/
    ├── database.py           ← create_engine, create_session_factory, get_db_session
    ├── event_bus.py           ← InMemoryEventBus (implementación)
    ├── llm_json.py            ← Ayudantes de parseo JSON de los adaptadores de modelo
    ├── llm_usage.py           ← Lee el uso de tokens del proveedor o lo estima
    ├── logger.py              ← Configuración de logging (JsonFormatter)
    └── presentation/
        └── api_key.py         ← Comprobación de la clave de API de los endpoints que mutan
```

**Reglas del Shared Kernel:**
- `shared.domain` solo define tipos base (`DomainException`, `DomainEvent`).
  Nunca contiene lógica de negocio específica de un módulo.
- `shared.application.interfaces` define puertos compartidos (`EventBus`).
- `shared.infrastructure` contiene wiring técnico (DB, cache, logging).
  Los módulos importan de aquí **solo en la capa infrastructure**, nunca en
  domain o application.

## Domain Events

Los eventos de dominio permiten que los módulos reaccionen a hechos ocurridos
sin acoplamiento directo.

### Flujo

1. Un **command** ejecuta lógica de negocio y produce un evento:
   ```python
   event = ServerRegistered.create(server_id=server.id, user_id=user_id, ...)
   await self._event_bus.publish(event)
   ```

2. Un **handler** en `application/handlers/` reacciona al evento:
   ```python
   # teams/application/handlers/on_task_classified.py
   class RemoveServerFromGroups(EventHandler):
       async def handle(self, event: DomainEvent) -> None:
           # lógica de reacción
   ```

3. El **EventBus** se inyecta como puerto (`EventBus` ABC) y se implementa
   en `shared.infrastructure.event_bus.InMemoryEventBus`. El wiring se hace
   en `main.py`.

### Catálogo por módulo

| Módulo | Eventos |
|--------|---------|
| agents | `AgentRegistered` |
| tasks | `TaskClassified` |
| teams | `TeamComposed` |
| execution | `ArtifactReserved`, `UnitDelivered`, `CriterionFailed`, `UnitRepaired`, `ExecutionFinished` (feature posterior) |

## CQRS

Los casos de uso se organizan siguiendo el patrón CQRS (Command Query
Responsibility Segregation):

### Commands (`application/commands/`)

- Mutan estado. Devuelven un DTO o `None`.
- Publican eventos de dominio vía `EventBus`.
- Ejemplo: `RegisterAgent`, `ClassifyAndCreateTask`, `ComposeTeam`.

```python
class RegisterServer:
    def __init__(self, server_repository, credential_repository, event_bus):
        self._server_repo = server_repository
        self._credential_repo = credential_repository
        self._event_bus = event_bus

    async def execute(self, user_id, name, host, ...) -> ServerResult:
        server = Server(id=str(uuid4()), ...)
        await self._server_repo.save(server)
        event = ServerRegistered.create(...)
        await self._event_bus.publish(event)
        return ServerResult.from_entity(server)
```

### Queries (`application/queries/`)

- Solo lectura. No mutan estado ni publican eventos.
- Ejemplo: `GetTask`, `ListTasks`, `ListAgents`.

```python
class GetServer:
    def __init__(self, server_repository):
        self._server_repo = server_repository

    async def execute(self, user_id, server_id) -> ServerResult:
        server = await self._server_repo.find_by_id(server_id, user_id)
        if server is None:
            raise ServerNotFoundError(server_id)
        return ServerResult.from_entity(server)
```

### Tasks (`application/tasks/`)

- Orquestación asíncrona (background tasks). Se ejecutan fuera del request
  HTTP, creando sus propias sesiones de DB.
- Ejemplo: `RunExecution` (feature posterior).

### Handlers (`application/handlers/`)

- Reaccionan a eventos de dominio. Se suscriben al `EventBus`.
- Ejemplo: `OnTaskClassified` (se suscribe a `TaskClassified`).

## Comunicación cross-module

Los módulos se comunican entre sí mediante **inversión de dependencia**:
cada módulo define sus propios **puertos locales** en `application/interfaces/`
y los implementa como **adaptadores** en `infrastructure/adapters/`.

### Patrón

```
teams/application/interfaces/
├── agent_catalog.py            ← ABC (puerto local): leer perfiles de agentes
└── task_reader.py              ← ABC (puerto local): leer la tarea y su perfil requerido

teams/infrastructure/adapters/
├── agent_catalog_adapter.py    ← Delega en SQLAlchemyAgentRepository
└── task_read_adapter.py        ← Delega en SQLAlchemyTaskRepository
```

El módulo consumidor **nunca** importa la implementación concreta de otro
módulo. Solo importa su propio puerto (ABC). El wiring se hace en
`main.py` (Composition Root).

### Composition Root

`main.py` es el único punto donde se conoce la implementación concreta de
cada puerto. Allí se cablean todas las dependencias:

- **Singletons** (creados una vez): `Settings`, `EventBus`, `GitPythonClient`,
  `InMemoryEventBus`, `LlmTaskClassifier`.
- **Scoped por request** (via FastAPI `Depends()`): `AsyncSession`,
  repositories, use cases, adapters.
- **Background task closures**: `_execute_operation_fn`,
  `_execute_pipeline_fn` — crean sus propias sesiones porque se ejecutan
  fuera del request scope.

```python
# main.py — ejemplo simplificado del wiring para pipelines
operation_launcher = OperationLauncherAdapter(
    launch_operation=LaunchOperation(
        operation_repository=SQLAlchemyOperationRepository(session),
        server_repository=ServerReadAdapter(session),
        kit_repository=KitReadAdapter(session),
        task_queue=None,         # No re-encola dentro de background task
        execute_fn=_execute_operation_fn,
        commit_fn=_commit_session,
        event_bus=event_bus,
    )
)
```

### Background Tasks y commit_fn

Las background tasks (`ExecuteOperation`, `ExecutePipelineOperations`)
se ejecutan fuera del request HTTP. Para manejar las sesiones de DB:

1. Crean su propia `AsyncSession` desde `_session_factory`.
2. Reciben un `commit_fn` inyectado que hace `session.commit()` antes de
   cada iteración de polling. Esto es necesario para que la sesión vea los
   cambios confirmados por otras sesiones entre iteraciones.

```python
async def _commit_session():
    await session.commit()
```

## DTOs

Los Data Transfer Objects (`application/dtos/`) son la interfaz entre la capa
de aplicación y la de presentación. Son `@dataclass(frozen=True)` y contienen
solo datos primitivos — nunca entidades de dominio.

```python
@dataclass(frozen=True)
class ServerResult:
    id: str
    name: str
    host: str | None
    status: str
    ...
```

Los routers de presentación convierten DTOs a respuestas Pydantic, y los
schemas de entrada (`CreateServerRequest`, `UpdateServerRequest`) se
convierten a parámetros primitivos que se pasan a los use cases.

## Flujo de datos — Clasificar una tarea

```bash
Usuario (cliente HTTP)
   │  POST /api/v1/tasks  (JSON: {"text": "..."})
   ▼
tasks/infrastructure/presentation/routes.py
   │  valida el schema Pydantic (CreateTaskRequest)
   ▼
tasks/infrastructure/presentation/deps.py
   │  inyecta ClassifyAndCreateTask vía FastAPI Depends()
   ▼
tasks/application/commands/classify_and_create_task.py
   │  pide el perfil al puerto TaskClassifier (ABC)
   │  construye las entidades Task con RequiredProfile y Criticity
   │  persiste vía TaskRepository (ABC)
   │  publica TaskClassified vía EventBus (ABC)
   ▼
tasks/infrastructure/adapters/llm_task_classifier.py
   │  UNA llamada HTTP al modelo → JSON con las tareas y su perfil
   ▼
tasks/infrastructure/repositories/task_repository.py (SQLAlchemy)
   │  INSERT en la tabla tasks
   ▼
PostgreSQL
```

## Flujo de datos — Componer un equipo

```bash
Usuario (cliente HTTP)
   │  POST /api/v1/teams/compose  ({"task_id": "..."})
   ▼
teams/infrastructure/presentation/routes.py
   │  inyecta ComposeTeam vía FastAPI Depends()
   ▼
teams/application/commands/compose_team.py
   │  lee la tarea (puerto task_reader) y el catálogo (puerto agent_catalog)
   ▼
teams/domain/services/composition.py
   │  FUNCIÓN PURA: cobertura + convivencia, greedy, sin IO
   │  devuelve el equipo y la puntuación de cada candidato
   ▼
teams/application/dtos/team_result.py
   │  TeamResult + explicación por plantilla (sin modelo)
   ▼
teams/infrastructure/repositories/team_repository.py
   │  INSERT en la tabla teams
   ▼
PostgreSQL
```

## Estructura de carpetas

```bash
coetus/
├── pyproject.toml                   ← Empaquetado (src-layout)
├── src/
│   └── coetus/
│       ├── main.py                  ← Composition Root + FastAPI app factory
│       ├── config/
│       │   └── settings.py          ← Configuración (env vars)
│       ├── shared/                   ← Kernel compartido
│       │   ├── domain/
│       │   │   ├── exceptions.py     ← DomainException, ValidationError, EntityNotFoundError…
│       │   │   ├── events.py         ← DomainEvent (base class)
│       │   │   └── token_usage.py    ← TokenUsage (uso de tokens de una llamada)
│       │   ├── application/
│       │   │   └── interfaces/
│       │   │       └── event_bus.py  ← EventBus ABC, EventHandler ABC
│       │   └── infrastructure/
│       │       ├── database.py       ← create_engine, session_factory, get_db_session
│       │       ├── event_bus.py      ← InMemoryEventBus (implementación)
│       │       ├── llm_json.py       ← Ayudantes de parseo JSON de los adaptadores
│       │       ├── llm_usage.py      ← Lee el uso del proveedor o lo estima
│       │       └── logger.py         ← structlog
│       │
│       ├── agents/                   ← Catálogo de agentes
│       │   ├── domain/
│       │   │   ├── entities/         ← Agent, AgentProfile
│       │   │   ├── value_objects/    ← Archetype, ArchetypeLevel
│       │   │   ├── exceptions/       ← AgentNotFoundError, InvalidProfileError
│       │   │   └── events/           ← AgentRegistered
│       │   ├── application/
│       │   │   ├── commands/         ← RegisterAgent
│       │   │   ├── queries/          ← ListAgents, GetAgent
│       │   │   ├── interfaces/       ← AgentRepository
│       │   │   ├── dtos/             ← AgentResult, AgentListResult
│       │   │   └── exceptions.py
│       │   └── infrastructure/
│       │       ├── repositories/     ← SQLAlchemyAgentRepository
│       │       ├── persistence/      ← AgentModel
│       │       └── presentation/     ← routes.py, schemas.py, deps.py, exception_handlers.py
│       │
│       ├── tasks/                    ← Tareas (MÓDULO DE REFERENCIA)
│       │   ├── domain/
│       │   │   ├── entities/         ← Task, TaskStatus
│       │   │   ├── value_objects/    ← RequiredProfile, Criticity
│       │   │   ├── exceptions/       ← TaskNotFoundError, InvalidCriticityError…
│       │   │   └── events/           ← TaskClassified
│       │   ├── application/
│       │   │   ├── commands/         ← ClassifyAndCreateTask
│       │   │   ├── queries/          ← GetTask, ListTasks
│       │   │   ├── interfaces/       ← TaskClassifier, TaskRepository
│       │   │   ├── dtos/             ← TaskResult, TaskListResult, ClassifiedTask
│       │   │   └── exceptions.py     ← ClassifierUnavailableError
│       │   └── infrastructure/
│       │       ├── repositories/     ← SQLAlchemyTaskRepository
│       │       ├── persistence/      ← TaskModel
│       │       ├── adapters/         ← LlmTaskClassifier (el ÚNICO que usa red)
│       │       └── presentation/     ← routes.py, schemas.py, deps.py, exception_handlers.py
│       │
│       ├── teams/                    ← Composición del equipo
│       │   ├── domain/
│       │   │   ├── entities/         ← Team, TeamScore
│       │   │   ├── value_objects/    ← ARCHETYPE_RELATIONS, AFFINITY_WEIGHTS
│       │   │   ├── services/         ← affinity.py, composition.py (puras, sin IO)
│       │   │   ├── exceptions/       ← UncoveredHardArchetypeError
│       │   │   └── events/           ← TeamComposed
│       │   ├── application/
│       │   │   ├── commands/         ← ComposeTeam
│       │   │   ├── queries/          ← GetTeam, ListTeams
│       │   │   ├── interfaces/       ← TeamRepository, AgentCatalog, TaskReader
│       │   │   ├── dtos/             ← TeamResult, TeamExplanation
│       │   │   └── exceptions.py
│       │   └── infrastructure/
│       │       ├── repositories/     ← SQLAlchemyTeamRepository
│       │       ├── persistence/      ← TeamModel
│       │       ├── adapters/         ← AgentCatalogAdapter, TaskReadAdapter (cross-module)
│       │       └── presentation/     ← routes.py, schemas.py, deps.py, exception_handlers.py
│       │
│       └── execution/                ← Contrato, artefactos y rectificación (feature posterior)
│           └── domain/ · application/ · infrastructure/
│
├── alembic/                         ← Migraciones DB
│   └── versions/
├── tests/
│   ├── conftest.py                  ← Fixtures compartidas (AsyncSession, cliente HTTP)
│   ├── layout/                      ← Tests de estructura y contratos
│   ├── agents/
│   │   ├── test_domain/             ← Entidades y VOs
│   │   ├── test_use_cases/          ← Commands y queries (con mocks)
│   │   ├── test_infrastructure/     ← Repositorios (SQLite in-memory)
│   │   └── test_presentation/       ← Endpoints HTTP
│   ├── tasks/                       ← Misma estructura
│   ├── teams/                       ← Misma estructura
│   └── execution/                   ← Misma estructura
├── docs/
├── specs/
├── progress/
├── feature_list.json
├── AGENTS.md
└── init.sh
```

### Reglas sobre la estructura

- **`application/interfaces/`** define puertos (ABCs) que `infrastructure/` implementa.
  Es el mecanismo de inversión de dependencia que aísla el dominio de SQLAlchemy, del
  modelo y del shell.
- **`infrastructure/adapters/`** contiene adaptadores cross-module y de servicios
  externos. Cada módulo define sus propios puertos en `application/interfaces/` y los
  implementa en `infrastructure/adapters/`, delegando al repositorio concreto del módulo
  original. El wiring se hace en `main.py`.
- **`infrastructure/persistence/models.py`** contiene los modelos SQLAlchemy.
  Son detalle de infraestructura — las entidades de dominio nunca los referencian.
- **`main.py`** es el Composition Root. Singletons se crean al arranque,
  repositories y use cases se construyen per-request vía FastAPI `Depends()`,
  y las background tasks crean sus propias sesiones.
- **Versionado de API en la URL** (`/api/v1/...`), no en el paquete. El código
  vive en `src/coetus/`; las rutas siguen versionadas para permitir un futuro `v2`.
- Los tests replican la estructura del módulo:
  `tests/{module}/test_domain|test_use_cases|test_infrastructure|test_presentation/`.
- **Domain events** se publican desde commands y se consumen en
  `application/handlers/`. El `EventBus` se inyecta como puerto ABC.
- **Las funciones de afinidad y composición viven en `domain/services/` y son puras**:
  sin base de datos y sin red. Es lo que las hace testeables y explicables.

## Qué NO hacer

- No importar SQLAlchemy, `structlog` ni FastAPI desde `domain/`.
- No poner lógica de negocio en los routers de FastAPI ni en los schemas
  Pydantic. Los routers solo validan entrada, llaman al use case y
  transforman el DTO en respuesta HTTP.
- No usar `print()` para errores. Usa el logger de infraestructura y los
  códigos de estado HTTP apropiados.
- No mezclar casos de uso en un mismo servicio. Un caso de uso = una clase
  con un método `execute()`.
- No importar directamente `application/` o `infrastructure/` de otro
  módulo. Usar siempre un puerto local (`application/interfaces/`) y un
  adaptador (`infrastructure/adapters/`) con wiring en `main.py`.
- No instanciar un logger en `domain/` ni `application/`. El logging es
  responsabilidad de `infrastructure/` y `presentation/`.
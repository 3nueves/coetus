# Convenciones de código — coetus

> Homogeneidad extrema. La IA predice mejor cuando el repositorio se parece
> a sí mismo en todas partes.

## Gestión de dependencias y entorno

### Python

- **Gestor:** `requirements.txt` + `pip`.
- **Entorno virtual:** `.venv` en la raíz del proyecto.
- **Instalar dependencias:** `pip install -r requirements.txt`.
- **Añadir una dependencia:** editar `requirements.txt` y `pip install -r requirements.txt`.

```bash
# Arranque del entorno
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
pip install -r requirements.txt
```

### Herramientas

| Herramienta | Versión | Uso |
|-------------|---------|-----|
| Python | 3.13+ | Sintaxis moderna (`list[str]`, `str \| None`, `type X = ...`) |
| FastAPI | 0.115+ | Framework web asíncrono |
| SQLAlchemy | 2.x | ORM asíncrono (AsyncSession, `select()` style) |
| Alembic | 1.13+ | Migraciones de esquema |
| pytest | 8.x + pytest-asyncio | Tests asíncronos |
| Ruff | 0.4+ | Linting + formato (reemplaza flake8, isort, black) |
| structlog | 24.x | Logging estructurado |

## Estilo Python

- **Versión:** Python 3.13+ (sintaxis `list[str]`, `str | None`, `type X = ...`).
- **Formato:** Ruff (PEP 8 estricto). Líneas máximo 100 caracteres.
- **Imports:** stdlib primero, luego third-party, luego locales. Una línea por módulo.
- **Strings:** comillas dobles `"..."` siempre. Comillas simples solo para escapar comillas dobles dentro.
- **f-strings** para interpolación. Nada de `.format()` ni `%`.
- **Async:** todos los métodos `execute()` de use cases y repositorios son `async def`.

## Nombres

### Python — archivos y clases

| Tipo | Convención | Ejemplo |
|------|-----------|---------|
| Módulo/archivo | `snake_case` | `register_agent.py`, `agent_repository.py` |
| Clase (entidad) | `PascalCase` sustantivo | `Agent`, `Task`, `Team` |
| Clase (value object) | `PascalCase` sustantivo | `Archetype`, `Criticity` |
| Clase (excepción dominio) | `PascalCase` + `Error` | `AgentNotFoundError`, `UncoveredHardArchetypeError` |
| Clase (excepción app) | `PascalCase` + `Error` | `UseCaseException`, `ClassifierUnavailableError` |
| Clase (command) | `PascalCase` verbo imperativo | `RegisterAgent`, `ComposeTeam` |
| Clase (query) | `PascalCase` verbo interrogativo | `GetTask`, `ListAgents` |
| Clase (DTO) existente | `PascalCase` sustantivo + `Result` | `AgentResult`, `TeamResult` |
| Clase (DTO) nueva | `PascalCase` sustantivo + `DTO` | `TaskDTO`, `TaskListDTO` |
| Clase (DTO lista) existente | `PascalCase` + `ListResult` | `AgentListResult`, `TaskListResult` |
| Clase (DTO lista) nueva | `PascalCase` + `ListDTO` | `AgentListDTO`, `TaskListDTO` |
| Clase (repositorio port) | `PascalCase` sustantivo | `AgentRepository(ABC)` |
| Clase (repositorio impl) | `SQLAlchemy` + nombre port | `SQLAlchemyAgentRepository` |
| Clase (adapter) | `PascalCase` + `Adapter` | `AgentCatalogAdapter` |
| Clase (evento dominio) | `PascalCase` pasado | `AgentRegistered`, `TeamComposed` |
| Clase (handler) existente | `PascalCase` verbo | `OnTaskClassified` |
| Clase (handler) nueva | `PascalCase` verbo + `Handler` | `OnTaskClassifiedHandler` |
| Función/método | `snake_case` | `execute()`, `find_by_id()`, `save()` |
| Variable privada | prefijo `_` | `self._agent_repo`, `self._event_bus` |
| Constante módulo | `UPPER_SNAKE` | `VALID_LEVELS = {"hard", "medium", "soft"}` |

### Pydantic schemas (presentation)

| Tipo | Convención | Ejemplo |
|------|-----------|---------|
| Request | `PascalCase` verbo + `Request` | `CreateTaskRequest`, `RegisterAgentRequest` |
| Response | `PascalCase` sustantivo + `Response` | `TaskResponse`, `AgentListResponse` |
| List response | contenedor con `items`, `total`, `page`, `per_page` | `TaskListResponse` |

## Estructura de archivo Python

Cada archivo empieza con una docstring de una línea describiendo el propósito:

```python
"""Use Case para registrar un nuevo servidor remoto."""
from datetime import datetime, timezone
from uuid import uuid4

from coetus.tasks.domain.entities.task import Task
from coetus.tasks.domain.value_objects.criticity import Criticity
from coetus.tasks.domain.exceptions.task import TaskNotFoundError
from coetus.tasks.application.dtos.task_result import TaskResult
from coetus.tasks.application.interfaces.task_repository import TaskRepository
from coetus.shared.application.interfaces.event_bus import EventBus
```

### Orden de imports

1. **stdlib** — `from datetime import datetime`, `from uuid import uuid4`
2. **third-party** — `from fastapi import APIRouter`, `from sqlalchemy import select`
3. **locales** — `from coetus.tasks.domain...`

Separador: línea en blanco entre cada grupo.

## Domain layer

### Entidades

- `@dataclass` (NO frozen — las entidades mutan vía métodos).
- Identidad vía `id: str` (generado con `str(uuid4())`).
- `__eq__` y `__hash__` basados en `id`.
- `__post_init__` para validar invariantes y lanzar excepciones de dominio.
- Timestamps: `created_at: datetime`, `updated_at: datetime` (siempre UTC).

```python
@dataclass
class Task:
    id: str
    text: str
    required_profile: RequiredProfile
    criticity: Criticity
    status: TaskStatus
    needs_review: bool
    created_at: datetime
    # ...

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise EmptyTaskTextError(self.text)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Task):
            return NotImplemented
        return self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)

    def mark_for_review(self) -> None:
        self.needs_review = True
```

### Value Objects

- `@dataclass(frozen=True)` — siempre inmutables.
- Un solo campo `value: str` con validación en `__post_init__`.
- Constantes de valores válidos a nivel de módulo.

```python
VALID_LEVELS = {"hard", "medium", "soft"}

@dataclass(frozen=True)
class ArchetypeLevel:
    value: str

    def __post_init__(self) -> None:
        if self.value not in VALID_LEVELS:
            raise InvalidArchetypeLevelError(self.value)
```

### Excepciones

Heredan de `DomainException` (del shared kernel):

```python
from coetus.shared.domain.exceptions import DomainException

class AgentNotFoundError(DomainException):
    """Se lanza cuando se busca un agente que no existe."""

class UncoveredHardArchetypeError(DomainException):
    """Ningún agente del catálogo cubre el arquetipo hard requerido."""
```

Dos capas de excepciones propias:

| Capa | Base | Uso |
|------|------|-----|
| Dominio | `DomainException` | Violaciones de reglas de negocio |
| Aplicación | `UseCaseException` | Errores de casos de uso (autorización, estado) |

La capa de **infraestructura no define una excepción base propia**. Un adaptador traduce el
fallo del servicio externo al error del puerto que implementa (`ClassifierUnavailableError`,
`AgentRunError`) y un repositorio deja subir el error del driver tal cual (`SQLAlchemyError`,
p. ej. el `IntegrityError` de un `UNIQUE`). El estado HTTP lo decide siempre el error de
dominio o de aplicación, nunca uno de infraestructura.

### Eventos de dominio

Heredan de `DomainEvent` (del shared kernel). Se crean con factory method
o constructor directo:

```python
from coetus.shared.domain.events import DomainEvent

event = DomainEvent.create(
    event_type="TaskClassified",
    aggregate_id=task.id,
    aggregate_type="Task",
    payload={"criticity": task.criticity.value, "needs_review": task.needs_review},
)
await self._event_bus.publish(event)
```

## Application layer

### Commands (`application/commands/`)

- Una clase por archivo. Nombre: verbo imperativo (`RegisterAgent`, `ComposeTeam`).
- Constructor recibe dependencias por inyección, todas opcionales (`| None = None`).
- Almacenadas como `self._repo` (prefijo `_`).
- Método público `async def execute(self, ...) -> ResultType`.
- Publican eventos de dominio vía `EventBus` inyectado.

```python
class RegisterAgent:
    def __init__(
        self,
        agent_repository: AgentRepository | None = None,
        event_bus: EventBus | None = None,
    ) -> None:
        self._agent_repo = agent_repository
        self._event_bus = event_bus

    async def execute(self, name: str, profile: AgentProfile) -> AgentResult:
        agent = Agent(id=str(uuid4()), name=name, profile=profile)
        await self._agent_repo.save(agent)
        if self._event_bus is not None:
            await self._event_bus.publish(event)
        return AgentResult.from_entity(agent)
```

### Queries (`application/queries/`)

- Misma estructura que commands pero **solo lectura** — no mutan estado, no publican eventos.
- Nombre: verbo interrogativo (`GetTask`, `ListAgents`).
- Lanzan `NotFoundError` cuando la entidad no existe.

### Tasks (`application/tasks/`)

- Orquestación asíncrona (background tasks). Se ejecutan fuera del request HTTP.
- Reciben `commit_fn` inyectado para forzar commits de sesión entre iteraciones de polling.
- Ejemplo: `RunExecution` (feature posterior).

### Handlers (`application/handlers/`)

- Reaccionan a eventos de dominio. Implementan `EventHandler` del shared kernel.
- Se suscriben al `EventBus` en `main.py`.

### Puertos (`application/interfaces/`)

- ABCs que definen contratos. Heredan de `ABC` con métodos `@abstractmethod`.
- Todos los métodos son `async`.
- Nombre del archivo = nombre de la interfaz: `server_repository.py`.

```python
from abc import ABC, abstractmethod

class AgentRepository(ABC):
    @abstractmethod
    async def save(self, agent: Agent) -> None: ...

    @abstractmethod
    async def find_by_id(self, agent_id: str) -> Agent | None: ...

    @abstractmethod
    async def find_all(self) -> list[Agent]: ...
```

### DTOs (`application/dtos/`)

- `@dataclass(frozen=True)` — siempre inmutables.
- Contienen solo datos primitivos (`str`, `int`, `datetime`, `list[str]`). Nunca entidades de dominio.
- Nombres: `TaskResult`, `TaskListResult`, `TeamResult`.
- List results contienen: `items: list[ResultType]`, `total: int`, `page: int`, `per_page: int`.

### Excepciones de aplicación (`application/exceptions.py`)

```python
class UseCaseException(Exception):
    """Base para errores de casos de uso."""

class UnauthorizedOperationError(UseCaseException):
    """El usuario no tiene permisos para la operación."""
```

## Infrastructure layer

### Repositorios (`infrastructure/repositories/`)

- Implementan el port ABC. Nombre: `SQLAlchemy` + nombre del port.
- Constructor recibe `AsyncSession` (+ dependencias adicionales si necesario).
- Conversión entidad ↔ modelo SQLAlchemy con métodos `model_to_entity()` / `entity_to_model()`.
- Manejo de errores: el repositorio **no** envuelve el error del driver. `SQLAlchemyError`
  (p. ej. el `IntegrityError` de un `UNIQUE`) sube tal cual y lo decide quien llama.

```python
class SQLAlchemyAgentRepository(AgentRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, agent: Agent) -> None:
        model = self.entity_to_model(agent)
        self._session.add(model)
        await self._session.flush()

    async def find_by_id(self, agent_id: str) -> Agent | None:
        stmt = select(AgentModel).where(AgentModel.id == agent_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self.model_to_entity(model) if model else None
```

### Adaptadores cross-module (`infrastructure/adapters/`)

Cada módulo define sus propios puertos en `application/interfaces/` para
acceder a entidades de otros módulos. La implementación (adapter) vive en
`infrastructure/adapters/` y delega al repositorio concreto del módulo original.

Ejemplo — teams accediendo a agents:

```python
# teams/application/interfaces/agent_catalog.py (puerto ABC)
class AgentCatalog(ABC):
    @abstractmethod
    async def list_agents(self) -> list[Agent]: ...

# teams/infrastructure/adapters/agent_catalog_adapter.py (implementación)
class AgentCatalogAdapter(AgentCatalog):
    def __init__(self, session: AsyncSession) -> None:
        self._repo = SQLAlchemyAgentRepository(session)

    async def list_agents(self) -> list[Agent]:
        return await self._repo.find_all()
```

El wiring se hace en `main.py` (Composition Root).

### Persistence models (`infrastructure/persistence/models.py`)

- Modelos SQLAlchemy con `DeclarativeBase`.
- Mapped columns tipados: `Mapped[str]`, `Mapped[str | None]`, `Mapped[datetime]`.
- Columnas JSON para campos compuestos: `mapped_column(JSON, nullable=False)`.
- Nombres de tabla en plural: `__tablename__ = "agents"`, `__tablename__ = "tasks"`, `__tablename__ = "teams"`.

### Presentation (`infrastructure/presentation/`)

Cuatro archivos por módulo:

| Archivo | Contenido |
|---------|-----------|
| `routes_{resource}.py` o `routes.py` | `APIRouter` con endpoints. Usa `Annotated[Depends()]` |
| `schemas.py` | Pydantic `BaseModel` para request/response |
| `deps.py` | Funciones factory para inyección de dependencias FastAPI |
| `exception_handlers.py` | `@app.exception_handler()` para mapear excepciones de dominio → HTTP |

Convenciones de routers:

```python
router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])

@router.post("", status_code=status.HTTP_201_CREATED)
async def create_task(
    body: CreateTaskRequest,
    use_case: Annotated[ClassifyAndCreateTask, Depends(get_classify_and_create_task)],
) -> TaskListResponse:
    ...
```

Convenciones de schemas:

- Request: `CreateTaskRequest`, `RegisterAgentRequest`
- Response: `TaskResponse`, `AgentListResponse`
- List response: `items: list[TaskResponse]`, `total: int`, `page: int`, `per_page: int`
- Validación con `Field(...)`: `min_length`, `max_length`, `ge`, `le`, `examples`

## Composition Root (`main.py`)

`main.py` es el único punto donde se conocen las implementaciones concretas.

- **Singletons** (creados al arranque): `Settings`, `EventBus`, `GitPythonClient`, `PyJWTProvider`, adaptadores stateless.
- **Scoped por request** (via `Depends()`): `AsyncSession`, repositories, use cases.
- **Background task closures**: `_execute_operation_fn`, `_execute_pipeline_fn` — crean sus propias sesiones porque se ejecutan fuera del request HTTP.

```python
# Singleton
event_bus = InMemoryEventBus()

# Scoped por request (en deps.py)
async def get_db_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
    async for session in _get_db_session(request.app.state.session_factory):
        yield session

# Background task closure
async def _run_execution_fn(execution_id: str) -> None:
    async for session in get_db_session(_session_factory):
        team_repo = SQLAlchemyTeamRepository(session)
        # ... construye todo el grafo de dependencias
        task = RunExecution(...)
        await task.execute(execution_id)
```

## Tests

### Estructura

Los tests replican la estructura del módulo:

```
tests/
├── conftest.py                  ← Fixtures compartidas (AsyncSession, cliente HTTP)
├── layout/                      ← Tests de estructura y contratos
├── agents/
│   ├── test_domain/             ← Entidades, VOs, excepciones, eventos
│   ├── test_use_cases/          ← Commands y queries (con mocks)
│   ├── test_infrastructure/     ← Repositories (SQLite in-memory)
│   └── test_presentation/       ← Endpoints HTTP (con cliente de test)
├── tasks/
│   ├── test_domain/
│   ├── test_use_cases/
│   ├── test_infrastructure/
│   └── test_presentation/
├── teams/
│   ├── test_domain/
│   ├── test_use_cases/
│   ├── test_infrastructure/
│   └── test_presentation/
└── execution/
    ├── test_domain/
    ├── test_use_cases/
    ├── test_infrastructure/
    └── test_presentation/
```

### Convenciones de test

- **pytest-asyncio** con `asyncio_mode = auto` (configurado en `pytest.ini`).
- **Domain tests**: instancian entidades y VOs directamente, verifican invariantes y excepciones.
  - Clases de agrupación: `TestRequiredProfile`, `TestCriticity`, `TestTask`.
  - Cada método tiene docstring en español describiendo el comportamiento esperado.
- **Use case tests**: usan `AsyncMock()` para repositorios y buses de eventos.
  - Verifican que se llama al repositorio correcto y se devuelve el DTO esperado.
  - Tests de error: `with pytest.raises(UncoveredHardArchetypeError):`.
- **Infrastructure tests**: usan SQLite in-memory para tests de repositorios.
  - Fixtures `@pytest_asyncio.fixture` para crear sesiones y repositorios.
  - Helpers de factoría a nivel de módulo: `_make_task()`.
- **Presentation tests**: usan `httpx.AsyncClient` con `TestClient`.
  - Fakes para use cases: `FakeRegisterAgentOk` con `async def execute(...)`.
  - Override de dependencias: `app.dependency_overrides[get_register_agent] = ...`.

### Configuración pytest

```ini
[pytest]
asyncio_mode = auto
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
```

## Manejo de errores

Excepciones de dominio heredan de `DomainException` (en el shared kernel):

```python
from coetus.shared.domain.exceptions import DomainException

class AgentNotFoundError(DomainException):
    """Se lanza cuando se busca un agente que no existe."""
```

La capa de presentación (`exception_handlers.py`) captura excepciones de dominio
y las transforma en respuestas HTTP:

| Excepción | HTTP Status |
|-----------|-------------|
| `EntityNotFoundError` (y subclases) | 404 |
| `EntityAlreadyExistsError` | 409 |
| `ValidationError` | 422 |
| `InvalidStateError` | 422 |
| `BusinessRuleViolationError` | 422 |
| `UseCaseException` (y subclases) | 422 o 409 |
| Cualquier otra excepción no capturada (p. ej. un `SQLAlchemyError`) | 500 |

No hay handler para errores de infraestructura porque **no existe un tipo propio** de esa
capa: lo que no capturan los handlers anteriores lo convierte FastAPI en un 500.

Nunca se propaga un stack trace al cliente.

## Logging

### Python — structlog

Coetus usa `structlog` como librería de logging. La configuración vive en
`shared/infrastructure/logger.py`.

```python
from coetus.shared.infrastructure.logger import get_logger

logger = get_logger(__name__)

# Uso correcto: evento + pares clave-valor ( estilo key=value, no extra={} )
logger.info("task_classified", task_id=task.id, criticity=task.criticity.value)
logger.warning("classifier_low_confidence", task_id=task.id, confidence=confidence)
logger.error("composition_failed", task_id=task.id, error=str(exc), exc_info=True)
```

- **Nivel mínimo en producción:** `INFO`.
- **Nivel en desarrollo:** `DEBUG`.
- **Formato:** JSON estructurado en producción ( vía `JSONRenderer`), texto legible en desarrollo ( vía `ConsoleRenderer`).
- **Contexto por request:** `bind_context(request_id=..., user_id=...)` al inicio del request, `clear_context()` al final. Se usa en middleware.
- El logger **nunca** se instancia en `domain/` ni `application/`. Solo en `infrastructure/` y `presentation/`.
- No usar `print()` en ningún caso.
- Se usa `get_logger(__name__)` ( de `shared.infrastructure.logger`), no `logging.getLogger(__name__)` ni `structlog.get_logger()` directamente.

## Comentarios

Por defecto **no** se escriben. Solo se permiten cuando explican un *por qué*
no obvio (p. ej. workaround documentado, invariante sutil). Los nombres deben
hacer el resto.

Las docstrings son la excepción: cada módulo, clase y método público tiene una
docstring de una línea en español describiendo su propósito. Los métodos de
test también llevan docstring.
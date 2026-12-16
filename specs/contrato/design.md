# Design — Feature #4 `contrato`

> Módulo **nuevo**: `execution/`. El contrato, el registro de artefactos y la propiedad.
> **Sin ejecución**: no hay runner, no hay llamadas al modelo, no se lanza ningún criterio.
> El diseño viene **cerrado** en `docs/proyecto-coetus.md` §7 y en el apartado `execution`
> de `docs/architecture.md`; este documento lo baja a firmas, ficheros y excepciones.
> El **contrato HTTP existente no cambia** (R29).

## 1. Lo que ya estaba decidido (y este spec respeta)

| Decisión (documento) | Consecuencia en el código |
|---|---|
| «La unidad de propiedad es el artefacto» (§7.1) | El artefacto es la clave del registro: `Artifact(path, unit_id, status)` |
| «Estados `libre → reservado → entregado`» (§7.1) | `ArtifactStatus` con esos tres valores, y transiciones que no se saltan pasos |
| «Lo crea el orquestador, programáticamente» (§7.2) | `CreateContract` es el **único** caso de uso que escribe la estructura; ninguna llamada al modelo (R27) |
| Contrato = `tarea`, `equipo`, `unidades` (id, título, agente, artefactos, dependencias, criterio), `interfaces` (§7.2) | Agregado `Contract` con esas piezas |
| «El contexto viaja por el contrato» (§7.3) | El contrato se lee entero: `GetContract` |
| «Un solo escritor, muchos lectores» (§7.4) | Unidades e interfaces fijadas en la creación (R23); el resto son transiciones de estado (R24) |
| «La propiedad se **aplica**, no se pide» (§7.5) | `ArtifactNotOwnedError` en el dominio + `UNIQUE (contract_id, path)` en la base de datos |
| «Las interfaces: el único sitio donde hay que hablar… aquí **no** se habla: se declara» (§7.6) | `InterfaceDeclaration` es un VO declarativo del contrato; no hay diálogo ni llamada al modelo |
| «El handoff: cambio de estado + una línea en el contrato, no un mensaje» (§7.7) | `DeliverUnit` cambia estados y añade una línea a `handoff_log` (R19, R20) |
| Catálogo de eventos de `execution` (`architecture.md`) | Se publican `ArtifactReserved` y `UnitDelivered`. `CriterionFailed`, `UnitRepaired` y `ExecutionFinished` son de la feature #5 |
| «Artefactos con dueño único + **orden de dependencias**» (§4.3) | Se valida dependencia conocida, sin autorreferencia y **sin ciclos** al crear |

### Correspondencia con el JSON del documento (§7.2)

El ejemplo del documento usa claves en español; el código y la API siguen la convención del
repositorio (inglés, como `task_id` / `member_ids` / `criticity`):

| Documento §7.2 | Aquí |
|---|---|
| `tarea` | `task_id` |
| `equipo` | `team_id` + `member_ids` (el equipo compuesto de la tarea, no arquetipos sueltos) |
| `unidades[].id` / `titulo` / `agente` / `artefactos` / `depende_de` / `criterio` | `id` / `title` / `agent_id` / `artifacts` / `depends_on` / `criterion` |
| `interfaces[].firma` / `produce` / `consume` | `signature` / `produces` / `consumes` |

`unit.agent_id` es el **id de un agente del equipo** (no el nombre del arquetipo): el contrato
reparte el trabajo entre los miembros que la composición ya eligió, y `R3` lo verifica.

## 2. Alcance — ficheros

| Fichero | Acción |
|---|---|
| `src/coetus/execution/domain/value_objects/artifact_status.py` | nuevo — `ArtifactStatus` + constantes |
| `src/coetus/execution/domain/value_objects/unit_status.py` | nuevo — `UnitStatus` + constantes |
| `src/coetus/execution/domain/value_objects/interface_declaration.py` | nuevo — `InterfaceDeclaration` |
| `src/coetus/execution/domain/entities/artifact.py` | nuevo — `Artifact` (VO con estado) |
| `src/coetus/execution/domain/entities/unit.py` | nuevo — `Unit` |
| `src/coetus/execution/domain/entities/contract.py` | nuevo — `Contract` (raíz del agregado) |
| `src/coetus/execution/domain/services/contract_rules.py` | nuevo — reglas puras: dueño único, dependencias conocidas, sin ciclos |
| `src/coetus/execution/domain/exceptions/contract.py` | nuevo — excepciones de dominio |
| `src/coetus/execution/domain/events/artifact_reserved.py` | nuevo — `ArtifactReserved` |
| `src/coetus/execution/domain/events/unit_delivered.py` | nuevo — `UnitDelivered` |
| `src/coetus/execution/application/interfaces/contract_repository.py` | nuevo — puerto `ContractRepository` |
| `src/coetus/execution/application/interfaces/task_reader.py` | nuevo — puerto local `TaskReader` |
| `src/coetus/execution/application/interfaces/team_reader.py` | nuevo — puerto local `TeamReader` |
| `src/coetus/execution/application/dtos/unit_draft.py` | nuevo — `UnitDraft`, `InterfaceDraft` (entrada) |
| `src/coetus/execution/application/dtos/contract_result.py` | nuevo — `ContractResult`, `UnitResult`, `ArtifactResult`, `InterfaceResult`, `UnitListResult` |
| `src/coetus/execution/application/commands/create_contract.py` | nuevo — `CreateContract` |
| `src/coetus/execution/application/commands/reserve_artifact.py` | nuevo — `ReserveArtifact` |
| `src/coetus/execution/application/commands/deliver_unit.py` | nuevo — `DeliverUnit` |
| `src/coetus/execution/application/queries/get_contract.py` | nuevo — `GetContract` |
| `src/coetus/execution/application/queries/list_units.py` | nuevo — `ListUnits` |
| `src/coetus/execution/infrastructure/persistence/models.py` | nuevo — `ContractModel`, `ContractUnitModel`, `ContractArtifactModel` |
| `src/coetus/execution/infrastructure/repositories/contract_repository.py` | nuevo — `SQLAlchemyContractRepository` |
| `src/coetus/execution/infrastructure/adapters/task_read_adapter.py` | nuevo — `TaskReadAdapter` |
| `src/coetus/execution/infrastructure/adapters/team_read_adapter.py` | nuevo — `TeamReadAdapter` |
| `src/coetus/execution/infrastructure/presentation/routes.py` | nuevo — `router` con prefijo `/api/v1/contracts` |
| `src/coetus/execution/infrastructure/presentation/schemas.py` | nuevo — request/response Pydantic |
| `src/coetus/execution/infrastructure/presentation/deps.py` | nuevo — wiring por petición |
| `src/coetus/execution/infrastructure/presentation/exception_handlers.py` | nuevo — mapeo a HTTP |
| `alembic/versions/0002_contrato.py` | nuevo — `down_revision = "0001_arranque"` |
| `alembic/env.py` | importar los tres modelos de `execution` para que `Base.metadata` los conozca (sin la línea, `alembic check` detecta `DROP TABLE` de las tablas del contrato) |
| `src/coetus/main.py` | registrar handlers e incluir el router de `execution` |
| `tests/conftest.py` | importar los tres modelos nuevos para que `create_all` cree sus tablas |
| `tests/execution/**` | tests nuevos por capa (§9) |
| `tests/layout/test_http_contract.py` | nuevo — congela el contrato HTTP existente (R29) |

No se toca `src/coetus/tasks/`, `src/coetus/agents/`, `src/coetus/teams/` ni `docs/`.

## 3. Dominio

### 3.1 Value objects

```python
# value_objects/artifact_status.py
FREE_STATUS = "libre"
RESERVED_STATUS = "reservado"
DELIVERED_STATUS = "entregado"
VALID_ARTIFACT_STATUSES = frozenset({FREE_STATUS, RESERVED_STATUS, DELIVERED_STATUS})

@dataclass(frozen=True)
class ArtifactStatus:
    value: str
    def __post_init__(self) -> None: ...   # ValidationError si no está en VALID_ARTIFACT_STATUSES

# value_objects/unit_status.py
PENDING_UNIT_STATUS = "pendiente"
DELIVERED_UNIT_STATUS = "entregada"
VALID_UNIT_STATUSES = frozenset({PENDING_UNIT_STATUS, DELIVERED_UNIT_STATUS})

@dataclass(frozen=True)
class UnitStatus:
    value: str
    def __post_init__(self) -> None: ...   # ValidationError

# value_objects/interface_declaration.py
@dataclass(frozen=True)
class InterfaceDeclaration:
    signature: str     # "create_user(email, password) -> UserId"
    produces: str      # id de la unidad que la produce
    consumes: str      # id de la unidad que la consume
    def __post_init__(self) -> None: ...   # ValidationError si signature vacía o produces == consumes
```

### 3.2 Artefacto y unidad

```python
# entities/artifact.py — el artefacto es el dueño de la propiedad: inmutable, se reemplaza
@dataclass(frozen=True)
class Artifact:
    path: str
    unit_id: str
    status: ArtifactStatus
    def __post_init__(self) -> None: ...              # EmptyArtifactPathError si path vacío
    def reserve(self) -> "Artifact": ...              # libre → reservado
    def deliver(self) -> "Artifact": ...              # reservado → entregado

# entities/unit.py
@dataclass
class Unit:
    id: str
    title: str
    agent_id: str
    artifacts: list[Artifact]
    depends_on: list[str]
    criterion: str
    status: UnitStatus
    def artifact(self, path: str) -> Artifact | None: ...
    def artifact_paths(self) -> list[str]: ...        # orden de declaración
```

`Unit` es una entidad (`@dataclass`, muta por métodos del contrato, no por setters públicos);
`Artifact` es un value object `frozen=True`: cambiar su estado **es** un artefacto nuevo
(`dataclasses.replace`), lo que hace imposible una mutación a medias.

### 3.3 `Contract` — raíz del agregado

```python
# entities/contract.py
@dataclass
class Contract:
    id: str
    task_id: str
    team_id: str
    member_ids: list[str]
    units: list[Unit]
    interfaces: list[InterfaceDeclaration]
    handoff_log: list[str]
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None: ...
    def find_unit(self, unit_id: str) -> Unit | None: ...
    def assert_can_write(self, unit_id: str, artifact_path: str) -> None: ...
    def reserve_artifact(self, unit_id: str, artifact_path: str) -> Artifact: ...
    def deliver_unit(self, unit_id: str) -> str: ...
```

`__post_init__` valida, en este orden, y lanza la excepción de dominio correspondiente:

1. `task_id`, `team_id` y `member_ids` no vacíos → `ValidationError`.
2. `units` no vacío → `EmptyContractError`.
3. ids de unidad únicos → `DuplicateUnitError`.
4. título y criterio de cada unidad no vacíos → `EmptyCriterionError`.
5. cada `agent_id` está en `member_ids` → `UnitAgentNotInTeamError` (R3).
6. cada artefacto pertenece a una sola unidad → `DuplicateArtifactOwnerError` (R5).
7. dependencias conocidas y sin autorreferencia → `UnknownDependencyError` (R9).
8. dependencias sin ciclos → `CyclicDependencyError` (R10).
9. cada interfaz referencia unidades existentes → `UnknownInterfaceUnitError` (R11).

El contrato **nace cerrado**: los estados iniciales los pone `CreateContract`
(`ArtifactStatus(FREE_STATUS)`, `UnitStatus(PENDING_UNIT_STATUS)`), no el agregado.

`reserve_artifact(unit_id, path)` — decisión pura, sin IO:

```python
unit = self.find_unit(unit_id)
if unit is None:
    raise UnitNotFoundError(unit_id)                     # 404
artifact = unit.artifact(path)
if artifact is None:
    raise ArtifactNotOwnedError(unit_id, path)           # 409  ← R14: la propiedad se aplica
if artifact.status.value == RESERVED_STATUS:
    raise ArtifactAlreadyReservedError(path)             # 409  ← R15
if artifact.status.value == DELIVERED_STATUS:
    raise ArtifactAlreadyDeliveredError(path)            # 409
unit.artifacts[index] = artifact.reserve()
return unit.artifacts[index]
```

`assert_can_write(unit_id, path)` es el **mismo** primer tramo, sin tocar estado: es el gancho
puro que la feature #5 usará antes de escribir un fichero (R17).

`deliver_unit(unit_id)` — devuelve la línea de handoff y la añade al registro:

```python
unit = self.find_unit(unit_id)
if unit is None:
    raise UnitNotFoundError(unit_id)                     # 404
if unit.status.value == DELIVERED_UNIT_STATUS:
    raise UnitAlreadyDeliveredError(unit_id)             # 409  ← R22
if any(artifact.status.value != RESERVED_STATUS for artifact in unit.artifacts):
    raise UnitNotReservedError(unit_id)                  # 422  ← R21
unit.artifacts = [artifact.deliver() for artifact in unit.artifacts]
unit.status = UnitStatus(DELIVERED_UNIT_STATUS)
line = f"{unit.id} entregada por {unit.agent_id}: {', '.join(unit.artifact_paths())}"
self.handoff_log.append(line)
return line
```

Formato de la línea (fijo, para que el test lo fije sin ambigüedad):
`"u1 entregada por a1: src/auth/domain/entities.py, tests/auth/test_user.py"`.

### 3.4 Servicios puros — `domain/services/contract_rules.py`

Funciones **puras** (sin IO, sin logger, síncronas), como `teams/domain/services/`:

```python
def assert_unique_artifact_owners(units: list[Unit]) -> None: ...   # DuplicateArtifactOwnerError
def assert_known_dependencies(units: list[Unit]) -> None: ...       # UnknownDependencyError
def assert_acyclic_dependencies(units: list[Unit]) -> None: ...     # CyclicDependencyError (DFS con tres colores)
```

El ciclo se detecta **al crear**, no al ejecutar: §4.3 pide «el orden de dependencias» en el
contrato, y un contrato con ciclo no tiene orden. La detección es determinista, pura y de coste
despreciable; dejarla a la feature #5 obligaría a que el runner descubriera un defecto del contrato.

### 3.5 Excepciones

Todas heredan de las bases del shared kernel (`docs/conventions.md` §«Manejo de errores»):

```python
# domain/exceptions/contract.py
class ContractNotFoundError(EntityNotFoundError): ...        # 404
class UnitNotFoundError(EntityNotFoundError): ...            # 404
class EmptyContractError(ValidationError): ...               # 422
class DuplicateUnitError(ValidationError): ...               # 422
class EmptyCriterionError(ValidationError): ...              # 422
class EmptyArtifactPathError(ValidationError): ...           # 422
class UnitAgentNotInTeamError(ValidationError): ...          # 422
class DuplicateArtifactOwnerError(ValidationError): ...      # 422
class UnknownDependencyError(ValidationError): ...           # 422
class CyclicDependencyError(ValidationError): ...            # 422
class UnknownInterfaceUnitError(ValidationError): ...        # 422
class UnitNotReservedError(InvalidStateError): ...           # 422
class ArtifactNotOwnedError(DomainException): ...            # 409
class ArtifactAlreadyReservedError(DomainException): ...     # 409
class ArtifactAlreadyDeliveredError(DomainException): ...    # 409
class UnitAlreadyDeliveredError(DomainException): ...        # 409
class TaskNotComposedError(DomainException): ...             # 409
```

Se **reutiliza** `coetus.tasks.domain.exceptions.task.TaskNotFoundError` (404) y
`coetus.shared.domain.exceptions.ValidationError`: es vocabulario de dominio compartido,
explícitamente permitido por `docs/architecture.md` §«Vocabulario de dominio compartido».
No se añade ninguna excepción al shared kernel.

| Excepción | HTTP | Manejador |
|---|---|---|
| `TaskNotFoundError` (tasks) | 404 | ya registrado por `tasks` |
| `ContractNotFoundError`, `UnitNotFoundError` | 404 | `execution` |
| `ValidationError` y subclases propias | 422 | `execution` |
| `UnitNotReservedError` | 422 | `execution` |
| `ArtifactNotOwnedError`, `ArtifactAlreadyReservedError`, `ArtifactAlreadyDeliveredError`, `UnitAlreadyDeliveredError`, `TaskNotComposedError` | 409 | `execution` |

### 3.6 Eventos de dominio

```python
# domain/events/artifact_reserved.py
ARTIFACT_RESERVED = "ArtifactReserved"
@dataclass(frozen=True)
class ArtifactReserved(DomainEvent):
    @classmethod
    def for_artifact(cls, contract_id: str, unit_id: str, path: str) -> "ArtifactReserved": ...

# domain/events/unit_delivered.py
UNIT_DELIVERED = "UnitDelivered"
@dataclass(frozen=True)
class UnitDelivered(DomainEvent):
    @classmethod
    def for_unit(cls, contract_id: str, unit_id: str, agent_id: str,
                 paths: list[str], handoff_line: str) -> "UnitDelivered": ...
```

`CreateContract` **no** publica evento: el catálogo de `execution` en `docs/architecture.md` es
una lista cerrada y no incluye `ContractCreated`; añadirlo obligaría a editar `docs/`, que queda
fuera del alcance del spec.

## 4. Aplicación

### 4.1 Puertos

```python
# application/interfaces/contract_repository.py
class ContractRepository(ABC):
    @abstractmethod
    async def save(self, contract: Contract) -> None: ...
    @abstractmethod
    async def find_by_id(self, contract_id: str) -> Contract | None: ...
    @abstractmethod
    async def find_unit(self, contract_id: str, unit_id: str) -> Unit | None: ...
    @abstractmethod
    async def reserve_artifact(self, contract_id: str, unit_id: str, path: str) -> bool: ...
    @abstractmethod
    async def deliver_unit(self, contract_id: str, unit_id: str, handoff_line: str) -> bool: ...
    @abstractmethod
    async def list_units(self, contract_id: str, limit: int, offset: int) -> list[Unit]: ...
    @abstractmethod
    async def count_units(self, contract_id: str) -> int: ...

# application/interfaces/task_reader.py   (puerto local cross-module, patrón de teams)
class TaskReader(ABC):
    @abstractmethod
    async def find_task(self, task_id: str) -> Task | None: ...

# application/interfaces/team_reader.py
class TeamReader(ABC):
    @abstractmethod
    async def find_team_for_task(self, task_id: str) -> Team | None: ...
```

`reserve_artifact` y `deliver_unit` devuelven `bool`: **`False` significa «otro se adelantó»**.
La lectura del agregado decide en el dominio; la escritura es un `UPDATE` guardado que aplica la
transición de forma atómica (R16). Así el registro no puede quedar a medias y dos unidades de la
misma tarea no se pisan al reservar en paralelo (principio 5 de `architecture.md`: atomicidad).

### 4.2 DTOs de entrada y salida

```python
# application/dtos/unit_draft.py — lo que el orquestador declara
@dataclass(frozen=True)
class UnitDraft:
    id: str
    title: str
    agent_id: str
    artifacts: list[str]
    depends_on: list[str]
    criterion: str

@dataclass(frozen=True)
class InterfaceDraft:
    signature: str
    produces: str
    consumes: str

# application/dtos/contract_result.py — lo que sale
@dataclass(frozen=True)
class ArtifactResult:
    path: str
    unit_id: str
    status: str

@dataclass(frozen=True)
class UnitResult:
    id: str
    title: str
    agent_id: str
    artifacts: list[ArtifactResult]
    depends_on: list[str]
    criterion: str
    status: str

@dataclass(frozen=True)
class InterfaceResult:
    signature: str
    produces: str
    consumes: str

@dataclass(frozen=True)
class ContractResult:
    contract_id: str
    task_id: str
    team_id: str
    member_ids: list[str]
    units: list[UnitResult]
    interfaces: list[InterfaceResult]
    handoff: list[str]
    created_at: datetime

@dataclass(frozen=True)
class UnitListResult:
    items: list[UnitResult]
    total: int
    page: int
    per_page: int
```

`ArtifactResult` / `UnitResult` llevan `from_artifact` / `from_entity`; `ContractResult` lleva
`from_entity`.

### 4.3 Commands

```python
# commands/create_contract.py
class CreateContract:
    def __init__(
        self,
        task_reader: TaskReader | None = None,
        team_reader: TeamReader | None = None,
        contract_repository: ContractRepository | None = None,
        event_bus: EventBus | None = None,
    ) -> None: ...

    async def execute(
        self,
        task_id: str,
        units: list[UnitDraft],
        interfaces: list[InterfaceDraft],
    ) -> ContractResult: ...
```

1. `task = await task_reader.find_task(task_id)`; si es `None` → `TaskNotFoundError` (R7).
2. `team = await team_reader.find_team_for_task(task_id)`; si es `None` → `TaskNotComposedError` (R8).
3. Construye el `Contract` (`id=str(uuid4())`, `team_id=team.id`, `member_ids=list(team.member_ids)`,
   unidades con artefactos en `libre` y estado `pendiente`, `handoff_log=[]`, `now` UTC) y
   `await contract_repository.save(contract)`.
4. Devuelve `ContractResult.from_entity(contract)`.

```python
# commands/reserve_artifact.py
class ReserveArtifact:
    def __init__(self, contract_repository=None, event_bus=None) -> None: ...
    async def execute(self, contract_id: str, unit_id: str, artifact_path: str) -> ArtifactResult: ...
```

1. `contract = await repo.find_by_id(contract_id)`; `None` → `ContractNotFoundError` (R25).
2. `artifact = contract.reserve_artifact(unit_id, artifact_path)` — la decisión es **pura**.
3. `ok = await repo.reserve_artifact(contract_id, unit_id, artifact_path)`; `False` →
   `ArtifactAlreadyReservedError` (R16).
4. Publica `ArtifactReserved` y devuelve `ArtifactResult.from_artifact(artifact)`.

```python
# commands/deliver_unit.py
class DeliverUnit:
    def __init__(self, contract_repository=None, event_bus=None) -> None: ...
    async def execute(self, contract_id: str, unit_id: str) -> UnitResult: ...
```

1. `contract = await repo.find_by_id(contract_id)`; `None` → `ContractNotFoundError`.
2. `line = contract.deliver_unit(unit_id)` — cambia estados y devuelve la línea (R18, R19).
3. `ok = await repo.deliver_unit(contract_id, unit_id, line)`; `False` → `UnitNotReservedError` (R16).
4. Publica `UnitDelivered` y devuelve `UnitResult` con estado `entregada`.

`DeliverUnit` **no** tiene ningún puerto de mensajería: no hay forma de «avisar a B» (R20). Lo que
B necesita está en el contrato, que B ya lee.

### 4.4 Queries

```python
class GetContract:
    def __init__(self, contract_repository=None) -> None: ...
    async def execute(self, contract_id: str) -> ContractResult: ...   # ContractNotFoundError

class ListUnits:
    def __init__(self, contract_repository=None) -> None: ...
    async def execute(self, contract_id: str, page: int = 1, per_page: int = 20) -> UnitListResult: ...
```

`ListUnits` comprueba primero que el contrato existe (404) y luego `count_units` + `list_units`
(orden de declaración, por `position`). Son de solo lectura: no mutan estado ni publican eventos.

## 5. Infraestructura

### 5.1 Persistencia — tres tablas

| Tabla | Columnas | Por qué |
|---|---|---|
| `contracts` | `id` PK, `task_id` (índice), `team_id`, `member_ids` JSON, `interfaces` JSON, `handoff_log` JSON, `created_at`, `updated_at` | Lo declarativo y lo que solo escribe el orquestador |
| `contract_units` | `id` PK, `contract_id` (índice), `unit_id`, `title`, `agent_id`, `depends_on` JSON, `criterion`, `status`, `position`; `UNIQUE (contract_id, unit_id)` | Una fila por unidad, con su estado mutable y su orden de declaración |
| `contract_artifacts` | `id` PK, `contract_id` (índice), `unit_id`, `path`, `status`; `UNIQUE (contract_id, path)` | El artefacto es la unidad de propiedad: **un dueño y solo uno lo aplica el esquema** |

`UNIQUE (contract_id, path)` convierte «un artefacto, un dueño» en una garantía de la base de datos,
no solo una validación de código: aunque el dominio fallara, dos unidades no pueden poseer el mismo
artefacto.

### 5.2 Repositorio

```python
class SQLAlchemyContractRepository(ContractRepository):
    def __init__(self, session: AsyncSession) -> None: ...

    async def save(self, contract: Contract) -> None: ...        # INSERT de contrato + unidades + artefactos
    async def find_by_id(self, contract_id: str) -> Contract | None: ...   # agregado completo
    async def find_unit(self, contract_id: str, unit_id: str) -> Unit | None: ...

    async def reserve_artifact(self, contract_id: str, unit_id: str, path: str) -> bool:
        # UPDATE contract_artifacts SET status='reservado'
        #   WHERE contract_id=:c AND unit_id=:u AND path=:p AND status='libre'
        # devuelve rowcount == 1

    async def deliver_unit(self, contract_id: str, unit_id: str, handoff_line: str) -> bool:
        # 1) ¿están todos los artefactos de la unidad en 'reservado'? (SELECT ... FOR UPDATE / COUNT)
        # 2) UPDATE contract_artifacts SET status='entregado' WHERE contract_id AND unit_id
        # 3) UPDATE contract_units  SET status='entregada'  WHERE contract_id AND unit_id
        # 4) UPDATE contracts SET handoff_log = handoff_log || :line, updated_at = :now
        # devuelve False si algún artefacto no estaba reservado o la unidad ya estaba entregada
```

`save` y `deliver_unit` son transaccionales (la sesión de la petición hace `commit` al terminar,
como en `tasks`/`teams`). Las escrituras son **por unidad** (no del agregado entero): dos unidades
del mismo contrato reservan en paralelo sin pisarse.

`model_to_entity` reconstruye `Contract` con sus unidades y artefactos (un `SELECT` por tabla,
ordenado por `position` y por `path`).

### 5.3 Adaptadores cross-module

```python
# infrastructure/adapters/task_read_adapter.py
class TaskReadAdapter(TaskReader):
    def __init__(self, session: AsyncSession) -> None:
        self._repo = SQLAlchemyTaskRepository(session)
    async def find_task(self, task_id: str) -> Task | None: ...

# infrastructure/adapters/team_read_adapter.py
class TeamReadAdapter(TeamReader):
    def __init__(self, session: AsyncSession) -> None:
        self._repo = SQLAlchemyTeamRepository(session)
    async def find_team_for_task(self, task_id: str) -> Team | None:
        teams = await self._repo.list_by_task(task_id)
        return teams[-1] if teams else None      # el equipo más reciente (orden created_at, id)
```

Mismo patrón que `teams/infrastructure/adapters/`: el módulo consumidor solo conoce **su** puerto;
la implementación concreta se cablea en `main.py`.

## 6. Presentación

### 6.1 Rutas (`/api/v1/contracts`)

| Método | Ruta | Caso de uso | Éxito | Errores |
|---|---|---|---|---|
| `POST` | `/api/v1/contracts` | `CreateContract` | 201 + `ContractResponse` | 404, 409, 422 |
| `GET` | `/api/v1/contracts/{contract_id}` | `GetContract` | 200 + `ContractResponse` | 404 |
| `GET` | `/api/v1/contracts/{contract_id}/units` | `ListUnits` | 200 + `UnitListResponse` | 404 |
| `POST` | `/api/v1/contracts/{contract_id}/units/{unit_id}/artifacts` | `ReserveArtifact` | 200 + `ArtifactResponse` | 404, 409, 422 |
| `POST` | `/api/v1/contracts/{contract_id}/units/{unit_id}/deliver` | `DeliverUnit` | 200 + `UnitResponse` | 404, 409, 422 |

El router solo expone `GET` y `POST`: no hay `PUT`, `PATCH` ni `DELETE`, así que no existe endpoint
que reescriba unidades o interfaces (R23, R24).

### 6.2 Schemas

```python
class UnitRequest(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    title: str = Field(..., min_length=1, max_length=255)
    agent_id: str = Field(..., min_length=1, max_length=36)
    artifacts: list[str] = Field(..., min_length=1)
    depends_on: list[str] = Field(default_factory=list)
    criterion: str = Field(..., min_length=1)

class InterfaceRequest(BaseModel):
    signature: str = Field(..., min_length=1, max_length=255)
    produces: str = Field(..., min_length=1, max_length=64)
    consumes: str = Field(..., min_length=1, max_length=64)

class CreateContractRequest(BaseModel):
    task_id: str = Field(..., min_length=1, max_length=36)
    units: list[UnitRequest] = Field(..., min_length=1)
    interfaces: list[InterfaceRequest] = Field(default_factory=list)

class ReserveArtifactRequest(BaseModel):
    path: str = Field(..., min_length=1, max_length=512)
```

Respuestas: `ArtifactResponse(path, unit_id, status)`, `UnitResponse(id, title, agent_id, artifacts,
depends_on, criterion, status)`, `InterfaceResponse(signature, produces, consumes)`,
`ContractResponse(contract_id, task_id, team_id, member_ids, units, interfaces, handoff, created_at)`,
`UnitListResponse(items, total, page, per_page)`. Cada uno con su `from_dto`.

### 6.3 `deps.py` y `main.py`

`deps.py` replica el patrón de `teams`/`tasks`: `get_db_session` (sesión por petición con `commit`),
`get_contract_repository`, `get_create_contract`, `get_get_contract`, `get_list_units`,
`get_reserve_artifact`, `get_deliver_unit`. `main.py` registra
`register_exception_handlers` de `execution` y hace `app.include_router(contracts_router)`.
**No se toca** nada de `agents`, `tasks` ni `teams` (R29).

## 7. Migración Alembic

`alembic/versions/0002_contrato.py`, `revision = "0002_contrato"`, `down_revision = "0001_arranque"`:
crea las tres tablas con sus índices y sus dos `UNIQUE`, y el `downgrade` las elimina en orden
inverso. Sin datos iniciales.

## 8. Trazabilidad con los criterios de aceptación de `feature_list.json`

| Criterio de aceptación | Requirements |
|---|---|
| `POST /api/v1/contracts` crea un contrato para una tarea a partir de su equipo, con unidades, artefactos, dependencias y criterios | R1, R2, R4, R6 |
| Cada artefacto tiene un dueño y solo uno: reservarlo cuando ya está reservado por otro falla | R4, R5, R14, R15 |
| Escribir en un artefacto que no es tuyo se rechaza (la propiedad se aplica, no se pide) | R14, R17 |
| El contrato lo edita solo el orquestador; los agentes solo lo leen | R23, R24 |
| El handoff es un cambio de estado y una línea en el contrato, no un mensaje entre agentes | R18, R19, R20 |
| `GET /api/v1/contracts/{id}` y `GET /api/v1/contracts/{id}/units` devuelven el contrato y sus unidades | R25, R26 |
| Las interfaces se declaran en el contrato; ninguna llamada a modelo participa | R11, R27 |
| El contrato HTTP existente no cambia | R29 |

## 9. Tests (por capa, sin red)

| Fichero | Qué fija |
|---|---|
| `tests/execution/test_domain/test_artifact_status.py` | VO de estado: los tres valores válidos y el rechazo del resto |
| `tests/execution/test_domain/test_contract_creation.py` | Invariantes de creación: dueño único, agente fuera del equipo, dependencia desconocida, autorreferencia, ciclo, interfaz a unidad inexistente, criterio vacío, unidades duplicadas |
| `tests/execution/test_domain/test_contract_registry.py` | Transiciones: reservar lo propio, rechazar lo ajeno, rechazar lo ya reservado, entregar, entregar sin reservar, entregar dos veces, línea de handoff, `assert_can_write`, estructura intacta tras las transiciones |
| `tests/execution/test_domain/test_contract_rules.py` | Reglas puras y su pureza (`inspect.iscoroutinefunction` es `False`; sin imports de `sqlalchemy`, `httpx`, `structlog`, `logging`) |
| `tests/execution/test_use_cases/test_create_contract.py` | Composición del contrato con fakes; tarea inexistente; tarea sin equipo; persistencia; sin clasificador |
| `tests/execution/test_use_cases/test_reserve_artifact.py` | Reserva, eventos, contrato inexistente, artefacto ajeno, artefacto ya reservado, carrera (`repo` devuelve `False`) |
| `tests/execution/test_use_cases/test_deliver_unit.py` | Entrega, estados finales, línea de handoff, evento, unidad sin reservar, unidad ya entregada |
| `tests/execution/test_use_cases/test_get_contract.py` | Lectura del contrato y 404 |
| `tests/execution/test_use_cases/test_list_units.py` | Lista en orden de declaración, total y página |
| `tests/execution/test_infrastructure/test_contract_repository.py` | SQLite in-memory: alta y lectura del agregado, `reserve_artifact` guardado (segunda vez `False`), `deliver_unit` guardado, `UNIQUE (contract_id, path)` |
| `tests/execution/test_presentation/test_contracts_routes.py` | Los cinco endpoints con fakes: 201/200/404/409/422, y el router solo con `GET` y `POST` |
| `tests/layout/test_http_contract.py` | Rutas y métodos del contrato HTTP existente, congelados (R29) |
| `tests/layout/test_layer_dependencies.py` | Ya cubre `execution` en `MODULES`: dominio sin frameworks, sin logging, sin capas externas (R30) |

`tests/conftest.py` añade el import de `ContractModel`, `ContractUnitModel` y `ContractArtifactModel`
para que la fixture `db_session` cree sus tablas.

## 10. Alternativas descartadas

1. **Guardar el contrato entero en una sola fila con `units` en JSON.** Descartada: los agentes
   reservan y entregan **en paralelo**, y un read-modify-write del agregado completo perdería la
   reserva de otra unidad (rompe el principio 5 de `architecture.md` y el propio «la propiedad se
   aplica»). Con `contract_artifacts` el `UPDATE` es por fila y el `UNIQUE (contract_id, path)`
   aplica «un dueño y solo uno» **en el esquema**, no solo en el código.
2. **Recomponer el equipo dentro de `CreateContract`** en vez de leer el equipo ya compuesto.
   Descartada: el equipo ya está compuesto, persistido y **explicado** por la feature #1; recomponerlo
   aquí podría dar un contrato distinto del que se le enseñó al humano, y duplicaría el motor de
   composición dentro de `execution`.
3. **Registro global de artefactos (entre contratos), no por contrato.** Descartada: el flujo es un
   contrato por tarea y no hay ejecución todavía; un registro global exigiría bloqueo entre contratos
   y un invariante nuevo («dos contratos de la misma tarea») sin ningún consumidor. `UNIQUE
   (contract_id, path)` cubre el caso real de esta feature.
4. **Propiedad como recomendación** (dejar escribir y avisar). Descartada por §7.5: «no es un “por
   favor, no lo toques”: es un permiso». La comprobación vive en el dominio y **rechaza**.
5. **Publicar `ContractCreated` al crear el contrato.** Descartada: el catálogo de eventos de
   `execution` en `docs/architecture.md` es una lista cerrada y no lo incluye; añadirlo obligaría a
   editar `docs/`, fuera del alcance de un spec.
6. **Dejar la detección de ciclos a la feature #5** (rectificación). Descartada: §4.3 pide «orden de
   dependencias» en el contrato, y un ciclo es un defecto del contrato, no de la ejecución; detectarlo
   al crear cuesta un DFS y evita que el runner arranque un plan imposible.
7. **`Contract` `frozen=True` con transiciones que devuelven una instancia nueva.** Descartada:
   `docs/conventions.md` fija entidades `@dataclass` que mutan por métodos, y el agregado conserva su
   identidad entre transiciones. La inmutabilidad se aplica donde importa: `Artifact` es `frozen=True`.

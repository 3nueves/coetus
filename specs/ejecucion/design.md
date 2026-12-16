# Design — Feature #5 `ejecucion`

> Módulo `execution/` (**ya existe** desde la feature #4: contrato, artefactos y propiedad). Esta
> feature le añade la **ejecución**: dos puertos nuevos (`AgentRunner`, `CriterionVerifier`), sus
> adaptadores, la entidad `Execution`, la tarea de fondo `RunExecution` y dos endpoints.
> El diseño viene **cerrado** en `docs/proyecto-coetus.md` §4, §7 y §8.2 y en el apartado `execution`
> de `docs/architecture.md`; este documento lo baja a firmas, ficheros y excepciones.
> El **contrato HTTP existente no cambia** (R43) y la ejecución **no toca la estructura del
> contrato** (R36).

## 1. Lo que ya estaba decidido (y este spec respeta)

| Decisión (documento) | Consecuencia en el código |
|---|---|
| «Todo el arranque es un programa; **el LLM entra solo a escribir el código**» (§4.1) | El único uso del modelo en toda la feature es `LlmAgentRunner`: **una** llamada por unidad, con la salida en JSON (R12) |
| «Escribir el código: **sí**, único gasto irreducible» (§4.2) | `AgentRunner` es un puerto; el runner no sabe de arquetipos ni de composición, solo de la unidad |
| «Cada agente recibe **su unidad + el contrato + las interfaces que toca**. No el repo entero, no lo que dicen los otros» (§7.3) | `AgentContext` es un VO **cerrado**: unidad, sus artefactos y las interfaces que toca (R13, R14) |
| «El contexto viaja por el contrato, **no por conversación**» (§7.3) y «**cero diálogo** entre agentes» (§3.4) | No hay ningún puerto de mensajería; `AgentRunner` no recibe nada de las otras unidades (R37) |
| «La propiedad se **aplica**, no se pide» (§7.5) | `Contract.reserve_artifact` (#4) decide; `AgentContext.assert_can_write` decide antes de escribir (R15, R16) |
| «El handoff: cambio de estado + una línea en el contrato, no un mensaje» (§7.7) | La entrega reutiliza `DeliverUnit` (#4): estados + línea de handoff + `UnitDelivered` |
| «El `criterio` se escribe como algo **ejecutable**: un comando que sale 0 o no. **No es la opinión de un agente**» (§8.2) | `CriterionVerifier` ejecuta el comando y decide por el código de salida (R19, R20) |
| «Detectar es **programático**» (§8.2) y «fallos verificables» (§8.1) | El resultado por unidad es un `UnitOutcome` con estado, motivo y log; nada se decide por opinión |
| «**Dependencia bloqueada**: B no puede seguir hasta que A entregue» (§8.1) | Una unidad con una dependencia no entregada se marca `fallida` sin pedírsela al agente (R26) |
| «Se repara **por unidad**, nunca por proyecto» (§8.4) y presupuesto de 2 reintentos (§8.5) | **Fuera de alcance**: aquí no hay reintentos; la unidad falla y se registra. La reparación es la feature #6 |
| «Las background tasks se ejecutan fuera del request HTTP… reciben un `commit_fn` inyectado» (`architecture.md`) | `RunExecution` vive en `application/tasks/`, recibe `commit_fn` y confirma **por unidad** (R30) |
| Catálogo de eventos de `execution` (`architecture.md`): `ArtifactReserved`, `UnitDelivered`, `CriterionFailed`, `UnitRepaired`, `ExecutionFinished` | Se publican `UnitDelivered` (vía #4), `CriterionFailed` y `ExecutionFinished`. `UnitRepaired` es de la #6. **No** se añade `ExecutionLaunched`: el catálogo es una lista cerrada |

### Dos decisiones derivadas (no inventadas) que conviene fijar

1. **El plan se fija al lanzar.** §4.3 pide «el **orden de dependencias**» en el reparto y §8.4 dice
   que la reparación es por unidad, no por proyecto. Para saber si una ejecución terminó **completa**
   sin volver a leer el contrato al cerrar, la ejecución guarda su **plan** (los ids de sus unidades
   en orden de dependencias, R4). Es un dato de la ejecución, no una copia del contrato.
2. **Una unidad ya entregada no se repite** (R18). No es una regla nueva: la #4 ya prohíbe entregar
   dos veces (`UnitAlreadyDeliveredError`) y reservar lo entregado (`ArtifactAlreadyDeliveredError`).
   Si una ejecución se relanza sobre un contrato parcialmente entregado, volver a reservar sería un
   error garantizado. Se registra como entregada y se sigue.

### El workspace: nombre relativo, no ruta absoluta

El cuerpo de `POST /api/v1/executions` lleva un **nombre de workspace relativo** (p. ej.
`"demo-calculadora"`), no una ruta absoluta. Los dos adaptadores comparten la raíz configurada
(`EXECUTION_WORKSPACE_ROOT`) y resuelven `raíz / workspace`; crean el directorio si no existe. El
dominio valida el nombre de forma **pura** (`WorkspacePath`: no vacío, no absoluto, sin salir de la
raíz) y cada ruta de fichero se comprueba de nuevo antes de escribir (`resolve_artifact_path`), así
que un agente no puede escribir fuera del workspace aunque el contrato declare una ruta con `..`.
Ver §11 (alternativa descartada).

## 2. Alcance — ficheros

| Fichero | Acción |
|---|---|
| `src/coetus/execution/domain/value_objects/execution_status.py` | nuevo — `ExecutionStatus` + constantes |
| `src/coetus/execution/domain/value_objects/outcome_status.py` | nuevo — `OutcomeStatus` + constantes |
| `src/coetus/execution/domain/value_objects/workspace_path.py` | nuevo — `WorkspacePath` |
| `src/coetus/execution/domain/value_objects/agent_context.py` | nuevo — `AgentContext` (el contexto cerrado del agente) |
| `src/coetus/execution/domain/entities/unit_outcome.py` | nuevo — `UnitOutcome` (VO con estado, motivo y log) |
| `src/coetus/execution/domain/entities/execution.py` | nuevo — `Execution` (raíz del agregado) |
| `src/coetus/execution/domain/services/dependency_order.py` | nuevo — `order_units` (puro) |
| `src/coetus/execution/domain/services/agent_context_builder.py` | nuevo — `build_agent_context` (puro) |
| `src/coetus/execution/domain/services/workspace_paths.py` | nuevo — `resolve_artifact_path` (puro) |
| `src/coetus/execution/domain/exceptions/execution.py` | nuevo — excepciones de dominio |
| `src/coetus/execution/domain/events/criterion_failed.py` | nuevo — `CriterionFailed` |
| `src/coetus/execution/domain/events/execution_finished.py` | nuevo — `ExecutionFinished` |
| `src/coetus/execution/application/interfaces/agent_runner.py` | nuevo — puerto `AgentRunner` |
| `src/coetus/execution/application/interfaces/criterion_verifier.py` | nuevo — puerto `CriterionVerifier` |
| `src/coetus/execution/application/interfaces/execution_repository.py` | nuevo — puerto `ExecutionRepository` |
| `src/coetus/execution/application/exceptions.py` | nuevo — `UseCaseException`, `AgentRunError` |
| `src/coetus/execution/application/dtos/agent_run_dto.py` | nuevo — `AgentRunDTO` |
| `src/coetus/execution/application/dtos/criterion_result_dto.py` | nuevo — `CriterionResultDTO` |
| `src/coetus/execution/application/dtos/execution_dto.py` | nuevo — `ExecutionDTO`, `UnitOutcomeDTO` |
| `src/coetus/execution/application/commands/launch_execution.py` | nuevo — `LaunchExecution` |
| `src/coetus/execution/application/queries/get_execution.py` | nuevo — `GetExecution` |
| `src/coetus/execution/application/tasks/run_execution.py` | nuevo — `RunExecution` (tarea de fondo) |
| `src/coetus/execution/infrastructure/persistence/models.py` | **modificar** — añadir `ExecutionModel` y `ExecutionOutcomeModel` |
| `src/coetus/execution/infrastructure/repositories/execution_repository.py` | nuevo — `SQLAlchemyExecutionRepository` |
| `src/coetus/execution/infrastructure/adapters/llm_agent_runner.py` | nuevo — `LlmAgentRunner` (el único que usa red en esta feature) |
| `src/coetus/execution/infrastructure/adapters/shell_criterion_verifier.py` | nuevo — `ShellCriterionVerifier` (el único que lanza procesos) |
| `src/coetus/execution/infrastructure/presentation/routes_executions.py` | nuevo — `router` con prefijo `/api/v1/executions` |
| `src/coetus/execution/infrastructure/presentation/schemas.py` | **modificar** — añadir los schemas de ejecución |
| `src/coetus/execution/infrastructure/presentation/deps.py` | **modificar** — añadir los factories de ejecución |
| `src/coetus/execution/infrastructure/presentation/exception_handlers.py` | **modificar** — mapear las excepciones nuevas |
| `src/coetus/main.py` | **modificar** — cablear los dos adaptadores, el cierre de la tarea de fondo y el router nuevo |
| `src/coetus/config/settings.py` | **modificar** — `execution_workspace_root`, `execution_criterion_timeout_seconds` |
| `.env.example` | **modificar** — las dos variables nuevas |
| `.gitignore` | **modificar** — ignorar `.workspace/` |
| `alembic/versions/0003_ejecucion.py` | nuevo — `down_revision = "0002_contrato"` |
| `tests/conftest.py` | **modificar** — importar los dos modelos nuevos |
| `tests/layout/test_execution_scope.py` | **modificar** — estrechar los dos tests de red/proceso al dominio y la aplicación, y ampliar la lista de comandos (ver §12) |
| `tests/layout/test_http_contract.py` | **modificar** — añadir el par de `executions` al conjunto congelado |
| `tests/execution/**` | tests nuevos por capa (§10) |
| `openapi.yaml` | regenerar — `python scripts/export_openapi.py` (CHECKPOINT C24) |

No se toca `src/coetus/agents/`, `src/coetus/tasks/`, `src/coetus/teams/` ni `docs/`.

## 3. Dominio

### 3.1 Value objects

```python
# value_objects/execution_status.py
PENDING_EXECUTION_STATUS = "pendiente"
RUNNING_EXECUTION_STATUS = "en_curso"
COMPLETED_EXECUTION_STATUS = "completada"
FAILED_EXECUTION_STATUS = "fallida"
VALID_EXECUTION_STATUSES = frozenset({
    PENDING_EXECUTION_STATUS, RUNNING_EXECUTION_STATUS,
    COMPLETED_EXECUTION_STATUS, FAILED_EXECUTION_STATUS,
})

@dataclass(frozen=True)
class ExecutionStatus:
    value: str
    def __post_init__(self) -> None: ...   # ValidationError fuera del catálogo

# value_objects/outcome_status.py
DELIVERED_OUTCOME_STATUS = "entregada"
FAILED_OUTCOME_STATUS = "fallida"
VALID_OUTCOME_STATUSES = frozenset({DELIVERED_OUTCOME_STATUS, FAILED_OUTCOME_STATUS})

@dataclass(frozen=True)
class OutcomeStatus:
    value: str
    def __post_init__(self) -> None: ...   # ValidationError fuera del catálogo

# value_objects/workspace_path.py
@dataclass(frozen=True)
class WorkspacePath:
    """Nombre relativo del workspace dentro de la raíz configurada."""
    value: str
    def __post_init__(self) -> None: ...   # InvalidWorkspacePathError (vacío, absoluto o con escape)

# value_objects/agent_context.py — TODO lo que el agente sabe de la ejecución
@dataclass(frozen=True)
class AgentContext:
    unit_id: str
    title: str
    agent_id: str
    artifacts: list[str]
    criterion: str
    interfaces: list[InterfaceDeclaration]     # solo las que esta unidad produce o consume
    def __post_init__(self) -> None: ...       # ValidationError si falta unidad, agente, artefactos o criterio
    def assert_can_write(self, path: str) -> None: ...   # ArtifactNotOwnedError si `path` no es suyo (R16)
```

`WorkspacePath.__post_init__` usa `posixpath` (stdlib, sin IO): rechaza el valor vacío, el absoluto
(`posixpath.isabs`) y todo lo que tras `posixpath.normpath` sea `"."` o empiece por `"../"`.

`AgentContext` es la frontera de la información: **no** tiene campo para las otras unidades ni para
el contrato. Que el runner no pueda pasarlas no es una convención: es el tipo (R14). Su
`assert_can_write` es la comprobación pura de escritura del lado del agente; la del lado del contrato
(`Contract.assert_can_write`, #4) sigue siendo la del registro.

### 3.2 `UnitOutcome` — el resultado por unidad

```python
# entities/unit_outcome.py
CRITERION_FAILED_REASON = "el criterio de la unidad falló"
DEPENDENCY_BLOCKED_REASON = "la dependencia no se entregó"
ARTIFACT_UNAVAILABLE_REASON = "el artefacto ya no estaba libre"
AGENT_FAILED_REASON = "el agente no completó la unidad"
CRITERION_TIMEOUT_LOG = "el criterio agotó el tiempo límite"

@dataclass(frozen=True)
class UnitOutcome:
    unit_id: str
    status: OutcomeStatus
    reason: str | None
    criterion_log: str
    def __post_init__(self) -> None: ...    # EmptyOutcomeUnitError si unit_id vacío;
                                            # EmptyFailureReasonError si fallida y motivo vacío (R29);
                                            # ValidationError si entregada y con motivo
    @classmethod
    def delivered(cls, unit_id: str, criterion_log: str = "") -> "UnitOutcome": ...
    @classmethod
    def failed(cls, unit_id: str, reason: str, criterion_log: str = "") -> "UnitOutcome": ...
```

Es `frozen=True`: un resultado se publica una vez y no se retoca. El invariante «fallida ⇒ motivo no
vacío» es lo que hace verificable «queda registrada con su motivo» (R29) sin depender de que el
runner se acuerde de rellenarlo.

### 3.3 `Execution` — raíz del agregado

```python
# entities/execution.py
@dataclass
class Execution:
    id: str
    contract_id: str
    workspace: WorkspacePath
    status: ExecutionStatus
    unit_ids: list[str]                 # el PLAN: ids de unidad en orden de dependencias (R4)
    outcomes: list[UnitOutcome]
    created_at: datetime
    updated_at: datetime
    finished_at: datetime | None

    def __post_init__(self) -> None: ...      # ValidationError si contract_id vacío o unit_ids vacío;
                                              # DuplicateUnitError si el plan repite una unidad
    def start(self) -> None: ...              # pendiente → en_curso; ExecutionAlreadyStartedError si no
    def outcome_for(self, unit_id: str) -> UnitOutcome | None: ...
    def record_outcome(self, outcome: UnitOutcome) -> None: ...
    def failed_unit_ids(self) -> set[str]: ...
    def finish(self) -> ExecutionStatus: ...  # en_curso → completada o fallida; sella finished_at
```

`record_outcome`:
1. `ExecutionAlreadyStartedError` si el estado no es `en_curso`.
2. `UnknownUnitError` si el `unit_id` no está en el plan.
3. `DuplicateUnitOutcomeError` si ya hay un resultado para esa unidad (R28).
4. Añade el resultado y actualiza `updated_at`.

`finish` es la regla de cierre (R27), pura y sin IO:

```python
delivered = {o.unit_id for o in self.outcomes if o.status.value == DELIVERED_OUTCOME_STATUS}
status = COMPLETED_EXECUTION_STATUS if delivered == set(self.unit_ids) else FAILED_EXECUTION_STATUS
self.status = ExecutionStatus(status)
self.finished_at = datetime.now(timezone.utc)
return self.status
```

`completed` exige que **todas** las unidades del plan estén entregadas: una unidad que nadie llegó a
procesar deja la ejecución `fallida`, no `completada`.

### 3.4 Servicios puros

```python
# domain/services/dependency_order.py
def order_units(units: list[Unit]) -> list[Unit]:
    """Ordena las unidades en orden de dependencias (Kahn estable por declaración)."""
    # - cada unidad aparece después de sus dependencias (R5)
    # - determinista: entre las unidades listas, la primera declarada (R6)
    # - CyclicDependencyError si queda alguna sin resolver; UnknownDependencyError si una
    #   dependencia no está en la lista (defensa: la #4 ya lo valida al crear)

# domain/services/agent_context_builder.py
def build_agent_context(unit: Unit, interfaces: list[InterfaceDeclaration]) -> AgentContext:
    """Construye el contexto cerrado de una unidad: solo lo suyo y las interfaces que toca."""
    # interfaces = [i for i in interfaces if i.produces == unit.id or i.consumes == unit.id]

# domain/services/workspace_paths.py
def resolve_artifact_path(workspace: str, path: str) -> str:
    """Devuelve la ruta relativa segura de un artefacto dentro del workspace."""
    # InvalidWorkspacePathError si `path` es absoluto o sale del workspace tras normpath (R17)
```

Las tres son **puras**, síncronas y sin IO, como `teams/domain/services/`. `resolve_artifact_path`
hace aritmética de cadenas (`posixpath`): no toca el disco; quien lo toca es el adaptador.

### 3.5 Excepciones

```python
# domain/exceptions/execution.py
class ExecutionNotFoundError(EntityNotFoundError): ...      # 404
class ExecutionAlreadyStartedError(InvalidStateError): ...  # 409
class UnknownUnitError(ValidationError): ...                # 422
class EmptyOutcomeUnitError(ValidationError): ...           # 422
class EmptyFailureReasonError(ValidationError): ...         # 422
class DuplicateUnitOutcomeError(ValidationError): ...       # 422
class InvalidWorkspacePathError(ValidationError): ...       # 422
```

Se **reutilizan** `ContractNotFoundError`, `ArtifactNotOwnedError`, `ArtifactAlreadyReservedError`,
`ArtifactAlreadyDeliveredError`, `UnitAlreadyDeliveredError`, `UnknownDependencyError`,
`CyclicDependencyError` (todas de `execution/domain/exceptions/contract.py`, #4),
`DuplicateUnitError` (#4) y las bases del shared kernel (`EntityNotFoundError`, `ValidationError`,
`InvalidStateError`). No se añade ninguna excepción al shared kernel.

| Excepción | HTTP | Manejador |
|---|---|---|
| `ContractNotFoundError` (#4), `ExecutionNotFoundError` | 404 | ya registrado por `execution` (#4) / `execution` |
| `InvalidWorkspacePathError` y `ValidationError` | 422 | `execution` |
| `ExecutionAlreadyStartedError` | 409 | `execution` |

`AgentRunError` (aplicación) **no** se mapea a HTTP: nace y muere dentro de la tarea de fondo, donde
`RunExecution` la traduce a un `UnitOutcome.failed`.

### 3.6 Eventos de dominio

```python
# domain/events/criterion_failed.py
CRITERION_FAILED = "CriterionFailed"
@dataclass(frozen=True)
class CriterionFailed(DomainEvent):
    @classmethod
    def for_unit(cls, execution_id: str, contract_id: str, unit_id: str,
                 reason: str, criterion_log: str) -> "CriterionFailed": ...

# domain/events/execution_finished.py
EXECUTION_FINISHED = "ExecutionFinished"
@dataclass(frozen=True)
class ExecutionFinished(DomainEvent):
    @classmethod
    def for_execution(cls, execution_id: str, contract_id: str, status: str,
                      delivered: int, failed: int) -> "ExecutionFinished": ...
```

`LaunchExecution` **no** publica evento (el catálogo de `execution` en `docs/architecture.md` es una
lista cerrada y no incluye `ExecutionLaunched`; añadirlo obligaría a editar `docs/`, fuera del
alcance del spec). `UnitDelivered` lo publica el `DeliverUnit` de la #4, que la ejecución reutiliza.

## 4. Aplicación

### 4.1 Puertos

```python
# application/interfaces/agent_runner.py
class AgentRunner(ABC):
    """Escribe los ficheros de una unidad pidiéndoselos al agente (una llamada por unidad)."""
    @abstractmethod
    async def run(self, context: AgentContext, workspace: str) -> AgentRunDTO: ...

# application/interfaces/criterion_verifier.py
class CriterionVerifier(ABC):
    """Ejecuta el criterio de una unidad como comando y dice si pasó."""
    @abstractmethod
    async def verify(self, workspace: str, criterion: str) -> CriterionResultDTO: ...

# application/interfaces/execution_repository.py
class ExecutionRepository(ABC):
    @abstractmethod
    async def save(self, execution: Execution) -> None: ...
    @abstractmethod
    async def find_by_id(self, execution_id: str) -> Execution | None: ...
    @abstractmethod
    async def mark_running(self, execution_id: str, started_at: datetime) -> bool: ...
    @abstractmethod
    async def record_outcome(self, execution_id: str, outcome: UnitOutcome, position: int) -> None: ...
    @abstractmethod
    async def finish(self, execution_id: str, status: str, finished_at: datetime) -> bool: ...
```

`workspace` viaja como **cadena** (el nombre ya validado por `WorkspacePath`), no como ruta absoluta:
la raíz es configuración del adaptador, no del caso de uso.

`mark_running` y `finish` devuelven `bool` con el mismo sentido que en la #4: **`False` significa
«otro se adelantó»** (el `UPDATE` va guardado por el estado previo). `record_outcome` no devuelve
`bool`: la garantía de unicidad la da `UNIQUE (execution_id, unit_id)` en el esquema.

### 4.2 DTOs

```python
# application/dtos/agent_run_dto.py
@dataclass(frozen=True)
class AgentRunDTO:
    written_paths: list[str]      # artefactos realmente escritos, en orden

# application/dtos/criterion_result_dto.py
@dataclass(frozen=True)
class CriterionResultDTO:
    passed: bool
    exit_code: int
    log: str

# application/dtos/execution_dto.py
@dataclass(frozen=True)
class UnitOutcomeDTO:
    unit_id: str
    status: str
    reason: str | None
    criterion_log: str
    @classmethod
    def from_entity(cls, outcome: UnitOutcome) -> "UnitOutcomeDTO": ...

@dataclass(frozen=True)
class ExecutionDTO:
    execution_id: str
    contract_id: str
    workspace: str
    status: str
    unit_ids: list[str]
    outcomes: list[UnitOutcomeDTO]
    created_at: datetime
    finished_at: datetime | None
    @classmethod
    def from_entity(cls, execution: Execution) -> "ExecutionDTO": ...
```

Los DTOs nuevos llevan sufijo `DTO` (`docs/conventions.md` §Nombres y CHECKPOINT C15). La #4 llamó
`Result` a los suyos; esta feature no replica esa desviación.

### 4.3 `LaunchExecution` (command)

```python
# application/commands/launch_execution.py
class LaunchExecution:
    def __init__(
        self,
        contract_repository: ContractRepository | None = None,
        execution_repository: ExecutionRepository | None = None,
    ) -> None: ...

    async def execute(self, contract_id: str, workspace: str) -> ExecutionDTO: ...
```

1. `contract = await contract_repository.find_by_id(contract_id)`; si es `None` →
   `ContractNotFoundError` (R2).
2. `workspace_path = WorkspacePath(workspace)` → `InvalidWorkspacePathError` (R3).
3. `plan = [unit.id for unit in order_units(contract.units)]` — el orden es **puro** (R4, R5, R6).
4. Construye la `Execution` (`id=str(uuid4())`, `status=pendiente`, `outcomes=[]`, `now` UTC) y
   `await execution_repository.save(execution)`.
5. Devuelve `ExecutionDTO.from_entity(execution)`.

El caso de uso **no** lanza la tarea de fondo: solo crea y persiste la ejecución. Quien la encola es
la ruta (§6.3), después de confirmar la transacción.

### 4.4 `GetExecution` (query)

```python
class GetExecution:
    def __init__(self, execution_repository: ExecutionRepository | None = None) -> None: ...
    async def execute(self, execution_id: str) -> ExecutionDTO: ...   # ExecutionNotFoundError (R34)
```

Solo lectura: no muta estado ni publica eventos.

### 4.5 `RunExecution` (task)

```python
# application/tasks/run_execution.py
class RunExecution:
    def __init__(
        self,
        contract_repository: ContractRepository | None = None,
        execution_repository: ExecutionRepository | None = None,
        reserve_artifact: ReserveArtifact | None = None,      # #4
        deliver_unit: DeliverUnit | None = None,              # #4
        agent_runner: AgentRunner | None = None,
        criterion_verifier: CriterionVerifier | None = None,
        event_bus: EventBus | None = None,
        commit_fn: Callable[[], Awaitable[None]] | None = None,
    ) -> None: ...

    async def execute(self, execution_id: str) -> ExecutionDTO: ...
```

Reutiliza los comandos de la #4 (`ReserveArtifact`, `DeliverUnit`) en vez de escribir las
transiciones otra vez: la propiedad y el handoff se aplican en **un solo sitio** y los eventos
`ArtifactReserved` y `UnitDelivered` se publican donde ya se publicaban.

```python
execution = await self._execution_repo.find_by_id(execution_id)      # ExecutionNotFoundError
contract = await self._contract_repo.find_by_id(execution.contract_id)  # ContractNotFoundError
if not await self._execution_repo.mark_running(execution.id, now):   # R9: el UPDATE guardado
    return ExecutionDTO.from_entity(execution)
execution.start()
await self._commit()
try:
    for unit_id in execution.unit_ids:                               # R8: el plan, en orden
        outcome = await self._run_unit(execution, contract, unit_id)  # nunca lanza
        execution.record_outcome(outcome)                            # R28
        await self._execution_repo.record_outcome(execution.id, outcome, position)
        await self._commit()                                         # R30
finally:
    status = execution.finish()                                      # R27
    await self._execution_repo.finish(execution.id, status.value, execution.finished_at)
    await self._commit()
    await self._publish_execution_finished(execution)                # R33
return ExecutionDTO.from_entity(execution)
```

`_run_unit` devuelve **siempre** un `UnitOutcome` y nunca propaga una excepción: así una unidad rota
no tumba la ejecución y todas las unidades del plan acaban con su resultado (R25).

```python
async def _run_unit(self, execution, contract, unit_id) -> UnitOutcome:
    unit = contract.find_unit(unit_id)
    if unit.status.value == DELIVERED_UNIT_STATUS:                   # R18
        return UnitOutcome.delivered(unit_id)
    missing = [d for d in unit.depends_on if d not in delivered_so_far]
    if missing:                                                       # R26
        return UnitOutcome.failed(unit_id, f"{DEPENDENCY_BLOCKED_REASON}: {', '.join(missing)}")
    try:
        for path in unit.artifact_paths():                            # R10
            await self._reserve.execute(contract.id, unit.id, path)
    except DomainException as exc:                                    # R11
        return UnitOutcome.failed(unit_id, f"{ARTIFACT_UNAVAILABLE_REASON}: {exc}")
    try:
        context = build_agent_context(unit, contract.interfaces)      # R13, R14
        await self._agent_runner.run(context, execution.workspace.value)   # R12: una llamada
    except Exception as exc:                                          # R25 (AgentRunError incluida)
        return UnitOutcome.failed(unit_id, f"{AGENT_FAILED_REASON}: {exc}")
    result = await self._criterion_verifier.verify(execution.workspace.value, unit.criterion)  # R19, R20
    if not result.passed:
        await self._publish_criterion_failed(execution, unit, result)  # R32
        return UnitOutcome.failed(unit_id, CRITERION_FAILED_REASON, result.log)   # R22, R23, R24
    try:
        await self._deliver.execute(contract.id, unit.id)              # R21 + UnitDelivered (R31)
    except DomainException as exc:
        return UnitOutcome.failed(unit_id, f"{ARTIFACT_UNAVAILABLE_REASON}: {exc}", result.log)
    return UnitOutcome.delivered(unit_id, result.log)
```

Detalles que fijan el comportamiento sin ambigüedad:

- **El criterio en rojo no entrega** y deja los artefactos en `reservado`: no se llama a
  `DeliverUnit`. La unidad queda `fallida` con el log del comando (R22).
- **`delivered_so_far`** son las unidades entregadas *en esta ejecución* más las que ya estaban
  entregadas en el contrato. Una dependencia que no se entregó bloquea a sus dependientes (R26).
- **Una excepción inesperada dentro del bucle** no se propaga: `_run_unit` la convierte en fallo de
  esa unidad. Solo un fallo del propio `execute` (contrato inexistente, ejecución ya arrancada) aborta
  la tarea, y el `finally` deja la ejecución cerrada.
- **`commit_fn`** se llama tras `mark_running`, tras cada unidad y al cerrar. Es el patrón de
  `architecture.md` §«Background Tasks y commit_fn»: la sesión de la tarea de fondo es propia y hay
  que confirmarla para que el estado avance aunque el proceso muera después.

## 5. Infraestructura

### 5.1 Persistencia — dos tablas más

| Tabla | Columnas | Por qué |
|---|---|---|
| `executions` | `id` PK, `contract_id` (índice), `workspace`, `status`, `unit_ids` JSON, `created_at`, `updated_at`, `finished_at` (nullable) | La ejecución, su estado y **su plan** |
| `execution_outcomes` | `id` PK, `execution_id` (índice), `unit_id`, `status`, `reason` (nullable), `criterion_log` Text, `position`; `UNIQUE (execution_id, unit_id)` | Un resultado por unidad, **garantizado por el esquema** |

`UNIQUE (execution_id, unit_id)` convierte «un resultado por unidad» (R28) en una garantía de la base
de datos, no solo una validación de código: aunque el dominio fallara, no puede haber dos resultados
para la misma unidad.

### 5.2 Repositorio

```python
class SQLAlchemyExecutionRepository(ExecutionRepository):
    def __init__(self, session: AsyncSession) -> None: ...

    async def save(self, execution: Execution) -> None: ...        # INSERT ejecución + resultados
    async def find_by_id(self, execution_id: str) -> Execution | None: ...  # agregado completo
    async def mark_running(self, execution_id: str, started_at: datetime) -> bool:
        # UPDATE executions SET status='en_curso', updated_at=:now
        #   WHERE id=:id AND status='pendiente'      → rowcount == 1
    async def record_outcome(self, execution_id: str, outcome: UnitOutcome, position: int) -> None:
        # INSERT execution_outcomes (el UNIQUE (execution_id, unit_id) es la red)
    async def finish(self, execution_id: str, status: str, finished_at: datetime) -> bool:
        # UPDATE executions SET status=:status, finished_at=:ts, updated_at=:ts
        #   WHERE id=:id AND status='en_curso'       → rowcount == 1
```

`model_to_entity` reconstruye `Execution` con sus resultados ordenados por `position`. Las
transiciones son **guardadas** (por estado previo), como las de la #4: dos procesos que tomen la
misma ejecución no pueden ejecutarla dos veces (R9).

### 5.3 `LlmAgentRunner` — el adaptador del modelo

```python
class LlmAgentRunner(AgentRunner):
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        workspace_root: str,
        timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
        response_format: str = DEFAULT_RESPONSE_FORMAT,
        client: httpx.AsyncClient | None = None,
    ) -> None: ...

    async def run(self, context: AgentContext, workspace: str) -> AgentRunDTO: ...
```

1. **Una** petición `POST {base_url}/chat/completions` (R12), con `temperature=0`, la cabecera
   `Authorization` solo si hay `api_key` (misma regla que el clasificador, #2) y el
   `response_format` configurado (`json_schema` por defecto, con el esquema de ficheros).
2. El prompt de sistema pide **solo** el JSON `{"ficheros": [{"path": ..., "contenido": ...}]}` y
   prohíbe escribir nada fuera de los artefactos de la unidad; el mensaje de usuario lleva el
   `AgentContext` serializado (unidad, artefactos, criterio e interfaces). No hay turnos: una
   petición, una respuesta.
3. Parsea el JSON (con o sin vallas markdown) y **valida todas las rutas antes de escribir ninguna**:
   - `context.assert_can_write(path)` → `ArtifactNotOwnedError` (R16);
   - `resolve_artifact_path(workspace, path)` → `InvalidWorkspacePathError` (R17).
4. Solo entonces crea el directorio (`mkdir(parents=True, exist_ok=True)`) y escribe cada fichero en
   UTF-8. Devuelve `AgentRunDTO(written_paths=[...])`.
5. Cualquier fallo de red, de HTTP o de parseo se traduce a `AgentRunError` (aplicación), nunca a un
   fichero inventado. Mismo criterio que `ClassifierUnavailableError` en la #2.

Validar **todas** las rutas antes de escribir **la primera** es lo que hace verdad R16: si el modelo
devuelve un fichero propio y otro ajeno, no se escribe ninguno de los dos.

El adaptador duplica la lógica mínima de `response_format` y de quitar vallas del clasificador
(≈10 líneas). Se acepta a propósito: `execution` **no** puede importar `tasks/infrastructure/` (regla
C8 de `architecture.md`), y subir ese trozo al shared kernel obligaría a ampliar el kernel, que es
«estable y minimal».

### 5.4 `ShellCriterionVerifier` — el adaptador del shell

```python
class ShellCriterionVerifier(CriterionVerifier):
    def __init__(
        self,
        workspace_root: str,
        timeout_seconds: int = DEFAULT_CRITERION_TIMEOUT_SECONDS,
    ) -> None: ...

    async def verify(self, workspace: str, criterion: str) -> CriterionResultDTO: ...
```

1. `cwd = Path(workspace_root) / workspace` (el `workspace` ya viene validado por `WorkspacePath`).
2. `asyncio.create_subprocess_shell(criterion, cwd=cwd, stdout=PIPE, stderr=PIPE)` — **el único sitio
   de todo el repositorio que lanza procesos**.
3. `asyncio.wait_for(proc.communicate(), timeout)`; si expira, mata el proceso y devuelve
   `CriterionResultDTO(passed=False, exit_code=-1, log=CRITERION_TIMEOUT_LOG)` (R24).
4. `passed = returncode == 0` (R20); `log = stdout + stderr`, y si el comando no escribió nada,
   `log = f"el criterio salió con código {returncode}"` (R23).
5. **Nunca lanza**: un criterio roto, un `cwd` inexistente o un comando que no existe son un
   `CriterionResultDTO(passed=False, ...)` con su log. Lo que decide es el resultado, no una
   excepción (R19, R20).

`asyncio.create_subprocess_shell` usa `asyncio` (no `subprocess`), así que el adaptador no importa
`subprocess` — el test de alcance de §12 lo comprueba.

### 5.5 La tarea de fondo y su wiring

El cierre vive en `main.py` (Composition Root), como documenta `docs/conventions.md`:

```python
def _build_run_execution_fn(
    session_factory: async_sessionmaker[AsyncSession],
    event_bus: EventBus,
    settings: Settings,
) -> Callable[[str], Awaitable[None]]:
    """Construye la tarea de fondo que ejecuta un contrato: crea su propia sesión."""

    async def run_execution(execution_id: str) -> None:
        async with session_factory() as session:
            task = RunExecution(
                contract_repository=SQLAlchemyContractRepository(session),
                execution_repository=SQLAlchemyExecutionRepository(session),
                reserve_artifact=ReserveArtifact(contract_repository=..., event_bus=event_bus),
                deliver_unit=DeliverUnit(contract_repository=..., event_bus=event_bus),
                agent_runner=LlmAgentRunner(
                    base_url=settings.llm_base_url,
                    api_key=settings.llm_api_key,
                    model=settings.llm_model,
                    workspace_root=settings.execution_workspace_root,
                    timeout_seconds=settings.llm_timeout_seconds,
                    response_format=settings.llm_response_format,
                ),
                criterion_verifier=ShellCriterionVerifier(
                    workspace_root=settings.execution_workspace_root,
                    timeout_seconds=settings.execution_criterion_timeout_seconds,
                ),
                event_bus=event_bus,
                commit_fn=session.commit,
            )
            try:
                await task.execute(execution_id)
            except Exception:
                logger.error("run_execution_failed", execution_id=execution_id, exc_info=True)

    return run_execution
```

`main.py` guarda el cierre en `app.state.run_execution_fn` y lo usa `deps.py` (§6.3). El runner de la
tarea de fondo **no** reutiliza el `TaskClassifier` ni ningún puerto de `tasks`: la ejecución no
clasifica nada.

### 5.6 Configuración

```python
# config/settings.py
execution_workspace_root: str = ".workspace"                    # EXECUTION_WORKSPACE_ROOT
execution_criterion_timeout_seconds: int = 120                  # EXECUTION_CRITERION_TIMEOUT_SECONDS
```

`.env.example` documenta las dos. El runner del agente reutiliza `llm_base_url`, `llm_api_key`,
`llm_model`, `llm_timeout_seconds` y `llm_response_format`: el mismo modelo y el mismo modo de
`response_format` que el clasificador, sin configuración nueva.

## 6. Presentación

### 6.1 Rutas (`/api/v1/executions`)

| Método | Ruta | Caso de uso | Éxito | Errores |
|---|---|---|---|---|
| `POST` | `/api/v1/executions` | `LaunchExecution` | 202 + `ExecutionResponse` | 404, 422 |
| `GET` | `/api/v1/executions/{execution_id}` | `GetExecution` | 200 + `ExecutionResponse` | 404 |

El router **solo** expone `POST` y `GET`: no hay ningún endpoint que cree, modifique o borre unidades
ni interfaces (R36).

### 6.2 Schemas

```python
class LaunchExecutionRequest(BaseModel):
    contract_id: str = Field(..., min_length=1, max_length=36)
    workspace: str = Field(..., min_length=1, max_length=255, examples=["demo-calculadora"])

class UnitOutcomeResponse(BaseModel):
    unit_id: str
    status: str
    reason: str | None
    criterion_log: str
    @classmethod
    def from_dto(cls, dto: UnitOutcomeDTO) -> "UnitOutcomeResponse": ...

class ExecutionResponse(BaseModel):
    execution_id: str
    contract_id: str
    workspace: str
    status: str
    unit_ids: list[str]
    units: list[UnitOutcomeResponse]
    created_at: datetime
    finished_at: datetime | None
    @classmethod
    def from_dto(cls, dto: ExecutionDTO) -> "ExecutionResponse": ...
```

### 6.3 `deps.py` y la ruta

```python
def get_execution_repository(session) -> SQLAlchemyExecutionRepository: ...
def get_launch_execution(contract_repository, execution_repository) -> LaunchExecution: ...
def get_get_execution(execution_repository) -> GetExecution: ...

def get_schedule_execution(request: Request, background: BackgroundTasks) -> Callable[[str], None]:
    """Devuelve la función que encola la tarea de fondo de la ejecución."""
    return lambda execution_id: background.add_task(request.app.state.run_execution_fn, execution_id)
```

```python
@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def launch_execution(
    body: LaunchExecutionRequest,
    use_case: Annotated[LaunchExecution, Depends(get_launch_execution)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    schedule: Annotated[Callable[[str], None], Depends(get_schedule_execution)],
) -> ExecutionResponse:
    """Crea la ejecución y encola su tarea de fondo."""
    result = await use_case.execute(body.contract_id, body.workspace)
    await session.commit()          # la ejecución es visible antes de arrancar la tarea de fondo
    schedule(result.execution_id)
    return ExecutionResponse.from_dto(result)
```

El `commit` explícito antes de encolar es deliberado: la tarea de fondo abre **su propia** sesión y
tiene que ver la fila. La alternativa (confiar en el `commit` del teardown de la dependencia) deja la
visibilidad al orden de finalización de FastAPI, que no es contrato.

La ruta recibe la función de encolado por `Depends`, así que en los tests se sustituye por una lista
que solo apunta los ids: **no** se lanza ninguna tarea de fondo real (R41).

### 6.4 `exception_handlers.py` y `main.py`

`register_exception_handlers` de `execution` añade a lo que ya registraba la #4 el mapeo de
`ExecutionNotFoundError` (404), `InvalidWorkspacePathError` (422) y `ExecutionAlreadyStartedError`
(409), con `get_logger(__name__)`.
`main.py` incluye `routes_executions.router` y **no** toca nada de `agents`, `tasks` ni `teams`
(R43).

## 7. Migración Alembic

`alembic/versions/0003_ejecucion.py`, `revision = "0003_ejecucion"`,
`down_revision = "0002_contrato"` (la migración de la #4): crea `executions` y `execution_outcomes`
con sus índices y el `UNIQUE (execution_id, unit_id)`; el `downgrade` las elimina en orden inverso.
Sin datos iniciales.

## 8. Trazabilidad con los criterios de aceptación de `feature_list.json`

| Criterio de aceptación | Requirements |
|---|---|
| `POST /api/v1/executions` lanza la ejecución de un contrato sobre un workspace y devuelve 202 con su id | R1, R4, R7 |
| `GET /api/v1/executions/{id}` devuelve el estado y el resultado de cada unidad | R34, R35 |
| Cada unidad se ejecuta después de sus dependencias | R4, R5, R6, R8, R26 |
| El agente recibe su unidad, sus artefactos y las interfaces, y NO el resto del contrato ni lo que hacen los demás | R13, R14 |
| El agente solo puede escribir sus propios artefactos: escribir fuera se rechaza | R15, R16, R17 |
| El criterio se ejecuta como comando en el workspace y su resultado decide si la unidad se entrega o falla | R19, R20, R21, R22 |
| Una unidad cuyo criterio falla NO se entrega y queda registrada con su motivo y su log | R22, R23, R24, R29 |
| El puerto `AgentRunner` y el puerto `CriterionVerifier` tienen implementaciones sustituibles; en los tests se usan fakes, sin red y sin procesos | R38, R39, R41 |
| La ejecución no crea, modifica ni borra unidades ni interfaces del contrato | R36 |
| El contrato HTTP existente no cambia | R43 |

## 9. Dependencias con la feature #4

Esta feature **da por hechos** los artefactos de la #4: `Contract` (con `units`, `interfaces`,
`handoff_log`, `find_unit`, `assert_can_write`), `Unit` (con `artifact_paths`, `status`),
`Artifact`, `ArtifactStatus`, `UnitStatus` (`DELIVERED_UNIT_STATUS`), `InterfaceDeclaration`,
`ContractRepository` (`find_by_id`, `reserve_artifact`, `deliver_unit`), `ReserveArtifact.execute`,
`DeliverUnit.execute`, `UnitDelivered`, `ArtifactReserved`, `DuplicateUnitError`,
`UnknownDependencyError`, `CyclicDependencyError`, `ContractNotFoundError`,
`ArtifactNotOwnedError` y la migración `0002_contrato`.

Los nombres de esta spec se han **comprobado contra el código de la #4** ya escrito en el
repositorio. Si al cerrar la #4 alguno cambia, el implementer de la #5 ajusta la llamada (sin cambiar
el diseño) y lo documenta en `progress/impl_ejecucion.md`.

Dos cosas de la #4 que esta feature **necesariamente** modifica (§12):

- `execution/infrastructure/persistence/models.py`, `presentation/schemas.py`,
  `presentation/deps.py` y `presentation/exception_handlers.py`: se **añade**, no se reescribe.
- `tests/layout/test_execution_scope.py`: sus dos tests de red/proceso pasan a cubrir `domain/` y
  `application/` (los adaptadores nuevos son los que hacen IO a propósito) y su lista de comandos
  pasa de tres a cuatro.

## 10. Tests (por capa)

| Fichero | Qué fija | Requirements |
|---|---|---|
| `tests/execution/test_domain/test_execution_status.py` | Los cuatro estados de la ejecución y los dos del resultado; rechazo del resto | R1, R27 |
| `tests/execution/test_domain/test_workspace_path.py` | Workspace válido; vacío, absoluto y `../fuera` rechazados | R3 |
| `tests/execution/test_domain/test_unit_outcome.py` | `delivered` sin motivo; `failed` exige motivo no vacío; `unit_id` no vacío | R29 |
| `tests/execution/test_domain/test_execution_entity.py` | `start`, un resultado por unidad (el segundo rechazado), unidad fuera del plan rechazada, `finish` → `completada` solo si todo el plan está entregado | R9, R27, R28 |
| `tests/execution/test_domain/test_dependency_order.py` | Cadena, diamante, unidades independientes, empate resuelto por declaración, ciclo detectado; pureza (`inspect.iscoroutinefunction` es `False`, sin `sqlalchemy`/`httpx`/`structlog`/`logging`) | R5, R6 |
| `tests/execution/test_domain/test_agent_context.py` | El contexto lleva la unidad y sus artefactos; solo las interfaces que la tocan; **no** contiene ids, títulos, agentes, artefactos ni criterios de las otras unidades; `assert_can_write` acepta lo propio y rechaza lo ajeno; `resolve_artifact_path` rechaza absolutas y escapes | R13, R14, R15, R16, R17 |
| `tests/execution/test_use_cases/test_launch_execution.py` | Contrato existente → ejecución `pendiente` con plan en orden de dependencias; contrato inexistente → `ContractNotFoundError` sin persistir; workspace inválido → `InvalidWorkspacePathError` sin persistir; sin eventos; sin clasificador | R1, R2, R3, R4 |
| `tests/execution/test_use_cases/test_get_execution.py` | Devuelve estado, plan y resultados por unidad con motivo y log; `ExecutionNotFoundError` | R34 |
| `tests/execution/test_use_cases/test_run_execution.py` | Con `FakeAgentRunner` + `FakeCriterionVerifier` + repositorios en memoria: camino feliz (todas entregadas, `completada`, **una** llamada al agente por unidad, criterio por unidad, `commit_fn` tras cada unidad); contexto aislado (el fake no ve nada de otras unidades); criterio rojo → no entrega, `fallida` con motivo y log, `CriterionFailed`; dependencia no entregada → el agente no se llama y motivo de dependencia; artefacto no libre → `fallida`; el agente devuelve un fichero ajeno → `fallida` y nada entregado; unidad ya entregada → no se pide al agente; error inesperado del agente → `fallida` y la ejecución sigue; `ExecutionFinished` al cerrar; `mark_running` falso → no se ejecuta nada; las unidades e interfaces del contrato siguen intactas | R8, R10, R11, R12, R13, R14, R18, R21, R22, R25, R26, R27, R30, R31, R32, R33, R36, R37 |
| `tests/execution/test_infrastructure/test_execution_repository.py` | SQLite in-memory: `save` + `find_by_id` reconstruyen el agregado (plan y resultados ordenados); `mark_running` guardado (la segunda vez `False`); `finish` guardado; el `UNIQUE (execution_id, unit_id)` rechaza el segundo resultado | R28, R35 |
| `tests/execution/test_infrastructure/test_llm_agent_runner.py` | `httpx.MockTransport` (**sin red**): una sola petición por unidad; el cuerpo lleva los artefactos y las interfaces de la unidad y **no** los de las demás; los ficheros se escriben en un `tempfile.TemporaryDirectory()` real; un fichero ajeno en la respuesta no escribe **nada**; una ruta con `..` no escribe **nada**; JSON con y sin vallas; fallo HTTP → `AgentRunError`; los cuatro modos de `response_format` | R12, R13, R14, R15, R16, R17 |
| `tests/execution/test_infrastructure/test_shell_criterion_verifier.py` | Comando trivial (`python -c ...`) en un `tempfile.TemporaryDirectory()` real: salida 0 → `passed`; salida distinta de 0 → `passed` falso con el código en el log; comando que no imprime nada → el log lleva el código de salida; comando que excede el tiempo → fallido con el log de tiempo | R19, R20, R23, R24 |
| `tests/execution/test_presentation/test_executions_routes.py` | Con fakes y `app.dependency_overrides` (incluida la función de encolado): `POST` → 202 con el id y la ejecución `pendiente` y **ninguna** tarea de fondo real; contrato inexistente → 404; workspace inválido → 422; `GET` → 200 con estado y resultado por unidad y 404; el router **solo** declara `GET` y `POST` | R1, R2, R3, R7, R34, R36 |
| `tests/layout/test_execution_scope.py` (**modificar**) | Ni el dominio ni la aplicación de `execution` importan `httpx`, `subprocess`, `os.system` ni adaptadores de modelo; los únicos ficheros de `execution` que usan red o lanzan procesos están en `infrastructure/adapters/`; y los comandos de `application/commands/` son exactamente los cuatro (`create_contract`, `reserve_artifact`, `deliver_unit`, `launch_execution`), de modo que el único que escribe la estructura del contrato sigue siendo `create_contract` | R40 |
| `tests/layout/test_http_contract.py` (**modificar**) | `EXISTING_PAIRS` (agents, tasks, teams) queda **intacto**; el test de no colisión pasa a afirmar que `/api/v1/executions` aporta **exactamente** `("POST", "/api/v1/executions")` y `("GET", "/api/v1/executions/{execution_id}")` | R43 |
| `tests/layout/test_layer_dependencies.py` | Ya cubre `execution` en `MODULES`: dominio sin frameworks, sin logging, sin capas externas | R40 |

`tests/conftest.py` añade el import de `ExecutionModel` y `ExecutionOutcomeModel` para que la fixture
`db_session` cree sus tablas.

**Sobre R41 y R42.** R41 es la regla del encargo: dominio, casos de uso y endpoints se verifican con
**fakes** de los dos puertos, sin red y sin lanzar procesos (el fake del veredicto del criterio es el
`FakeCriterionVerifier`). R42 es la excepción mínima y explícita: el adaptador cuyo único trabajo es
lanzar un proceso se verifica con **un** comando trivial (`python -c` con salida 0 y con salida 1) en
un directorio temporal, sin red. Si el humano prefiere el «sin procesos» estricto, basta con eliminar
`test_shell_criterion_verifier.py`: ninguna `R` queda sin cobertura por ello (R19–R24 también se
verifican con el fake en `test_run_execution.py`), pero el adaptador queda sin verificar.

## 11. Alternativas descartadas

1. **Ejecutar el contrato dentro del request HTTP** (devolver el resultado en el 202). Descartada: un
   contrato con varias unidades son varias llamadas al modelo y varios comandos, y el request se
   quedaría colgado minutos. §4.3 y `tech_stack.md` («la ejecución usa background tasks del propio
   proceso») fijan la tarea de fondo; el 202 con el id es lo que permite consultar el avance (R7).
2. **Una cola externa (Celery/Redis) para la ejecución.** Descartada: `tech_stack.md` la excluye
   explícitamente para el MVP y añadiría un broker para un solo consumidor.
3. **Pasar el contrato entero al agente** («ya está en el contrato, total para qué filtrar»).
   Descartada por §7.3 y por el propio criterio de aceptación: el aislamiento del contexto es la
   mayor fuente de ahorro y la garantía de que dos agentes no divergen. Se hace cumplir **por el
   tipo**: `AgentContext` no tiene dónde meterlo (R14).
4. **Workspace como ruta absoluta en el request.** Descartada: el request podría escribir y ejecutar
   comandos en cualquier sitio del host. Con un nombre relativo bajo `EXECUTION_WORKSPACE_ROOT` y una
   comprobación pura de escape (R3, R17), el daño posible queda acotado a un directorio del proyecto.
   (El workspace es, además, donde corre un comando: acotarlo no es paranoia, es el mínimo.)
5. **Escribir el fichero en cuanto llega y validar después.** Descartada: R16 exige que un fichero
   ajeno no se escriba, y con escritura incremental el ajeno ya estaría en disco. Se validan todas
   las rutas y luego se escribe (§5.3).
6. **Marcar la unidad como fallida sin log cuando el criterio no imprime nada.** Descartada: «queda
   registrada con su motivo y su log» (R22) y un log vacío no distingue «el criterio falló» de «el
   comando no llegó a ejecutarse». Se sintetiza el log con el código de salida (R23).
7. **Reintentar la unidad cuando el criterio falla** (el N1 de §8.3). Descartada: la rectificación es
   la feature #6 y trae presupuesto, cambio de agente y recomposición. Meterla aquí duplicaría el
   diseño de la #6 y rompería el alcance de esta spec.
8. **Ejecutar las unidades independientes en paralelo.** Descartada: §4.3 describe el reparto
   secuencial por orden de dependencias y el paralelismo exige coordinación de reservas y de
   `commit_fn` por unidad que no aporta nada al caso real (un contrato tiene pocas unidades). El
   `UNIQUE` de la #4 ya deja la puerta abierta sin cambiar el diseño.
9. **Guardar los resultados por unidad en una columna JSON de `executions`.** Descartada: el mismo
   motivo que en la #4 con los artefactos — un read-modify-write del agregado pierde resultados si
   dos procesos escriben, y `UNIQUE (execution_id, unit_id)` da «un resultado por unidad» en el
   esquema (R28).
10. **Un puerto `WorkspaceResolver` para comprobar que el workspace existe.** Descartada: añade un
    tercer puerto y una llamada de IO en el request para un caso que el adaptador ya resuelve
    (`mkdir(parents=True, exist_ok=True)`), y el encargo acota los puertos nuevos a los dos del
    contrato del agente y del criterio.
11. **Reutilizar `TaskClassifier` (o su cliente HTTP) para el runner del agente.** Descartada: son
    puertos distintos con salidas distintas (perfiles vs. ficheros) y `execution` no puede importar
    la infraestructura de `tasks` (regla C8). El adaptador comparte la *configuración* (`llm_*`), no
    el código.
12. **Extraer la lógica de `response_format` y de las vallas al shared kernel.** Descartada:
    `architecture.md` describe el kernel como «estable y minimal» y su lista de ficheros es
    explícita; duplicar diez líneas en dos adaptadores cuesta menos que ampliar el kernel para un
    detalle de un proveedor.
13. **Dejar el test de alcance de la #4 (`test_execution_scope.py`) como está.** Imposible por dos
    motivos: (a) prohíbe `httpx` y `subprocess` en **todo** `execution/`, y esta feature **existe**
    para usar los dos; (b) afirma que los comandos de `application/commands/` son exactamente los tres
    del contrato, y esta feature añade `launch_execution`. Se **estrecha y se amplía** en vez de
    borrarlo: la prohibición de red y de procesos pasa a `domain/` y `application/` (donde sigue
    teniendo sentido), la lista de comandos pasa a los cuatro, y se conserva la intención original
    —«`create_contract` es el único que escribe la estructura»— con la afirmación explícita de que
    `launch_execution` no escribe unidades ni interfaces. El test no era malo: era de un módulo sin
    ejecución.
14. **Confiar en el `commit` del teardown de la dependencia antes de encolar la tarea de fondo.**
    Descartada: el orden entre el teardown de las dependencias y las `BackgroundTasks` es un detalle
    de implementación de FastAPI. Un `commit` explícito en la ruta (documentado en §6.3) hace que la
    fila sea visible antes de que la tarea de fondo abra su sesión.

## 12. Riesgos anotados para el implementer

- **#4 primero.** La migración `0003_ejecucion` encadena con `0002_contrato`; si la #4 no está
  mergeada, `alembic upgrade head` falla. Ver §9.
- **`test_execution_scope.py` cambia a propósito** (§11.13). El reviewer debe leer el diff de ese
  fichero como parte de la feature, no como un test debilitado sin motivo: se estrechan los dos tests
  de red y de procesos a `domain/` y `application/` y se amplía la lista de comandos a los cuatro,
  conservando la intención («`create_contract` es el único que escribe la estructura»).
- **`.workspace/` no debe entrar en git.** El `.gitignore` lo ignora (CHECKPOINT C5: sin archivos
  temporales sin borrar).
- **`openapi.yaml` desactualizado ⇒ `CHANGES_REQUESTED`** (CHECKPOINT C24).

# Design — Feature #6 `rectificacion`

> Módulo `execution/` (**ya existe** desde las features #4 y #5: contrato, artefactos, propiedad,
> ejecución, criterio y `UnitOutcome`). Esta feature le añade el **bucle de reparación**: cuando el
> criterio de una unidad falla, la ejecución la repara por niveles (**N1** reintento con el error real,
> **N2** cambio de agente, **N3** recomposición) con **presupuesto** y **escalada al humano**.
> El diseño viene **cerrado** en `docs/proyecto-coetus.md` §8; este documento lo baja a firmas,
> ficheros, excepciones y tests.
> El **contrato HTTP existente no cambia** (R41): no hay ninguna ruta ni ningún método nuevo y ningún
> campo existente se toca. El único añadido es un campo **nuevo** en la respuesta de
> `GET /api/v1/executions/{execution_id}` (§7.2, autorizado por el encargo y justificado allí).

## 1. Lo que ya estaba decidido (y este spec respeta)

| Decisión (documento) | Consecuencia en el código |
|---|---|
| «**Pisarse** desaparece como categoría. Quedan **fallos verificables**» (§8.1) | El disparador de la reparación es el **criterio en rojo**, que es un hecho ejecutable; no hay ninguna categoría de «conflicto» ni ningún diálogo |
| «**N1** — reintento con más contexto: mismo agente, y se le pasa **el error real** (el log)» (§8.3) | El contexto del agente gana un campo `previous_error` con el log del intento anterior (R4, R5) |
| «**N2** — cambio de agente: cubre la unidad el **siguiente mejor candidato del score**. **Recalcular, no rehacer**» (§8.3) | El siguiente candidato se **recalcula** con las funciones puras de `teams` sobre los candidatos del contrato (R6, R7, R13) |
| «**N3** — recomponer: si nadie cubre el `hard`, se recompone **esa unidad**, no el proyecto» (§8.3) | Si el score no deja candidato para el nivel de la unidad, se recompone **esa unidad** con `compose_team` (R9, R10) |
| «**Escalada**: si falla una **interfaz**, es el único caso que necesita una decisión → al humano» (§8.3) | Un fallo de interfaz **no se reintenta**: la unidad escala y la ejecución para (R23, R24) |
| «**Se repara por unidad, nunca por proyecto.** No se tira el trabajo bueno» (§8.4) | El bucle vive **dentro** de la unidad; las unidades ya entregadas no se vuelven a tocar (R34, R35) y no se recompone el contrato ni el plan |
| «**2 reintentos** por unidad y un techo de coste global. Al agotarse: **para y avisa** con el estado y el motivo» (§8.5) | Presupuesto por unidad + techo global configurables; al agotarse, la unidad queda `escalada` y la ejecución `escalada` con su motivo (R15–R20) |
| «Detectar es **programático**» (§8.2) y «el `criterio` es un **comando ejecutable**» (§8.2) | La clasificación del fallo (ordinario o de interfaz) se hace por el **código de salida** del criterio, sin ninguna opinión de agente (R25) |
| Catálogo de eventos de `execution` (`architecture.md`): `ArtifactReserved`, `UnitDelivered`, `CriterionFailed`, `UnitRepaired`, `ExecutionFinished` | Se publican `UnitRepaired` (el evento que faltaba del catálogo) y `UnitEscalated` (la escalada, nombre a criterio del encargo). `CriterionFailed`, `UnitDelivered` y `ExecutionFinished` siguen como estaban (R29, R30) |
| «El dominio no importa `application/` ni `infrastructure/` de otro módulo, pero **sí** su `domain/`» (`architecture.md`, «Vocabulario de dominio compartido») | El dominio de `execution` importa `teams/domain/services/affinity.py` y `composition.py`: **es** la reutilización que pide R13 |
| «Los módulos se comunican por **puertos locales** (`application/interfaces/`) + adaptadores» (C8) | El catálogo de agentes entra en `execution` como puerto `AgentCatalog` + `AgentCatalogAdapter`, calcado del de `teams` (R39, R40) |

## 2. Decisiones derivadas (no inventadas) que conviene fijar

Son los puntos donde el documento fija **qué** pasa pero no **cómo** se implementa. Se resuelven así,
y el humano puede corregir cualquiera de ellas antes de aprobar.

1. **El disparador es el criterio en rojo, no cualquier fallo.** §8.3 dice «cuando el **criterio** de
   una unidad falla». Un fallo del agente (la llamada al modelo no llega a responder), un artefacto
   que ya no está libre y una dependencia no entregada **no** se reintentan: son los fallos que la #5
   ya registraba con su motivo y no son «el trabajo no cumple su criterio» (R2). Reintentar una
   llamada de red caída no es rectificar.
2. **Los dos reintentos del presupuesto son N1 y N2, y N3 es la forma del segundo.** «2 reintentos por
   unidad» (§8.5) y tres niveles (§8.3) no caben uno a uno. El orden es el que fija §8.3 (de barato a
   caro): el reintento 1 es **N1**; el reintento 2 empieza como **N2** y se convierte en **N3** cuando
   el score no deja ningún candidato (R9). N3 no es un tercer reintento: no gasta presupuesto extra.
3. **El «fallo de interfaz» se detecta por el código de salida del criterio.** El documento define
   «interfaz rota» como «A entregó una firma distinta de la declarada» (§8.1) pero no dice quién lo
   comprueba. El criterio **es** el comando ejecutable de la unidad (§8.2) y el único que mira el
   workspace, así que se reserva un código de salida: **`2` = fallo de interfaz**, cualquier otro
   distinto de cero = criterio en rojo. No es un número arbitrario: en el ecosistema, `2` es «el
   chequeo no pudo juzgar el trabajo» (ruff, flake8 y pytest usan `2` para el error estructural, no
   para el fallo normal). La alternativa (comparar la firma declarada con el contenido del artefacto)
   se descarta en §11.4.
4. **El cambio de agente y la recomposición son locales a la ejecución.** El contrato es del
   orquestador y la ejecución **no lo edita** (§7.4, R33). `Unit.agent_id` sigue siendo el agente
   declarado; el agente **efectivo** de cada intento viaja en el contexto y en el registro de
   intentos. La reserva de artefactos no depende del agente (es de la unidad), así que cambiar de
   agente no exige tocar el registro de propiedad.
5. **La reserva es por unidad, no por intento.** Reservar dos veces el mismo artefacto es un error de
   la #4 (`ArtifactAlreadyReservedError`). El bucle reintenta con los artefactos **ya reservados** y
   nunca vuelve a reservarlos (R3).
6. **Los intentos viajan con el resultado de la unidad.** «El resultado de la unidad registra los
   intentos realizados y el motivo de cada uno» (criterio de aceptación): los intentos son parte del
   `UnitOutcome` y se insertan con él **en la misma fila y el mismo `INSERT`**. Es lo que hace seguro
   guardarlos en una columna `JSON` (no hay read-modify-write del agregado, que fue el motivo por el
   que la #5 rechazó una columna JSON para los resultados).
7. **`CriterionFailed` se publica en cada intento en rojo.** El evento dice un hecho («el criterio de
   esta unidad no pasó»), y con reintentos ese hecho ocurre más de una vez. La #5 publicaba uno por
   unidad porque solo había un intento; los tests de la #5 siguen verdes (un intento, un evento).
8. **El techo global es un techo de reintentos, no de euros.** §8.5 habla de «techo de coste global»
   pero el sistema no mide coste; el reintento es la unidad de gasto que sí controla (cada reintento
   es una llamada al modelo). Se cuenta en reintentos, que es la magnitud medible hoy.

## 3. Alcance — ficheros

| Fichero | Acción |
|---|---|
| `src/coetus/execution/domain/value_objects/unit_attempt.py` | nuevo — `UnitAttempt` + los cuatro niveles |
| `src/coetus/execution/domain/value_objects/outcome_status.py` | **modificar** — añadir `escalada` |
| `src/coetus/execution/domain/value_objects/execution_status.py` | **modificar** — añadir `escalada` |
| `src/coetus/execution/domain/value_objects/agent_context.py` | **modificar** — añadir `previous_error` |
| `src/coetus/execution/domain/entities/unit_outcome.py` | **modificar** — `attempts`, `escalated()` y los motivos de escalada |
| `src/coetus/execution/domain/entities/execution.py` | **modificar** — `escalated_unit_ids()` y `finish()` → `escalada` |
| `src/coetus/execution/domain/services/repair.py` | nuevo — las reglas **puras** de la reparación |
| `src/coetus/execution/domain/services/agent_context_builder.py` | **modificar** — agente efectivo y error anterior |
| `src/coetus/execution/domain/exceptions/execution.py` | **modificar** — `EmptyEscalationReasonError` |
| `src/coetus/execution/domain/events/unit_repaired.py` | nuevo — `UnitRepaired` |
| `src/coetus/execution/domain/events/unit_escalated.py` | nuevo — `UnitEscalated` |
| `src/coetus/execution/application/interfaces/agent_catalog.py` | nuevo — puerto `AgentCatalog` |
| `src/coetus/execution/application/dtos/execution_dto.py` | **modificar** — `UnitAttemptDTO` y `attempts` en `UnitOutcomeDTO` |
| `src/coetus/execution/application/tasks/run_execution.py` | **modificar** — el bucle de reparación |
| `src/coetus/execution/infrastructure/persistence/models.py` | **modificar** — columna `attempts` en `ExecutionOutcomeModel` |
| `src/coetus/execution/infrastructure/repositories/execution_repository.py` | **modificar** — leer y escribir los intentos |
| `src/coetus/execution/infrastructure/adapters/agent_catalog_adapter.py` | nuevo — adaptador cross-module del catálogo |
| `src/coetus/execution/infrastructure/adapters/llm_agent_runner.py` | **modificar** — el payload lleva el error anterior |
| `src/coetus/execution/infrastructure/presentation/schemas.py` | **modificar** — `UnitAttemptResponse` y `attempts` |
| `src/coetus/main.py` | **modificar** — cablear `TaskReadAdapter`, `AgentCatalogAdapter` y el presupuesto |
| `src/coetus/config/settings.py` | **modificar** — `execution_repair_budget`, `execution_repair_global_budget` |
| `.env.example` | **modificar** — las dos variables nuevas |
| `alembic/versions/0004_rectificacion.py` | nuevo — `down_revision = "0003_ejecucion"` |
| `tests/execution/**` | tests nuevos y ampliados por capa (§10) |
| `openapi.yaml` | regenerar — `python scripts/export_openapi.py` (CHECKPOINT C24) |

**No se toca** `src/coetus/agents/`, `src/coetus/tasks/`, `src/coetus/teams/`, `docs/`,
`tests/conftest.py` (la columna nueva está en una tabla que ya se crea), `tests/layout/test_http_contract.py`
(no hay rutas nuevas, §10) ni `tests/layout/test_execution_scope.py` (el puerto nuevo no añade
comandos y su adaptador no usa red ni procesos).

## 4. Dominio (puro, sin IO)

### 4.1 `UnitAttempt` — el registro de un intento

```python
# domain/value_objects/unit_attempt.py
ORIGINAL_ATTEMPT = "original"          # el primer intento, con el agente declarado
RETRY_WITH_CONTEXT = "n1"              # reintento con el mismo agente y el error real
CHANGE_AGENT = "n2"                    # cambio de agente (el siguiente candidato del score)
RECOMPOSE_UNIT = "n3"                  # recomposición de la unidad
VALID_REPAIR_LEVELS = frozenset(
    {ORIGINAL_ATTEMPT, RETRY_WITH_CONTEXT, CHANGE_AGENT, RECOMPOSE_UNIT}
)

@dataclass(frozen=True)
class UnitAttempt:
    """Un intento de ejecutar una unidad: su nivel, su agente y por qué falló."""

    level: str
    agent_id: str
    passed: bool
    reason: str | None
    criterion_log: str

    def __post_init__(self) -> None:
        # ValidationError si el nivel no está en VALID_REPAIR_LEVELS
        # ValidationError si agent_id está vacío
        # ValidationError si pasó y lleva motivo
        # ValidationError si no pasó y el motivo está vacío
```

Es un VO **inmutable**: un intento se registra una vez. El invariante «no pasó ⇒ motivo no vacío» es
lo que hace verificable «el motivo de cada uno» (R27) sin depender de que el bucle se acuerde de
rellenarlo, igual que en `UnitOutcome` (#5).

### 4.2 Estados nuevos

```python
# value_objects/outcome_status.py
DELIVERED_OUTCOME_STATUS = "entregada"
FAILED_OUTCOME_STATUS = "fallida"
ESCALATED_OUTCOME_STATUS = "escalada"        # nuevo
VALID_OUTCOME_STATUSES = frozenset({...})    # los tres

# value_objects/execution_status.py
PENDING_EXECUTION_STATUS = "pendiente"
RUNNING_EXECUTION_STATUS = "en_curso"
COMPLETED_EXECUTION_STATUS = "completada"
FAILED_EXECUTION_STATUS = "fallida"
ESCALATED_EXECUTION_STATUS = "escalada"      # nuevo
```

«Escalada» es un estado propio y no un motivo de «fallida» porque significa otra cosa: la unidad **no**
está rota sin remedio, está **esperando una decisión humana**. Distinguirlos es lo que hace que la
ejecución pueda decir «para y avisa» (R20) sin que un consumidor tenga que interpretar un texto.

### 4.3 `UnitOutcome` — el resultado con sus intentos

```python
# domain/entities/unit_outcome.py
CRITERION_FAILED_REASON = "el criterio de la unidad falló"          # #5
DEPENDENCY_BLOCKED_REASON = "la dependencia no se entregó"          # #5
ARTIFACT_UNAVAILABLE_REASON = "el artefacto ya no estaba libre"     # #5
AGENT_FAILED_REASON = "el agente no completó la unidad"             # #5
CRITERION_TIMEOUT_LOG = "el criterio agotó el tiempo límite"        # #5
INTERFACE_BROKEN_REASON = "la interfaz declarada está rota"         # nuevo
BUDGET_EXHAUSTED_REASON = "la unidad agotó sus reintentos"          # nuevo
GLOBAL_BUDGET_EXHAUSTED_REASON = "la ejecución agotó su techo de reintentos"   # nuevo
UNCOVERED_LEVEL_REASON = "nadie cubre el nivel requerido de la unidad"         # nuevo
REPAIR_UNAVAILABLE_REASON = "no se pudo calcular el siguiente candidato"       # nuevo

@dataclass(frozen=True)
class UnitOutcome:
    unit_id: str
    status: OutcomeStatus
    reason: str | None
    criterion_log: str
    attempts: list[UnitAttempt] = field(default_factory=list)     # nuevo, al final

    def __post_init__(self) -> None:
        # (los invariantes de la #5 siguen)
        # EmptyEscalationReasonError si está escalada y el motivo está vacío   (R21, R22)

    @classmethod
    def delivered(cls, unit_id, criterion_log="", attempts=None) -> "UnitOutcome": ...
    @classmethod
    def failed(cls, unit_id, reason, criterion_log="", attempts=None) -> "UnitOutcome": ...
    @classmethod
    def escalated(cls, unit_id, reason, criterion_log="", attempts=None) -> "UnitOutcome": ...
```

`attempts` es un campo **con valor por defecto y al final**: las llamadas de la #5
(`UnitOutcome.delivered(unit_id)`, `failed(unit_id, motivo)`) siguen siendo válidas y el repositorio
reconstruye el agregado igual. `escalated` exige motivo, como `failed` (R21, R22).

### 4.4 `Execution` — el cierre con escalada

```python
# domain/entities/execution.py
def escalated_unit_ids(self) -> set[str]:
    """Unidades del plan cuyo resultado quedó escalado."""

def finish(self) -> ExecutionStatus:
    """Cierra la ejecución: escalada si alguna unidad escaló; si no, la regla de la #5."""
    if self.status.value != RUNNING_EXECUTION_STATUS:
        raise ExecutionAlreadyStartedError(self.id)
    if self.escalated_unit_ids():
        status = ESCALATED_EXECUTION_STATUS
    else:
        delivered = {...}                                  # #5
        status = COMPLETED_EXECUTION_STATUS if delivered == set(self.unit_ids) else FAILED_EXECUTION_STATUS
    ...
```

La escalada **manda** sobre «completada» y sobre «fallida»: si una unidad se paró esperando al humano,
la ejecución no puede cerrarse como si hubiera terminado sola (R20). `record_outcome` y el resto del
agregado no cambian: sigue habiendo **un resultado por unidad** (`DuplicateUnitOutcomeError`) y las
unidades que no se procesaron simplemente **no tienen resultado**, que es exactamente lo que dice
«la ejecución para» (R19).

### 4.5 `AgentContext` — el contexto del reintento

```python
# value_objects/agent_context.py
@dataclass(frozen=True)
class AgentContext:
    unit_id: str
    title: str
    agent_id: str
    artifacts: list[str]
    criterion: str
    interfaces: list[InterfaceDeclaration]
    previous_error: str | None = None     # nuevo: el log del criterio del intento anterior

# domain/services/agent_context_builder.py
def build_agent_context(
    unit: Unit,
    interfaces: list[InterfaceDeclaration],
    agent_id: str | None = None,          # nuevo: agente efectivo (N2/N3), sin tocar el contrato
    previous_error: str | None = None,    # nuevo: el error real del intento anterior (N1)
) -> AgentContext:
    """Construye el contexto cerrado de una unidad: solo lo suyo y las interfaces que toca."""
```

El contexto **sigue siendo cerrado** (R14 de la #5): lo único que gana es el error de **este mismo
intento anterior** de **esta misma unidad**. No aparece nada de las otras unidades ni del contrato; la
frontera de la información se mantiene por el tipo.

`agent_id` se pasa como parámetro en vez de copiar la unidad con `dataclasses.replace`: `replace`
comparte la **misma lista** de artefactos, así que una copia mutable sería una vía silenciosa para
tocar el contrato. El contrato no se copia ni se toca: el agente efectivo es un dato del intento.

### 4.6 `repair.py` — las reglas puras

```python
# domain/services/repair.py
INTERFACE_FAILURE_EXIT_CODE = 2

def is_interface_failure(exit_code: int) -> bool:
    """Un criterio que sale con el código reservado a la interfaz rota."""

def retries_used(attempts: list[UnitAttempt]) -> int:
    """Reintentos gastados: los intentos que no son el original."""

def budget_exhausted(attempts: list[UnitAttempt], budget: int) -> bool:
    """Si la unidad ya gastó su presupuesto de reintentos."""

def next_level(attempts: list[UnitAttempt]) -> str:
    """Nivel que toca: N1 mientras no haya reintentos; después N2 (o N3 si no hay candidato)."""

def unit_level(required: RequiredProfile, profile: AgentProfile) -> str:
    """Nivel requerido que el agente cubre mejor (empate: hard → medium → soft)."""

def next_best_agent(
    required: RequiredProfile,
    level: str,
    candidates: list[Agent],
    tried: set[str],
) -> Agent | None:
    """Siguiente mejor candidato del score para ese nivel, o None si nadie lo cubre."""

def recompose_unit(
    required: RequiredProfile,
    level: str,
    candidates: list[Agent],
) -> Agent | None:
    """El agente que la composición pura asigna a ese nivel, o None si no asigna a nadie."""
```

Todas son **puras, síncronas y sin IO**, como `teams/domain/services/`. Las dos que puntúan
**delegan** en el módulo `teams` (R13, R14):

```python
from coetus.teams.domain.services.affinity import LEVELS, NO_MATCH_SCORE, coverage, level_coverage
from coetus.teams.domain.services.composition import compose_team
```

- `next_best_agent` ordena el pool **con el mismo criterio que el greedy de la composición**
  (`level_coverage` descendente, después `coverage` descendente, después `agent_id`) y descarta los
  agentes ya probados (R8). Si el mejor del pool no cubre el nivel (`NO_MATCH_SCORE`) devuelve `None`:
  eso es «nadie cubre el nivel» y dispara N3 (R9).
- `recompose_unit` llama a `compose_team(required, candidates)` y devuelve el agente que la
  composición marcó como `selected` para ese nivel. Si nadie cubre el `hard`, `compose_team` lanza
  `UncoveredHardArchetypeError` (de `teams`) y el bucle lo traduce a escalada (R11); si la composición
  no asigna a nadie a ese nivel, devuelve `None` (también escalada).
- `unit_level` no es un dato del contrato (una unidad no declara nivel): se **deriva** del agente que
  la cubre, con la misma función de cobertura que usó el greedy al elegirlo.

**Ejemplo que fija el comportamiento** (`required = hard:astronaut, medium:planner, soft:symbolist`):

| Agente | Perfil | Cobertura `hard` | Cobertura `medium` | Cobertura `soft` | Nivel de la unidad |
|---|---|---|---|---|---|
| `a1` (el de la unidad) | hard:philosopher, medium:astronaut, soft:planner | **0.75** | 0.25 | 0.5 | **hard** |
| `a2` | hard:astronaut, medium:planner, soft:symbolist | **1.00** | 1.00 | 1.00 | hard |

`a1` cubre mejor el nivel `hard` (0.75, por `medium:astronaut` con peso `hard-medium`), así que N2
busca candidato para `hard` y elige `a2` (1.00). Si `a2` no existiera, N2 devolvería `None` y la
unidad se **recompondría** sobre el catálogo. Los números están comprobados con
`level_coverage` de `teams/domain/services/affinity.py`.

### 4.7 Eventos

```python
# domain/events/unit_repaired.py
UNIT_REPAIRED = "UnitRepaired"
@dataclass(frozen=True)
class UnitRepaired(DomainEvent):
    @classmethod
    def for_unit(cls, execution_id: str, contract_id: str, unit_id: str,
                 level: str, agent_id: str) -> "UnitRepaired":
        # payload = {"contract_id", "unit_id", "level", "agent_id"}

# domain/events/unit_escalated.py
UNIT_ESCALATED = "UnitEscalated"
@dataclass(frozen=True)
class UnitEscalated(DomainEvent):
    @classmethod
    def for_unit(cls, execution_id: str, contract_id: str, unit_id: str,
                 reason: str) -> "UnitEscalated":
        # payload = {"contract_id", "unit_id", "reason"}
```

Los dos se crean con `cls.create(event_type=..., aggregate_id=execution_id, aggregate_type="Execution", ...)`,
como `CriterionFailed` (#5). `UnitRepaired` se publica **al aplicar** un nivel (N1, N2 o N3), no solo
al acertar: es el registro de que la unidad se está reparando (R29). `ExecutionFinished` **no cambia**:
su `status` ya lleva `escalada` y su payload (`delivered`, `failed`) sigue siendo el recuento de
resultados; una unidad escalada no es ninguna de las dos cosas y el estado es el dato autoritativo.

### 4.8 Excepciones

```python
# domain/exceptions/execution.py
class EmptyEscalationReasonError(ValidationError):   # nuevo
    """Una unidad escalada sin motivo."""
```

Se **reutilizan** `ValidationError`, `InvalidStateError`, `EntityNotFoundError` (shared kernel) y
todas las de la #4 y la #5. **Ninguna excepción nueva se mapea a HTTP**: la escalada no es un error de
petición, es un estado consultable (§7.2).

## 5. Aplicación

### 5.1 Puerto nuevo: `AgentCatalog`

```python
# application/interfaces/agent_catalog.py
class AgentCatalog(ABC):
    """Lee los agentes del catálogo para recalcular el score y recomponer una unidad."""

    @abstractmethod
    async def find_by_id(self, agent_id: str) -> Agent | None: ...

    @abstractmethod
    async def list_agents(self) -> list[Agent]: ...
```

Es el mismo patrón de `teams/application/interfaces/agent_catalog.py` (C8): `execution` no puede
importar la infraestructura de `agents`, así que declara su puerto y su adaptador delega en
`SQLAlchemyAgentRepository`. `find_by_id` da el perfil del agente actual (para `unit_level`);
`list_agents` da los candidatos (N2 sobre los miembros del contrato, N3 sobre el catálogo entero).

### 5.2 DTOs

```python
# application/dtos/execution_dto.py
@dataclass(frozen=True)
class UnitAttemptDTO:
    level: str
    agent_id: str
    passed: bool
    reason: str | None
    criterion_log: str
    @classmethod
    def from_entity(cls, attempt: UnitAttempt) -> "UnitAttemptDTO": ...

@dataclass(frozen=True)
class UnitOutcomeDTO:
    unit_id: str
    status: str
    reason: str | None
    criterion_log: str
    attempts: list[UnitAttemptDTO]        # nuevo
    @classmethod
    def from_entity(cls, outcome: UnitOutcome) -> "UnitOutcomeDTO": ...
```

`ExecutionDTO` no cambia: los intentos cuelgan de cada resultado. `AgentRunDTO` y
`CriterionResultDTO` tampoco: la clasificación del fallo la hace el dominio sobre `exit_code`, así que
el puerto `CriterionVerifier` **no cambia de firma**.

### 5.3 `RunExecution` — el bucle de reparación

El bucle vive **dentro** de la ejecución y de la unidad, no en un caso de uso aparte (§11.2): necesita
los mismos colaboradores que ya tiene `RunExecution` (reserva, entrega, runner, verificador, bus y
`commit_fn`) y extraerlo obligaría a pasarlos en bloque.

```python
# application/tasks/run_execution.py
DEFAULT_REPAIR_BUDGET = 2
DEFAULT_REPAIR_GLOBAL_BUDGET = 6

class RunExecution:
    def __init__(
        self,
        contract_repository=None,
        execution_repository=None,
        reserve_artifact=None,
        deliver_unit=None,
        agent_runner=None,
        criterion_verifier=None,
        event_bus=None,
        commit_fn=None,
        task_reader: TaskReader | None = None,          # nuevo: el perfil requerido de la tarea
        agent_catalog: AgentCatalog | None = None,      # nuevo: los perfiles de los candidatos
        repair_budget: int = DEFAULT_REPAIR_BUDGET,     # nuevo
        repair_global_budget: int = DEFAULT_REPAIR_GLOBAL_BUDGET,   # nuevo
    ) -> None: ...

    async def execute(self, execution_id: str) -> ExecutionDTO: ...
```

`execute` cambia en **una** línea respecto a la #5 (R19):

```python
for position, unit_id in enumerate(execution.unit_ids):
    outcome = await self._run_unit(execution, contract, unit_id)
    execution.record_outcome(outcome)
    await self._execution_repo.record_outcome(execution.id, outcome, position)
    await self._commit()
    if outcome.status.value == ESCALATED_OUTCOME_STATUS:
        break                                   # la ejecución para y avisa (R19)
```

`_run_unit` mantiene intactas las tres salidas de la #5 (unidad ya entregada, dependencia no
entregada, artefacto no libre: **ninguna se reintenta**, R2, R34) y delega el resto en el bucle:

```python
async def _run_with_repair(self, execution, contract, unit) -> UnitOutcome:
    """Intenta la unidad y la repara por niveles hasta el presupuesto o la escalada."""
    attempts: list[UnitAttempt] = []
    agent_id = unit.agent_id                     # el declarado en el contrato (R33)
    level = ORIGINAL_ATTEMPT
    previous_error: str | None = None
    while True:
        try:
            context = build_agent_context(
                unit, contract.interfaces, agent_id=agent_id, previous_error=previous_error
            )
            await self._agent_runner.run(context, execution.workspace.value)
        except Exception as exc:                 # el agente no completó la unidad
            attempts.append(UnitAttempt(level=level, agent_id=agent_id, passed=False,
                                        reason=f"{AGENT_FAILED_REASON}: {exc}", criterion_log=""))
            return UnitOutcome.failed(unit.id, f"{AGENT_FAILED_REASON}: {exc}", "", attempts)   # R2
        result = await self._criterion_verifier.verify(execution.workspace.value, unit.criterion)
        attempts.append(UnitAttempt(level=level, agent_id=agent_id, passed=result.passed,
                                    reason=None if result.passed else CRITERION_FAILED_REASON,
                                    criterion_log=result.log))                                 # R27
        if result.passed:
            return await self._deliver(execution, contract, unit, result, attempts)            # R28
        await self._publish_criterion_failed(execution, unit, result)                          # #5 R32
        if is_interface_failure(result.exit_code):                                             # R23, R24
            return await self._escalate(execution, contract, unit,
                                        INTERFACE_BROKEN_REASON, result.log, attempts)
        if self._global_retries >= self._repair_global_budget:                                 # R18
            return await self._escalate(execution, contract, unit,
                                        GLOBAL_BUDGET_EXHAUSTED_REASON, result.log, attempts)
        if budget_exhausted(attempts, self._repair_budget):                                    # R16
            return await self._escalate(execution, contract, unit,
                                        BUDGET_EXHAUSTED_REASON, result.log, attempts)
        decision = await self._next_repair(execution, contract, unit, attempts, agent_id)
        if decision is None:                                                                   # R26
            return await self._escalate(execution, contract, unit,
                                        REPAIR_UNAVAILABLE_REASON, result.log, attempts)
        level, agent_id, previous_error = decision
        self._global_retries += 1                                                              # R17
        await self._publish_unit_repaired(execution, unit, level, agent_id)                    # R29
```

`_next_repair` decide el nivel (la decisión, pura; la lectura, por puertos):

```python
async def _next_repair(self, execution, contract, unit, attempts, current_agent_id):
    """Decide el siguiente intento: N1 con el mismo agente, N2 con otro, N3 recomponiendo."""
    if next_level(attempts) == RETRY_WITH_CONTEXT:              # primer reintento (R4, R5, R12)
        return (RETRY_WITH_CONTEXT, current_agent_id, attempts[-1].criterion_log)
    required = await self._required_profile(contract)           # TaskReader → None si no hay tarea
    profile = await self._agent_profile(current_agent_id)       # AgentCatalog
    if required is None or profile is None:
        return None                                            # R26
    level = unit_level(required, profile)                       # R7
    tried = {attempt.agent_id for attempt in attempts}          # R8
    candidate = next_best_agent(required, level, await self._team_agents(contract), tried)
    if candidate is not None:
        return (CHANGE_AGENT, candidate.id, attempts[-1].criterion_log)         # R6
    try:
        recomposed = recompose_unit(required, level, await self._catalog_agents())
    except UncoveredHardArchetypeError:                         # nadie cubre el hard (R11)
        return None
    if recomposed is None:
        return None                                            # R11
    return (RECOMPOSE_UNIT, recomposed.id, attempts[-1].criterion_log)          # R9, R10
```

Detalles que fijan el comportamiento sin ambigüedad:

- **El error real viaja en el contexto** (R5): el `previous_error` de cada reintento es el
  `criterion_log` del intento inmediatamente anterior. En el intento original es `None`.
- **El agente efectivo no toca el contrato** (R33): `agent_id` es local al bucle; `unit.agent_id`
  sigue siendo el declarado y `_deliver` (que reutiliza `DeliverUnit` de la #4) entrega la unidad
  igual, porque la propiedad es de la **unidad**, no del agente.
- **La reserva no se repite** (R3): se hizo antes de entrar en el bucle y sigue vigente en los
  reintentos.
- **`tried`** son los agentes **ya probados** en esta unidad (el original y los de los reintentos), no
  los del contrato entero: dos unidades distintas pueden probar el mismo agente.
- **Los reintentos no se persisten uno a uno**: los intentos viajan con el resultado de la unidad
  (§2.6). `commit_fn` se sigue llamando tras cada unidad, como en la #5 (R30 de la #5).
- **El techo global es de la ejecución**: `self._global_retries` es un contador en memoria que suma
  los reintentos de todas las unidades; al alcanzar el techo, la unidad en curso escala (R18). Se
  **reinicia al principio de `execute`** (no en el constructor): una misma instancia que ejecutara dos
  ejecuciones no puede heredar el gasto de la anterior.
- **`_escalate`** construye `UnitOutcome.escalated(...)`, publica `UnitEscalated` (R30) y devuelve el
  resultado; el `break` de `execute` para la ejecución (R19) y el `finally` la cierra con
  `finish()` → `escalada` (R20).
- **`_deliver`** es la rama de éxito: llama a `DeliverUnit` (#4), publica `UnitDelivered` como siempre
  (R31 de la #5) y devuelve `UnitOutcome.delivered(unit.id, result.log, attempts)` (R28).
- **`_required_profile` y `_agent_profile`** devuelven `None` (nunca lanzan) si el puerto no está
  cableado, si la tarea no existe o si el agente no está en el catálogo: en ese caso la reparación
  **no se inventa** y la unidad escala (R26). Es el mismo criterio que la #5 con los adaptadores
  opcionales, pero fallando **hacia el humano** en vez de hacia el silencio.

## 6. Infraestructura

### 6.1 Persistencia — una columna más

| Tabla | Cambio | Por qué |
|---|---|---|
| `execution_outcomes` | `attempts` JSON, `nullable=False`, por defecto `[]` | Los intentos son parte del resultado y se insertan **con él**: una fila, un `INSERT`, sin read-modify-write |

Los estados nuevos no necesitan columna: `status` ya es `String(16)` y `"escalada"` cabe. El `UNIQUE
(execution_id, unit_id)` de la #5 sigue dando «un resultado por unidad».

```python
# infrastructure/persistence/models.py — ExecutionOutcomeModel
attempts: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
```

### 6.2 Repositorio

```python
# infrastructure/repositories/execution_repository.py
def _outcome_model(...) -> ExecutionOutcomeModel:
    # attempts=[{"level": ..., "agent_id": ..., "passed": ..., "reason": ..., "criterion_log": ...}]
    #   por cada UnitAttempt del resultado

async def _load_outcomes(...) -> list[UnitOutcome]:
    # reconstruye cada UnitOutcome con sus UnitAttempt, en el orden en que se registraron
```

El resto (`save`, `find_by_id`, `mark_running`, `record_outcome`, `finish`) no cambia: las
transiciones guardadas y el orden por `position` siguen igual.

### 6.3 Adaptador del catálogo

```python
# infrastructure/adapters/agent_catalog_adapter.py
class AgentCatalogAdapter(AgentCatalog):
    """Delega en el repositorio de agentes del módulo agents."""

    def __init__(self, session: AsyncSession) -> None:
        self._repo = SQLAlchemyAgentRepository(session)

    async def find_by_id(self, agent_id: str) -> Agent | None: ...
    async def list_agents(self) -> list[Agent]: ...
```

Calcado de `teams/infrastructure/adapters/agent_catalog_adapter.py`. Es el único fichero nuevo de la
feature que toca la base de datos, y vive en `infrastructure/adapters/` (C8).

### 6.4 El runner lleva el error anterior

`LlmAgentRunner._context_payload` añade la clave del reintento **solo cuando existe**:

```python
{"unidad": {...}, "interfaces": [...], "intento_anterior": {"error": context.previous_error}}
```

No cambia ni el número de llamadas (sigue siendo **una** por intento, R12 de la #5), ni el esquema de
la respuesta, ni el `response_format`.

### 6.5 Migración y configuración

`alembic/versions/0004_rectificacion.py`, `revision = "0004_rectificacion"`,
`down_revision = "0003_ejecucion"`:

```python
def upgrade() -> None:
    op.add_column(
        "execution_outcomes",
        sa.Column("attempts", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
    )

def downgrade() -> None:
    op.drop_column("execution_outcomes", "attempts")
```

El `server_default` es necesario para añadir una columna `NOT NULL` a una tabla con filas (los
resultados de la #5); no se declara en el modelo, así que `alembic check` (que no compara *server
defaults*) sigue limpio.

```python
# config/settings.py
execution_repair_budget: int = 2              # EXECUTION_REPAIR_BUDGET
execution_repair_global_budget: int = 6       # EXECUTION_REPAIR_GLOBAL_BUDGET
```

`.env.example` documenta las dos con su porqué («2 reintentos por unidad», «techo global de
reintentos de una ejecución»). `main.py` pasa los dos valores a `RunExecution`; los valores por
defecto del constructor solo existen para los tests.

## 7. Presentación

### 7.1 Wiring

```python
# main.py — dentro de _build_run_execution_fn
task = RunExecution(
    ...,
    task_reader=TaskReadAdapter(session),
    agent_catalog=AgentCatalogAdapter(session),
    repair_budget=settings.execution_repair_budget,
    repair_global_budget=settings.execution_repair_global_budget,
)
```

`TaskReadAdapter` y `SQLAlchemyAgentRepository` ya existen: la feature **no** crea adaptadores de
modelo ni de shell, y no toca los routers.

### 7.2 La respuesta de `GET /api/v1/executions/{execution_id}`

```python
class UnitAttemptResponse(BaseModel):
    level: str
    agent_id: str
    passed: bool
    reason: str | None
    criterion_log: str

class UnitOutcomeResponse(BaseModel):
    unit_id: str
    status: str
    reason: str | None
    criterion_log: str
    attempts: list[UnitAttemptResponse] = Field(default_factory=list)   # campo NUEVO
```

**Cambio declarado y justificado** (es el único que toca el contrato HTTP):

- **Qué se añade:** un campo `attempts` (lista de intentos) dentro de cada unidad de la respuesta de
  `GET /api/v1/executions/{execution_id}`, y los valores `escalada` en los campos `status` ya
  existentes de la ejecución y de la unidad escalada.
- **Por qué es necesario:** el criterio de aceptación «el resultado de la unidad registra los intentos
  realizados y el motivo de cada uno» y el «para y **avisa** con el estado y el motivo» (§8.5) solo se
  cumplen si el motivo de la escalada y los intentos son **consultables**. `POST /api/v1/executions`
  devuelve `202` antes de que nada ocurra, así que la consulta es la única salida.
- **Por qué no rompe el contrato:** no se quita ni se renombra ningún campo, no cambia ningún tipo ni
  ninguna ruta ni ningún método; `attempts` tiene valor por defecto (una ejecución sin intentos
  responde `[]`, que es lo que responde hoy una ejecución de la #5) y `status` es un `str` que ya
  admitía valores nuevos (`pendiente`, `en_curso`, `completada`, `fallida`). Un consumidor que ignore
  `attempts` y trate `escalada` como un estado más sigue funcionando.
- **Alternativa descartada:** devolver los intentos en un endpoint nuevo
  (`GET /api/v1/executions/{id}/attempts`). Descartada: añadiría una ruta al contrato HTTP congelado
  (R41) para un dato que es parte del resultado de la unidad y que siempre se pide junto a él (§11.5).

El schema es el mismo para `POST /api/v1/executions` y para el `GET`: el `POST` devuelve la ejecución
recién creada, que todavía no tiene resultados, así que su lista de unidades va vacía y el campo nuevo
no cambia nada de lo que ya devolvía.

`openapi.yaml` se regenera (C24).

## 8. Trazabilidad con los criterios de aceptación de `feature_list.json`

| Criterio de aceptación | Requirements |
|---|---|
| Una unidad cuyo criterio falla se reintenta con el log del criterio en el contexto (N1) | R1, R4, R5, R27 |
| Si N1 no arregla, se cambia de agente al siguiente mejor candidato del score (N2) | R6, R7, R8, R12, R13 |
| Si nadie cubre el nivel, se recompone esa unidad (N3) | R9, R10, R13 |
| El presupuesto es de 2 reintentos por unidad; al agotarse la unidad queda escalada y la ejecución para y avisa con el estado y el motivo | R15, R16, R17, R18, R19, R20, R21, R30, R43 |
| Se repara por unidad: las unidades ya entregadas no se vuelven a tocar | R33, R34, R35 |
| Un fallo de interfaz no se reintenta: escala al humano directamente | R23, R24, R25 |
| El resultado de la unidad registra los intentos realizados y el motivo de cada uno | R27, R28, R31, R32, R42 |
| El contrato HTTP existente no cambia | R41, R42, R43 |

## 9. Dependencias con las features #4 y #5

Esta feature **da por hechos** los artefactos de la #4 (`Contract` con `units`, `interfaces`,
`member_ids`, `find_unit`; `Unit` con `agent_id`, `artifact_paths()`, `status`; `Artifact`,
`ArtifactStatus`, `UnitStatus`, `InterfaceDeclaration`, `ContractRepository`, `ReserveArtifact`,
`DeliverUnit`, `UnitDelivered`, `ArtifactReserved`, `DuplicateUnitError`, `ContractNotFoundError`,
`ArtifactNotOwnedError`, la migración `0002_contrato`) y los de la #5 (`Execution`, `UnitOutcome` con
sus motivos, `ExecutionStatus`, `OutcomeStatus`, `WorkspacePath`, `AgentContext`,
`build_agent_context`, `resolve_artifact_path`, `AgentRunner`, `CriterionVerifier`,
`ExecutionRepository`, `CriterionResultDTO`, `AgentRunDTO`, `ExecutionDTO`, `UnitOutcomeDTO`,
`RunExecution`, `CriterionFailed`, `ExecutionFinished`, `LlmAgentRunner`,
`ShellCriterionVerifier`, `LaunchExecution`, `GetExecution`, la migración `0003_ejecucion` y la
configuración `execution_workspace_root` / `execution_criterion_timeout_seconds`).

Los nombres de esta spec se han **comprobado contra el código ya escrito** en el repositorio
(`run_execution.py`, `unit_outcome.py`, `execution.py`, `outcome_status.py`, `agent_context.py`,
`agent_context_builder.py`, `execution_repository.py`, `models.py`, `schemas.py`, `deps.py`,
`main.py`, `settings.py`, `teams/domain/services/{affinity,composition}.py`,
`agents/infrastructure/repositories/agent_repository.py`). Si el implementer encuentra una
desviación, ajusta la llamada **sin cambiar el diseño** y lo documenta en
`progress/impl_rectificacion.md`.

Cosas de la #5 que esta feature **necesariamente** modifica (siempre **añadiendo**, §3):
`outcome_status.py`, `execution_status.py`, `agent_context.py`, `unit_outcome.py`, `execution.py`,
`agent_context_builder.py`, `exceptions/execution.py`, `execution_dto.py`, `run_execution.py`,
`models.py`, `execution_repository.py`, `llm_agent_runner.py`, `schemas.py`, `main.py`,
`settings.py`.

## 10. Tests (por capa)

| Fichero | Qué fija | Requirements |
|---|---|---|
| `tests/execution/test_domain/test_unit_attempt.py` | Los cuatro niveles y el rechazo del resto; agente vacío rechazado; un intento que pasa no lleva motivo; uno que falla exige motivo no vacío; el VO es inmutable | R27 |
| `tests/execution/test_domain/test_repair_rules.py` | `is_interface_failure(2)` sí y `(0)`, `(1)`, `(3)` no; `retries_used` / `budget_exhausted` con presupuesto 2; `next_level` N1 → N2; `unit_level` con el ejemplo de §4.6 (empate resuelto hard → medium → soft); `next_best_agent` ordena por cobertura del nivel, excluye los probados y devuelve `None` si nadie cubre; `recompose_unit` usa la composición de `teams`, devuelve `None` si no asigna a ese nivel y propaga `UncoveredHardArchetypeError` si nadie cubre el `hard`; **pureza** (`inspect.iscoroutinefunction` es `False`, sin `sqlalchemy`/`httpx`/`structlog`/`logging`) y **reutilización** (el módulo importa `teams.domain.services.affinity` y `composition` y no define pesos ni pares de arquetipos) | R7, R8, R9, R10, R11, R12, R13, R14, R25 |
| `tests/execution/test_domain/test_unit_outcome.py` (**ampliar**) | Una unidad `escalada` exige motivo (`EmptyEscalationReasonError`); el resultado lleva sus intentos y los conserva; `entregada` sigue sin motivo | R21, R22, R27, R28 |
| `tests/execution/test_domain/test_execution_status.py` (**ampliar**) | `escalada` es un estado válido de la ejecución y del resultado; el resto se rechaza | R20 |
| `tests/execution/test_domain/test_execution_entity.py` (**ampliar**) | `finish` da `escalada` si alguna unidad escaló (y manda sobre `fallida` y sobre `completada`); `escalated_unit_ids()`; las unidades sin resultado no rompen el cierre | R19, R20 |
| `tests/execution/test_domain/test_agent_context.py` (**ampliar**) | El contexto lleva `previous_error` cuando lo hay y `None` cuando no; `build_agent_context` acepta un agente efectivo distinto del declarado **sin tocar la unidad**; sigue sin llevar nada de las otras unidades | R5, R33 |
| `tests/execution/test_domain/test_execution_events.py` (**ampliar**) | `UnitRepaired` (nivel y agente) y `UnitEscalated` (motivo) con su `event_type` y su payload | R29, R30 |
| `tests/execution/test_use_cases/test_run_execution.py` (**ampliar**) | Con `FakeAgentRunner`, `FakeCriterionVerifier`, un `FakeTaskReader`, un `FakeAgentCatalog` y repositorios en memoria: el criterio en rojo se reintenta **una vez** con el **mismo** agente y el log anterior en el contexto (R1, R4, R5); el segundo reintento cambia de agente al siguiente candidato del score (R6, R7, R8, R12); sin candidato, recompone la unidad (R9, R10); dos reintentos agotados → `escalada` con el motivo del presupuesto, la ejecución `escalada`, **las unidades restantes sin procesar** y `UnitEscalated` (R16, R19, R20, R21, R30); el techo global agotado escala con su motivo (R17, R18); un criterio que sale con `2` escala **sin ningún reintento** y sin `UnitRepaired` (R23, R24, R25); sin perfil requerido o sin catálogo escala con el motivo de reparación imposible (R26); los artefactos se reservan **una** vez por unidad (R3); un fallo del agente, un artefacto no libre y una dependencia no entregada **no** se reintentan (R2); la unidad entregada tras reparar registra sus intentos y el motivo de cada uno (R27, R28); las unidades ya entregadas no se vuelven a pedir ni a verificar (R34, R35); `UnitRepaired` en cada nivel aplicado (R29); al terminar, las unidades y las interfaces del contrato siguen **exactamente** como estaban (R33). Todos con fakes: sin red y sin procesos | R1–R12, R15–R30, R33, R34, R35, R38 |
| `tests/execution/test_infrastructure/test_execution_repository.py` (**ampliar**) | `save` + `find_by_id` reconstruyen el agregado con los **intentos** de cada unidad (nivel, agente, si pasó y motivo) en su orden; una unidad `escalada` sobrevive al viaje de ida y vuelta; el `UNIQUE` sigue rechazando el segundo resultado | R32 |
| `tests/execution/test_infrastructure/test_agent_catalog_adapter.py` | SQLite in-memory: `find_by_id` devuelve el agente con su perfil y `None` si no está; `list_agents` devuelve el catálogo | R40 |
| `tests/execution/test_infrastructure/test_llm_agent_runner.py` (**ampliar**) | `httpx.MockTransport` (**sin red**): con `previous_error` el cuerpo de la petición lo lleva; sin él, no aparece; sigue siendo **una** petición por intento | R5 |
| `tests/execution/test_presentation/test_executions_routes.py` (**ampliar**) | `GET /api/v1/executions/{id}` → 200 con el campo `attempts` de cada unidad (nivel, agente, si pasó, motivo) y con `escalada` en los estados; el router sigue declarando **solo** `GET` y `POST` | R31, R41, R42, R43 |
| `tests/layout/test_execution_scope.py` (**sin cambios**) | Sigue cubriendo R36 y R37: el dominio y la aplicación de `execution` no importan red, procesos ni adaptadores de modelo, los únicos ficheros que hacen IO están en `infrastructure/adapters/` y los comandos de `application/commands/` siguen siendo los cuatro (esta feature **no** añade comandos) | R36, R37 |
| `tests/layout/test_http_contract.py` (**sin cambios**) | `EXISTING_PAIRS` intacto y `/api/v1/executions` con **exactamente** `POST` y `GET /{execution_id}`: no hay rutas nuevas | R41 |
| `tests/layout/test_layer_dependencies.py` (**sin cambios**) | El dominio de `execution` sigue sin frameworks, sin logging y sin capas externas (importar el `domain/` de `teams` sí está permitido y es lo que pide R13) | R36 |

## 11. Alternativas descartadas

1. **Reparar el proyecto entero** (volver a componer el equipo y re-ejecutar todas las unidades cuando
   una falla). Descartada por §8.4, que es la regla de oro de esta feature y la respuesta directa al
   problema original (la IA cambiaba el código en cada iteración y lo hacía más ilegible): tirar el
   trabajo bueno y volver a escribirlo es exactamente lo que no se quiere. Se repara la unidad.
2. **Sacar el bucle a un caso de uso propio** (`RepairUnit` en `application/commands/`). Descartada:
   necesitaría los mismos seis colaboradores que `RunExecution` (reserva, entrega, runner, verificador,
   bus y `commit_fn`) y el registro del resultado lo hace la ejecución; separarlo obligaría a pasar el
   `Execution` y el `Contract` entre dos objetos sin ganar ninguna frontera. Además añadiría un quinto
   comando y obligaría a tocar `tests/layout/test_execution_scope.py`, cuyo test existe justo para que
   los comandos no crezcan sin querer.
3. **Guardar los intentos en una tabla propia** (`execution_attempts`). Descartada: un intento no
   tiene vida propia —no se consulta ni se filtra por separado, siempre se lee con su resultado— y la
   columna `JSON` se inserta en el **mismo** `INSERT` que el resultado, así que no hay el
   read-modify-write que en la #5 hizo descartar la columna JSON para los resultados. Una tabla más
   sería un `JOIN` y un modelo más para el mismo dato.
4. **Detectar la interfaz rota comparando la firma declarada con el contenido del artefacto.** Es la
   lectura literal de §8.1 («A entregó una firma distinta de la declarada»), pero exige que el runner
   devuelva el contenido de los ficheros (un cambio de contrato del puerto `AgentRunner`), un lector de
   artefactos del workspace (IO nueva) y una heurística de texto (¿basta con que el símbolo aparezca
   en el fichero?) que da falsos positivos y falsos negativos. Descartada por eso: el criterio ya es el
   comando que mira el workspace (§8.2) y su código de salida es el canal que el proyecto ya usa para
   decidir. Si el humano prefiere la comprobación estructural, el cambio es local (una constante y una
   rama del bucle).
5. **Un endpoint nuevo para los intentos** (`GET /api/v1/executions/{id}/attempts`). Descartada: añade
   una ruta al contrato HTTP congelado para un dato que siempre se pide junto al resultado de la
   unidad. §7.2 explica el campo añadido.
6. **Un estado `escalada` de la unidad dentro de `fallida`** (una `fallida` con un motivo especial).
   Descartada: «para y avisa» (§8.5) exige distinguir «esta unidad no se pudo hacer» de «esta unidad
   espera una decisión humana», y el estado es lo único que un consumidor puede comprobar sin leer el
   texto del motivo. Lo mismo para la ejecución.
7. **Un puerto nuevo para la afinidad o para la composición.** Descartada: `teams/domain/services/` ya
   son funciones **puras** y el `architecture.md` permite explícitamente que un dominio importe el
   `domain/` de otro módulo (es el «vocabulario de dominio compartido»). Meterlas detrás de un puerto
   las haría peores (habría que serializar `RequiredProfile` y `AgentProfile`) y sería el camino más
   corto a reimplementar la afinidad, que es justo lo que R14 prohíbe.
8. **Recalcular el score completo del equipo** (`compose_team` sobre el catálogo) también en N2.
   Descartada: N2 pide «el **siguiente mejor candidato del score**» (§8.3), es decir, el siguiente en
   la lista que ya se evaluó para esa tarea; volver a componer el equipo entero en N2 haría lo mismo
   que N3 y borraría la diferencia entre los dos niveles (barato y caro). N3 queda para cuando el
   score no deja candidato.
9. **Reintentar también el fallo del agente y la dependencia bloqueada.** Descartada: el agente que no
   responde es un fallo técnico (la #5 ya lo registra y sigue con el plan) y la dependencia bloqueada
   no la arregla reintentar la unidad dependiente —la arregla la unidad de la que depende, que ya
   tiene su propio bucle—. Reintentarlos gastaría presupuesto sin cambiar nada (R2).
10. **Contar el techo global en euros o en tokens.** Descartada: el sistema no mide coste hoy; el
    reintento es la unidad de gasto que sí controla (un reintento = una llamada al modelo). Cuando
    exista medición de coste, el techo se cambia de magnitud sin tocar el bucle.
11. **Liberar la reserva de los artefactos de una unidad escalada.** Descartada: la reserva es
    propiedad aplicada (§7.5) y liberarla dejaría que otro proceso escribiera encima del trabajo de una
    unidad que está esperando una decisión humana. La unidad escalada deja sus artefactos `reservado`,
    como ya hacía la #5 con una unidad fallida, y el humano decide.

## 12. Riesgos y notas para el implementer

- **La firma de `build_agent_context`** gana dos parámetros opcionales al final: las llamadas de la
  #5 (`build_agent_context(unit, contract.interfaces)`) siguen siendo válidas y sus tests siguen
  verdes. No cambiar el orden de los parámetros existentes.
- **La reserva es por unidad.** Si el bucle vuelve a reservar en un reintento, el test de R3 se pone
  rojo con `ArtifactAlreadyReservedError`; es la señal de que el reintento se está implementando como
  una ejecución nueva.
- **El contrato no se copia.** El agente efectivo viaja como parámetro del contexto; nunca
  `dataclasses.replace(unit, agent_id=...)`, porque la copia comparte la lista de artefactos.
- **`UnitOutcome` es `frozen=True` con `attempts` con `default_factory`**: los intentos se construyen
  **antes** de crear el resultado, y el resultado no se retoca después.
- **`execute` para la ejecución con un `break`**, no con un `raise`: el `finally` que cierra la
  ejecución y publica `ExecutionFinished` tiene que seguir ejecutándose (R19, R20).
- **El test de alcance** (`tests/layout/test_execution_scope.py`) afirma que los comandos de
  `application/commands/` son exactamente cuatro, que el único adaptador de `execution` que usa red es
  `llm_agent_runner.py` y que ninguno lanza procesos: esta feature **no** debe romperlo. El adaptador
  nuevo (`agent_catalog_adapter.py`) usa SQLAlchemy, que no está en ninguna de las dos listas.
- **`openapi.yaml`** se regenera con `python scripts/export_openapi.py` (C24) y `alembic upgrade head`
  + `alembic check` tienen que terminar en verde (C23), como en las features anteriores.

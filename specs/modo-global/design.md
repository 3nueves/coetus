# Design — Feature #13 `modo-global`

> El reparto global es **el modo local en bucle** (`docs/proyecto-coetus.md` §6.4). La composición de
> una tarea ya existe, es **pura** y no se toca: `teams/domain/services/composition.py`
> (`compose_team`) y `teams/domain/services/affinity.py` (afinidad con descuento, cobertura por nivel y
> puntuación del equipo). Lo único nuevo es **el bucle** que reparte el backlog y **la reserva** de
> agentes entre tareas.
>
> Tres decisiones mandan en todo el diseño:
>
> 1. **El bucle es de aplicación, la decisión de composición no se duplica.** El bucle vive en
>    `teams/application/` y llama a `compose_team`; no recalcula afinidad ni cobertura.
> 2. **El reparto parcial se informa, no se disimula.** Una tarea que no se puede colocar sale en el
>    resultado **con su motivo** y el reparto de las demás sigue.
> 3. **Nada cambia fuera del módulo `teams`** (salvo leer y escribir el catálogo de `agents` a través
>    de puertos locales). El contrato HTTP existente queda congelado: el endpoint se **añade**.

## 1. El problema, en una frase

Hoy `POST /api/v1/teams/compose` compone **una** tarea y no sabe nada de las demás: dos tareas que
necesitan al mismo agente pueden recibir el mismo equipo, y no hay forma de repartir el backlog de
golpe. El modo global resuelve las dos cosas: **una operación, todas las tareas sin equipo**, con
**reserva exclusiva** de agentes y **clonado** solo cuando una tarea `must` se queda sin nadie libre.

## 2. Flujo de datos

```bash
Usuario (cliente HTTP)
   │  POST /api/v1/teams/assign          (sin cuerpo)
   ▼
teams/infrastructure/presentation/routes.py
   │  inyecta AssignTeams vía FastAPI Depends()
   ▼
teams/application/commands/assign_teams.py   (AssignTeams.execute)
   │  lee el backlog (puerto TaskBacklog) y los ids ya repartidos (puerto TeamRepository)
   │  lee el catálogo (puerto AgentCatalog)
   │  ORDENA el backlog (función pura del módulo)
   │  BUCLE: compose_team(required, agentes_libres) → reserva; clona si la tarea es must
   │  guarda cada equipo (TeamRepository) y cada clon (puerto AgentCloner)
   │  publica TeamComposed por cada equipo
   ▼
teams/application/dtos/assignment_dto.py
   │  AssignmentDTO + TaskAssignmentDTO + CloneDTO (reutiliza members/score/explicación)
   ▼
teams/infrastructure/presentation/schemas.py + routes.py
   │  200 AssignmentResponse
```

## 3. Archivos

### Nuevos

| Fichero | Qué es |
|---|---|
| `src/coetus/teams/application/interfaces/task_backlog.py` | Puerto `TaskBacklog` (ABC): leer el backlog con sus dependencias declaradas |
| `src/coetus/teams/application/interfaces/agent_cloner.py` | Puerto `AgentCloner` (ABC): registrar un clon en el catálogo |
| `src/coetus/teams/application/dtos/backlog_task.py` | `BacklogTask`: la tarea del backlog y sus dependencias declaradas |
| `src/coetus/teams/application/commands/assign_teams.py` | `AssignTeams` (caso de uso) + las funciones puras `order_backlog` y `plan_assignments` |
| `src/coetus/teams/application/dtos/assignment_dto.py` | `AssignmentDTO`, `TaskAssignmentDTO`, `CloneDTO` |
| `src/coetus/teams/infrastructure/adapters/backlog_adapter.py` | `BacklogAdapter`: delega en `SQLAlchemyTaskRepository` |
| `src/coetus/teams/infrastructure/adapters/agent_cloner_adapter.py` | `AgentClonerAdapter`: delega en `SQLAlchemyAgentRepository` |

### Modificados

| Fichero | Qué cambia |
|---|---|
| `src/coetus/teams/application/interfaces/team_repository.py` | Método nuevo `list_assigned_task_ids()` |
| `src/coetus/teams/infrastructure/repositories/team_repository.py` | Implementación de `list_assigned_task_ids()` |
| `src/coetus/teams/infrastructure/presentation/schemas.py` | `AssignmentResponse`, `TaskAssignmentResponse`, `CloneResponse` |
| `src/coetus/teams/infrastructure/presentation/routes.py` | `POST /assign` |
| `src/coetus/teams/infrastructure/presentation/deps.py` | `get_assign_teams()` |
| `openapi.yaml` | Regenerado (operación nueva) |
| `tests/layout/test_http_contract.py` | El par nuevo `("POST", "/api/v1/teams/assign")` |

**No cambian:** `main.py` (el router de `teams` ya está incluido y el `event_bus` ya está en
`app.state`), `domain/`, `config/`, `alembic/`, ni ningún otro módulo.

## 4. Puertos nuevos (y por qué nuevos)

```python
# src/coetus/teams/application/interfaces/task_backlog.py
class TaskBacklog(ABC):
    """Lee el backlog de tareas y sus dependencias declaradas."""

    @abstractmethod
    async def list_backlog(self) -> list[BacklogTask]: ...


# src/coetus/teams/application/interfaces/agent_cloner.py
class AgentCloner(ABC):
    """Registra en el catálogo los agentes clonados por el reparto global."""

    @abstractmethod
    async def save_clone(self, agent: Agent) -> None: ...
```

**Por qué puertos nuevos y no métodos nuevos en `TaskReader` y `AgentCatalog`.** Los puertos que ya
existen (`TaskReader.find_task`, `AgentCatalog.list_agents`) los implementan adaptadores y **fakes de
tests**; añadirles métodos abstractos obliga a tocar todo lo que los dobla (el fake de
`tests/teams/test_use_cases/test_compose_team.py`, el de `tests/execution/...`), es decir, a tocar
código de otras features para nada. Un puerto nuevo se implementa una vez y no rompe a nadie. Además,
cada puerto nuevo dice **para qué** existe: leer el backlog entero (no una tarea) y **escribir** en el
catálogo (algo que `teams` no hacía nunca).

`TeamRepository` **sí** gana un método, porque el dato es del propio módulo (`teams` es el dueño de la
tabla `teams`) y no hay ningún fake que lo implemente a mano (los tests usan `AsyncMock`):

```python
# src/coetus/teams/application/interfaces/team_repository.py
    @abstractmethod
    async def list_assigned_task_ids(self) -> set[str]: ...
```

```python
# src/coetus/teams/infrastructure/repositories/team_repository.py
    async def list_assigned_task_ids(self) -> set[str]:
        """Devuelve los identificadores de las tareas que ya tienen equipo."""
        stmt = select(TeamModel.task_id).distinct()
        result = await self._session.execute(stmt)
        return set(result.scalars().all())
```

## 5. El backlog y de dónde salen las dependencias

```python
# src/coetus/teams/application/dtos/backlog_task.py
@dataclass(frozen=True)
class BacklogTask:
    """Tarea del backlog y las tareas de las que depende."""

    task: Task
    dependencies: tuple[str, ...] = ()
```

```python
# src/coetus/teams/infrastructure/adapters/backlog_adapter.py
class BacklogAdapter(TaskBacklog):
    """Delega en el repositorio de tareas."""

    def __init__(self, session: AsyncSession) -> None:
        self._repo = SQLAlchemyTaskRepository(session)

    async def list_backlog(self) -> list[BacklogTask]:
        """Devuelve todas las tareas del backlog sin dependencias declaradas."""
        tasks = await self._repo.find_all()
        return [BacklogTask(task=task) for task in tasks]
```

**El hueco, dicho en voz alta.** `docs/proyecto-coetus.md` §5.3 promete `depende_de` en la salida del
clasificador, pero **hoy nadie lo emite**: `Task`, `TaskModel` y `LlmTaskClassifier` no tienen ese
campo. Añadirlo sería tocar `tasks` (dominio, persistencia, clasificador y una migración) — **fuera
del alcance de esta feature**. Por eso:

- El criterio de dependencias del orden (R12) se implementa **sobre lo que el backlog declare**:
  `BacklogTask.dependencies`.
- El adaptador de producción devuelve `dependencies=()` porque el dato no existe todavía. El día que
  `tasks` exponga `depende_de`, este adaptador lo rellena y **nada más cambia** (el orden ya está
  implementado y probado).
- Mientras nadie declare dependencias, el segundo criterio es un **no-op** y el orden sigue siendo
  determinista por criticidad, candidatos e identificador (R11, R13, R14, R17).

Es una costura explícita, no un requisito inventado: el criterio de aceptación pide ordenar por
dependencias y esta es la única forma de cumplirlo sin salirse del alcance.

**Qué tareas entran.** Todas las del backlog **menos** las que ya tienen equipo
(`team_repository.list_assigned_task_ids()`). No se filtra por `status` ni por `needs_review`: el
criterio es «sin equipo», y no se inventa ningún otro.

## 6. El orden del reparto (función pura)

```python
# src/coetus/teams/application/commands/assign_teams.py
CRITICITY_RANK = {"must": 0, "should": 1, "could": 2}


def candidate_count(required: RequiredProfile, agents: list[Agent]) -> int:
    """Cuenta los agentes que cubren el nivel hard requerido."""


def order_backlog(
    backlog: list[BacklogTask],
    candidate_counts: dict[str, int],
) -> list[BacklogTask]:
    """Ordena el backlog: criticidad, dependencias y menos candidatos primero."""
```

`order_backlog` es un **orden topológico estable** (Kahn) sobre el grafo de dependencias del backlog,
donde entre las tareas que ya se pueden repartir se elige siempre la menor por:

```
(CRITICITY_RANK[criticidad], candidate_counts[task_id], task_id)
```

Las tres claves del diseño, en orden, y la cuarta solo para que el orden sea **total**:

1. **Criticidad** (R11): `must` → `should` → `could`.
2. **Dependencias** (R12): una tarea no entra en el reparto hasta que han entrado las tareas de las
   que depende. Se lee como «lo que otros esperan, antes» (§6.4): el bloqueador reserva sus agentes
   primero y el dependiente no se los quita.
3. **Menos candidatos primero** (R13): lo más restringido se coloca antes, para que no se quede sin
   nadie por culpa de una tarea fácil.
4. **Identificador** (R14): desempate final, para que el orden no dependa del orden de la consulta.

Detalles decididos:

- **Ciclos** (R16): si el grafo tiene un ciclo, las tareas que no se pueden liberar se añaden al final
  **en el orden de la clave**, sin error y sin parar el reparto. Un ciclo de dependencias no está
  declarado como error en ningún sitio; lo que sí se exige es que el reparto ocurra y sea
  determinista.
- **El orden se calcula una sola vez** (R17), antes del bucle y sobre el **catálogo completo** (no
  sobre los agentes libres). Si el número de candidatos se recalculara en cada vuelta, el orden
  dependería del camino de reservas: sería determinista igual, pero dejaría de ser una propiedad de la
  tarea y sería mucho más difícil de explicar y de probar.
- **Candidato = agente que cubre el `hard`** (R15): `candidate_count` cuenta los agentes del catálogo
  cuyo `best_level_coverage(required, profile, "hard")[1]` es mayor que `NO_MATCH_SCORE`. Se cuenta con
  la función **pura que ya existe** (`teams/domain/services/affinity.py`); no se reimplementa nada.

## 7. El bucle: reserva exclusiva y clonado

```python
# src/coetus/teams/application/commands/assign_teams.py
@dataclass(frozen=True)
class AssignmentPlan:
    """Resultado del reparto de una tarea: su equipo, su clon o su motivo."""

    task: Task
    team: Team | None
    candidate_scores: list[CandidateScore]
    clone: Agent | None
    clone_source_id: str | None
    reason: str | None


def plan_assignments(
    ordered_backlog: list[BacklogTask],
    agents: list[Agent],
    now: datetime,
) -> list[AssignmentPlan]:
    """Reparte el backlog en orden, reservando agentes y clonando solo si la tarea es must."""
```

Algoritmo, por cada tarea en el orden ya calculado:

1. **Libres** = agentes del catálogo que no están en `taken` (la reserva del reparto). R19.
2. **¿Hay que clonar?** Solo si las tres cosas se cumplen (R20–R23):
   - la tarea es `must`,
   - **ningún libre** cubre su nivel `hard` (`candidate_count(required, free) == 0`), y
   - **alguien del catálogo** cubre ese `hard`.
   Si no se cumplen, no se clona: o se compone con los libres, o la tarea se devuelve con su motivo.
3. **Clon**: se copia el perfil del **mejor agente del catálogo original** que cubra el `hard`
   (`best_level_coverage(hard)` desc, `coverage` desc, `id` asc — el mismo orden que usa `compose_team`
   para el slot `hard`), con `id` nuevo y nombre `"{nombre} (clon {ordinal})"` (R24, R28). El clon
   entra en el catálogo efectivo y en los libres.
4. **Composición**: `compose_team(required, free)`. Si lanza `UncoveredHardArchetypeError`, la tarea
   **no se coloca**: se registra el motivo (el mensaje de la excepción, que nombra el arquetipo que
   falta) y se sigue con la siguiente tarea (R6, R7, R22).
5. **Reserva**: los `member_ids` del equipo elegido se añaden a `taken` (R18, R19). El clon es un
   agente **con identificador propio**, así que la exclusiva se mantiene sobre el original (R26).

Detalles decididos:

- **Como mucho un clon por tarea** (R27): el clon existe para cubrir el `hard` que falta, y con un
  agente que lo cubre el `compose_team` no puede volver a fallar por `hard`. No hay bucle de clonado.
- **El origen del clon es el catálogo original**, nunca un clon anterior: copiar un clon no añade
  capacidad (el perfil es idéntico) y encadenaría nombres. El ordinal cuenta los clones de **ese**
  origen dentro del reparto (1, 2, ...), así que dos clones del mismo perfil nunca se llaman igual.
- **El motivo es prosa** (`str(UncoveredHardArchetypeError)`), como los motivos de la ejecución
  (`BUDGET_EXHAUSTED_REASON` y compañía): el repo ya habla así y no se inventa un catálogo de códigos.
- **Sin cascada**: que una tarea no se coloque **no** cancela ni retrasa a las que dependen de ella.
  Ese comportamiento no está en el diseño y no se inventa.
- **Se publica `TeamComposed` por equipo compuesto** (R10), el mismo evento que publica el modo local,
  con el mismo payload (`team_id`, `task_id`, `member_ids`, `total_score`). No se crea ningún evento
  nuevo.
- **La exclusiva es la única política de este endpoint** (no hay bandera para desactivarla): el diseño
  la fija por defecto y la alternativa (clonar siempre) queda descartada (§11).

## 8. El DTO del resultado

```python
# src/coetus/teams/application/dtos/assignment_dto.py
@dataclass(frozen=True)
class CloneDTO:
    """Datos del clon que se usó para colocar una tarea must."""

    agent_id: str
    agent_name: str
    cloned_from_agent_id: str


@dataclass(frozen=True)
class TaskAssignmentDTO:
    """Reparto de una tarea: su equipo (con su porqué) o el motivo por el que no se pudo."""

    task_id: str
    task_title: str
    criticity: str
    team_id: str | None
    members: list[TeamMemberResult]
    score: TeamScoreResult | None
    explanation: TeamExplanation | None
    clone: CloneDTO | None
    reason: str | None


@dataclass(frozen=True)
class AssignmentDTO:
    """Resultado del reparto global: una entrada por tarea, en el orden del reparto."""

    assignments: list[TaskAssignmentDTO]
```

Decisiones:

- **Se reutiliza el DTO local.** Por cada tarea colocada, el caso de uso construye un `TeamResult`
  (`TeamResult.from_composition`) y de ahí saca `members`, `score` y `explanation`. Ni una línea nueva
  de puntuación ni de explicación: el modo global devuelve el modo local, tarea a tarea.
- **No se devuelven los candidatos evaluados.** El endpoint local los devuelve porque compone **una**
  tarea; en el global serían «todos los agentes × todas las tareas» en una sola respuesta. La
  respuesta global es un **resumen por tarea** y el detalle sigue viviendo en el modo local. Se
  documenta como decisión, no como olvido.
- **Sufijo `DTO` en las clases nuevas** (`docs/conventions.md`: «Clase (DTO) nueva → `PascalCase` +
  `DTO`»); los tipos que se reutilizan (`TeamMemberResult`, `TeamScoreResult`, `TeamExplanation`)
  conservan su nombre.
- **Dos listas en una**: `assignments` lleva una entrada por tarea, colocada o no. El orden de
  `assignments` **es** el orden del reparto (R8), así que el cliente puede leerlo de arriba abajo.
- `criticity` viaja porque es lo que explica por qué una tarea se repartió antes que otra.

## 9. Presentación

```python
# src/coetus/teams/infrastructure/presentation/routes.py
@router.post("/assign")
async def assign_teams(
    use_case: Annotated[AssignTeams, Depends(get_assign_teams)],
) -> AssignmentResponse:
    """Reparte todas las tareas sin equipo en una sola operación."""
    return AssignmentResponse.from_dto(await use_case.execute())
```

- **Sin cuerpo**: la operación no tiene parámetros; el backlog lo pone la base de datos y el orden lo
  pone el diseño. Un cuerpo opcional con dependencias o con una bandera de exclusiva sería
  «declaración» y el producto promete **cero declaración** (§3, decisión 2).
- **200**, como el modo local (`POST /compose`). No se crea un recurso único con `Location`: es una
  operación sobre muchos.
- `get_assign_teams` en `deps.py` cablea `BacklogAdapter(session)`, `AgentCatalogAdapter(session)`,
  `AgentClonerAdapter(session)`, el `SQLAlchemyTeamRepository` de la petición y
  `request.app.state.event_bus` (igual que `get_compose_team`). **`main.py` no cambia.**
- Schemas: `AssignmentResponse`, `TaskAssignmentResponse`, `CloneResponse`, reutilizando
  `TeamMemberResponse` y `TeamScoreResponse` que ya existen.

**Nota para el `implementer`:** este `POST` es una operación que **muta** estado. Cuando se implemente
la feature #12 `auth-api` (hoy `spec_ready`), su test parametrizado exigirá la cabecera `X-API-Key` en
**todos** los `POST` bajo `/api/v1/`, incluido este. No hay que adelantarlo aquí: esta feature no toca
la autenticación.

## 10. Capas y pureza

| Capa | Qué cambia |
|---|---|
| `teams/application/interfaces/` | `TaskBacklog`, `AgentCloner` (nuevos) y `list_assigned_task_ids` en `TeamRepository` |
| `teams/application/dtos/` | `BacklogTask`, `AssignmentDTO` y compañía |
| `teams/application/commands/` | `AssignTeams` + `order_backlog` y `plan_assignments` (puras) |
| `teams/infrastructure/adapters/` | `BacklogAdapter`, `AgentClonerAdapter` |
| `teams/infrastructure/repositories/` | `list_assigned_task_ids` |
| `teams/infrastructure/presentation/` | Ruta, schemas y dep nueva |
| `teams/domain/`, `agents/`, `tasks/`, `execution/`, `shared/`, `config/`, `main.py`, `alembic/` | **Nada** |

- **`domain/` no se toca** (R31): la afinidad y la composición se usan tal cual. El bucle es de
  aplicación, como permite el encargo, y las dos funciones puras nuevas viven **en el módulo del
  comando** para no inventar una carpeta `application/services/` que `docs/architecture.md` no tiene.
- **Sin red y sin procesos** (R32): el reparto global es aritmética (el mapa de coste de §4.2: repartir
  y no pisarse es **No LLM**). Un test de layout comprueba que ningún fichero de `domain/` ni
  `application/` de `teams` importa `httpx` ni `subprocess`.
- **Sin migración** (R33): el clon es una **fila nueva en `agents`** con las mismas columnas
  (`id`, `name`, `hard`, `medium`, `soft`, `created_at`, `updated_at`), y el equipo una fila nueva en
  `teams`. No hay columna, tabla ni tipo nuevos: `alembic/env.py` ya importa los modelos de todos los
  módulos y `alembic check` sale 0 sin tocar nada.
- **El contrato HTTP existente no cambia** (R34): `POST /api/v1/teams/assign` es un par
  (método, ruta) **nuevo**. `tests/layout/test_http_contract.py` mantiene congelado el conjunto
  existente de `agents`/`tasks`/`teams` y gana un conjunto nuevo con el par de `assign`, con el mismo
  patrón que ya usa para `/api/v1/contracts` y `/api/v1/executions` (`EXPECTED_EXECUTION_PAIRS`).
  `openapi.yaml` se regenera con `python scripts/export_openapi.py` y queda idempotente (R35).

## 11. Alternativas descartadas

1. **Reimplementar la afinidad y la cobertura dentro del bucle global.** Descartada: es justo lo que
   el encargo prohíbe y lo que haría que los dos modos divergieran. El global llama a `compose_team`.
2. **Clonar siempre que un agente esté ocupado (sin exclusiva).** Descartada: el diseño fija
   «exclusiva por defecto» porque **el límite es el dinero** (§6.5), y clonar duplica el gasto de
   ejecución. Clonar queda como escape para lo que no puede esperar (`must`).
3. **Una bandera `exclusive: false` en el cuerpo de la petición.** Descartada (YAGNI): el diseño ya
   elige la política, y una bandera de dos estados obliga a probar y documentar dos repartos completos
   para un caso que nadie ha pedido.
4. **Orden estrictamente lexicográfico `(criticidad, dependencias, candidatos)` sin orden
   topológico.** Descartada: para ordenar por «dependencias» haría falta primero un orden base, así
   que el criterio quedaría circular; y con la criticidad como clave primaria estricta, una dependencia
   `must` de una tarea `could` se repartiría **después** de su bloqueador y le quitaría el agente. El
   orden topológico estable cumple las dos cosas a la vez: la criticidad decide **entre las tareas que
   ya se pueden repartir** y la dependencia es una **restricción**, no una sugerencia.
5. **Recalcular el número de candidatos en cada vuelta (sobre los agentes libres).** Descartada: hace
   el orden dependiente del camino de reservas — más difícil de explicar, de reproducir y de probar —
   sin ganar nada. El orden es una propiedad del backlog y del catálogo, y se calcula una vez.
6. **Contar candidatos con una fórmula nueva (p. ej. agentes con `coverage > 0`).** Descartada: la
   cobertura del `hard` ya está definida, es pura y es la que decide si una tarea se puede colocar.
   Se cuenta con `best_level_coverage`, la misma función que usa `compose_team`.
7. **Añadir `depende_de` a `Task`, a `TaskModel` y al clasificador en esta feature.** Descartada: el
   módulo `tasks` está fuera del alcance declarado y añadir una columna obligaría a una migración. La
   costura (`BacklogTask.dependencies`) deja el orden listo sin tocar `tasks` (§5).
8. **Añadir `list_backlog` a `TaskReader` y `save_agent` a `AgentCatalog`.** Descartada: obliga a
   tocar los fakes de tests de otras features para nada, y mezcla «leer una tarea» con «leer el
   backlog» y «leer el catálogo» con «escribir en el catálogo». Puertos nuevos, cada uno con un
   propósito.
9. **Devolver los candidatos evaluados por tarea.** Descartada: multiplica el tamaño de la respuesta
   (agentes × tareas) sin que nadie los haya pedido; el detalle sigue en el endpoint local.
10. **Devolver 207/202 o un recurso «reparto» persistido.** Descartada: no hay ninguna entidad
    «reparto» en el diseño (el estado que se guarda son los equipos, tarea a tarea) y un estado nuevo
    sería una invención con migración. 200 con el resultado por tarea es lo que pide el criterio.
11. **Una excepción nueva para «no se pudo colocar».** Descartada: el reparto parcial **no es un
    error**, es un resultado (el encargo: «el reparto parcial se informa, no se disimula»). La
    excepción de dominio que ya existe (`UncoveredHardArchetypeError`) se captura **dentro** del bucle
    y se convierte en el motivo de esa tarea; fuera del bucle sigue siendo un 409 (modo local).
12. **Un evento nuevo `BacklogAssigned`.** Descartada: `TeamComposed` ya describe el hecho y ya hay
    suscriptores del modo local. Un evento nuevo sin consumidor es deuda.

## 12. Tests (por fichero)

| Fichero | Qué fija | Requirements |
|---|---|---|
| `tests/teams/test_use_cases/test_assign_teams.py` (**nuevo**) | El orden del reparto (criticidad, dependencias, menos candidatos, desempate por id, ciclo y cálculo único), el reparto en bucle con fakes (una entrada por tarea, equipos guardados, eventos publicados, orden de la respuesta), la exclusiva, el clonado (solo `must`, un clon por tarea, ordinal, clon ≠ original) y el reparto parcial con motivos | R1, R2, R4–R29 |
| `tests/teams/test_presentation/test_teams_assign_routes.py` (**nuevo**) | El endpoint de punta a punta contra la app real con un caso de uso falso: 200 con el reparto, la tarea no colocada con su motivo, el clon en la respuesta y el reparto vacío | R1, R5, R6, R8, R25 |
| `tests/teams/test_infrastructure/test_team_repository.py` (**ampliar**) | `list_assigned_task_ids` (SQLite in-memory): los ids de las tareas que ya tienen equipo, sin repetir | R2 |
| `tests/teams/test_infrastructure/test_backlog_adapter.py` (**nuevo**) | El adaptador devuelve todas las tareas del backlog con `dependencies=()` mientras `tasks` no las declare | R3, R12 |
| `tests/teams/test_infrastructure/test_agent_cloner_adapter.py` (**nuevo**) | El clon se escribe en la tabla `agents` con su perfil y su nombre | R24 |
| `tests/layout/test_teams_global_scope.py` (**nuevo**) | `domain/` y `application/` de `teams` sin `httpx` ni `subprocess`; el comando global **usa** `compose_team` (no lo reimplementa) y no contiene cálculo de afinidad propio | R29–R32 |
| `tests/layout/test_http_contract.py` (**ampliar**) | El conjunto congelado de `agents`/`tasks`/`teams` no cambia y el par nuevo de `assign` no pisa ninguno existente | R34 |
| `tests/teams/test_domain/*`, `tests/teams/test_use_cases/test_compose_team.py`, `tests/teams/test_presentation/test_teams_routes.py` (**sin cambios**) | El modo local sigue componiendo, puntuando y explicando igual | R31, R34 |
| `openapi.yaml` (**regenerado**) | Incluye la operación nueva y exportarlo otra vez no cambia el fichero | R35 |

Ningún test sale a la red ni lanza procesos: el bucle y el orden se prueban con funciones puras y el
caso de uso, con fakes (`FakeBacklog`, `FakeAgentCatalog`, `FakeAgentCloner`, `RecordingTeamRepository`,
`RecordingEventBus`).

## 13. Trazabilidad con los criterios de aceptación de `feature_list.json`

| Criterio de aceptación | Requirements |
|---|---|
| `POST /api/v1/teams/assign` reparte todas las tareas sin equipo en una sola operación | R1, R2, R3, R4, R8, R9 |
| El orden del reparto es criticidad (must, should, could), después dependencias y después la tarea con menos candidatos | R11, R12, R13, R14, R15, R16, R17 |
| Por defecto un agente no se asigna a dos tareas (exclusiva) | R18, R19, R26 |
| Un agente solo se clona si la tarea es must y no queda ningún agente libre, y el resultado dice que se clonó | R20, R21, R22, R23, R24, R25, R27, R28 |
| El reparto global reutiliza la composición local: no reimplementa afinidad ni cobertura | R5, R10, R29, R30, R31 |
| El contrato HTTP existente no cambia | R32, R33, R34, R35 |

## 14. Riesgos y notas para el `implementer`

1. **El orden se calcula una vez y con el catálogo completo.** Si te tienta recalcular candidatos
   dentro del bucle «porque ahora hay clones», no lo hagas: rompe R17 y hace el orden dependiente del
   camino de reservas.
2. **No metas el clon en la lista de orígenes.** El origen se elige **siempre** del catálogo original
   leído al principio; si clonas un clon, encadenas nombres y duplicas perfiles idénticos.
3. **La excepción `UncoveredHardArchetypeError` se captura dentro del bucle**, por tarea. Que una
   tarea no se coloque **no** puede hacer que la operación entera falle (R7): el `try` va por vuelta,
   no por operación.
4. **`taken` se actualiza con los `member_ids` del equipo elegido**, no con los candidatos evaluados
   ni con el origen del clon. La exclusiva es sobre lo asignado.
5. **No añadas cuerpo al endpoint.** Sin parámetros: el backlog sale de la base de datos. Si un test
   de presentación existente se pone rojo, es que has tocado el router de `compose`: revisa.
6. **`tests/layout/test_http_contract.py` sí se toca** (una vez): el par nuevo se añade a un conjunto
   propio, y el conjunto existente (`EXISTING_PAIRS`) queda **igual**. Si para que pase hay que
   cambiar `EXISTING_PAIRS`, es que se ha roto el contrato existente.
7. **`openapi.yaml` se regenera, no se edita a mano** (`python scripts/export_openapi.py`, con
   `.venv/bin/python` y un `DB_URL` válido: el `create_app()` abre el engine al importar).
8. **`alembic check` = 0 y ninguna migración nueva** (R33). Si se queja, es que has tocado
   `persistence/models.py`: esta feature no lo necesita.
9. **El modo local no se toca.** `compose_team`, `team_score`, `coverage`, `best_level_coverage` y
   `match_score` se **usan**, no se modifican; los tests de `tests/teams/test_domain/` tienen que
   seguir verdes sin tocarlos.
10. **`AssignTeams` sin dependencias opcionales**: los cuatro colaboradores (backlog, catálogo,
   repositorio y clonador) son obligatorios en el constructor; solo el `event_bus` sigue el patrón
   `| None = None` del repo.

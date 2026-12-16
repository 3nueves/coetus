# Design — Feature #9 `contrato-asistido`

> Módulo `execution/` (**ya existe** desde las features #4–#7: contrato, artefactos, propiedad, unidades,
> interfaces, ejecución, criterio, reparación y escalada) más un **adaptador de modelo nuevo**. Esta
> feature **añade una capacidad**: el plan del contrato deja de escribirse a mano y pasa a proponerlo el
> modelo, con el humano validándolo.
>
> El **contrato HTTP existente no cambia**: no se toca ninguna ruta, ningún método ni ningún campo
> existente. El endpoint del borrador se **añade**.
>
> **No hay migración Alembic**: el borrador no se persiste (§6.4).

## 1. Lo que ya estaba decidido (y este spec respeta)

| Decisión (documento) | Consecuencia en el código |
|---|---|
| «**Puntual**: una llamada al modelo propone la firma y **el humano valida**» (§7.6) | Es exactamente el patrón de esta feature, extendido de la interfaz al **plan entero**: una llamada, un borrador, el humano decide |
| «El contrato es un fichero» y **lo crea el orquestador** (§7.2, §7.4) | El modelo **no crea nada**: propone un borrador que no se persiste; el contrato lo sigue creando `POST /api/v1/contracts` con `CreateContract` |
| «La composición es aritmética; un modelo ahí es **peor**» (§4.4, §6) | Esta feature **no toca** el compositor ni el score: el equipo ya está compuesto y el borrador lo recibe como dato |
| «El artefacto tiene **un dueño y solo uno**» (§7.1) | La regla de dueño único se comprueba en el borrador y se **devuelve como problema**, no como excepción |
| «La propiedad se **aplica**, no se pide» (§7.5) | El borrador **no** reserva nada: los artefactos del borrador son texto; la reserva sigue siendo de la ejecución |
| «El contexto viaja por el contrato, no por conversación» (§7.3) | El contexto del redactor es **cerrado**: la tarea, los miembros del equipo con su perfil y las reglas. Nada más |
| «El logger vive en infraestructura» (`architecture.md`, principio 4) | El prompt, el esquema del modelo y el parseo viven en el **adaptador** |
| Catálogo de eventos de `execution`: `ArtifactReserved`, `UnitDelivered`, `CriterionFailed`, `UnitRepaired`, `UnitEscalated`, `ExecutionFinished` | Esta feature **no añade eventos**: el borrador no es un hecho del dominio, es una propuesta que el humano decide |
| «Los tests con fakes, sin red y sin procesos» (`verification.md`) | El puerto se prueba con fakes y el adaptador con `httpx.MockTransport` |

### 1.1 La tensión que este spec resuelve, dicha en voz alta

`§7.2` dice que el contrato «lo crea el **orquestador, programáticamente**», y `§4.4` dice que donde **sí**
vale un modelo es en «el vocabulario abierto, la negación, el alcance implícito, la criticidad y la
**descomposición**». El plan del contrato es **descomposición** (en qué unidades se parte la tarea, qué
fichero toca cada una, en qué orden y con qué criterio), no composición ni score ni lock.

La resolución es la de `§7.6`, aplicada al plan entero:

- El modelo **propone**; nunca decide. Su salida es un borrador **sin persistir**.
- El humano **valida y corrige**; el contrato lo crea el orquestador con el endpoint de la #4.
- La parte que §4.4 marca como «No» (la composición, el score, la explicación y el registro de propiedad)
  **no pasa por el modelo**: el equipo llega compuesto y el registro de artefactos sigue siendo
  determinista.

## 2. Decisiones derivadas (no inventadas) que conviene fijar

Son los puntos donde el encargo fija **qué** debe quedar verdadero pero no **cómo**. El humano puede
corregir cualquiera antes de aprobar.

1. **El borrador no se valida construyendo el `Contract`.** El agregado lanza en la **primera** violación
   (`Contract.__post_init__`), y esta feature necesita **la lista entera** de problemas (R27). Por eso hay
   una función pura nueva que **comprueba las mismas reglas y las devuelve como datos** en lugar de
   lanzarlas, delegando en las tres funciones de `contract_rules.py` que ya existen (R29).
2. **La equivalencia se fija con un test, no con un comentario.** La regla «`problems == []` si y solo si
   el contrato se puede construir y cada unidad tiene artefacto» (R33) es un test de tabla: si alguien
   añade una regla al agregado y no al colector, ese test se pone rojo. Es lo que hace segura la duplicación
   acotada de §4.2.
3. **«Un artefacto por unidad» se lee como «cada unidad declara al menos un artefacto» y «cada artefacto
   tiene un solo dueño».** El agregado solo aplica la segunda (la primera la aplica el schema de
   `POST /api/v1/contracts` con `min_length=1`). El colector comprueba las dos, porque sin la primera un
   borrador marcado como válido no se podría crear (R32, R33). Alternativa leída como «exactamente un
   artefacto por unidad»: **descartada** en §11.2.
4. **El borrador devuelve lo que propuso el modelo, tal cual.** El humano edita **cualquier** campo (R2,
   R32), así que la respuesta no normaliza, no reordena y no arregla nada: devuelve el texto del modelo y,
   aparte, la lista de problemas. Lo único que se normaliza es lo que el propio contrato normalizaría al
   crearse (el artefacto de una interfaz sin artefacto se resuelve al primero de la unidad productora,
   igual que en la #7), y solo **para comprobar** la regla, no para reescribir la respuesta.
5. **El borrador lleva el equipo ya compuesto y no lo compone.** Si la tarea no tiene equipo, `409`
   (`TaskNotComposedError`, ya registrado) y **no se llama al modelo**: el humano compone primero con
   `POST /api/v1/teams/compose`. Es el mismo contrato de error que `POST /api/v1/contracts` y evita gastar
   una llamada al modelo para un borrador que no se podría crear.
6. **Los perfiles de los miembros se leen del catálogo, en una sola consulta.** `Team` solo guarda
   `member_ids`; el perfil de tres arquetipos está en el catálogo. Se usa `AgentCatalog.list_agents()` una
   vez y se filtra por `member_ids` **conservando el orden del equipo**. Un miembro que no esté en el
   catálogo se omite del contexto del modelo (no puede asignársele nada) pero **sí** aparece en
   `member_ids`, que es contra quien se valida la regla del equipo (R20).
7. **El contexto del redactor es un DTO de la capa de aplicación, no el `AgentContext` de la #5.**
   `AgentContext` es el contexto **de una unidad** para el agente que la escribe (feature #5); este es el
   contexto **del plan** para el redactor. Comparten la idea de contexto cerrado, no el tipo.
8. **El redactor es un puerto más, con su adaptador, y se cablea como singleton** en `main.py`, igual que
   `LlmTaskClassifier` (es stateless: no tiene sesión de base de datos).
9. **El modo de `response_format` es el mismo `LLM_RESPONSE_FORMAT` que usan los otros dos adaptadores.**
   El encargo pide «configurable como los otros dos adaptadores del proyecto»; añadir una variable de
   entorno nueva sería una tercera forma de configurar lo mismo. No se toca `settings.py`.
10. **El endpoint responde `200`, no `201`.** No crea nada. `201` está reservado para lo que persiste.
11. **`POST /api/v1/contracts/draft` es una ruta nueva, no una variante de la existente.** No colisiona
    con ninguna ruta del router (`POST ""`, `GET /{contract_id}`, `GET /{contract_id}/units`,
    `POST /{contract_id}/units/{unit_id}/artifacts`, `POST /{contract_id}/units/{unit_id}/deliver`): tiene
    un segmento literal donde las demás tienen parámetros o no tienen nada. `tests/layout/test_http_contract.py`
    sigue verde **sin cambios** (no hay ninguna aserción sobre el conjunto exacto de rutas de `contracts`).
12. **`openapi.yaml` se regenera.** Es una ruta nueva: el fichero commiteado dejaría de describir la API.

## 3. Alcance — ficheros

| Fichero | Acción |
|---|---|
| `src/coetus/execution/domain/value_objects/contract_problem.py` | **crear** — `ContractProblem` y las constantes de regla |
| `src/coetus/execution/domain/services/contract_draft.py` | **crear** — `collect_contract_problems` (pura) |
| `src/coetus/execution/application/dtos/contract_draft_context.py` | **crear** — `DraftProfile`, `DraftMember`, `ContractDraftContext` |
| `src/coetus/execution/application/dtos/contract_draft.py` | **crear** — `ContractDraft` (lo que devuelve el puerto) |
| `src/coetus/execution/application/dtos/contract_draft_result.py` | **crear** — `ProblemResult`, `ContractDraftResult` |
| `src/coetus/execution/application/interfaces/contract_drafter.py` | **crear** — puerto `ContractDrafter` (ABC) |
| `src/coetus/execution/application/queries/draft_contract.py` | **crear** — caso de uso `DraftContract` |
| `src/coetus/execution/application/exceptions.py` | **modificar** — `ContractDraftUnavailableError` |
| `src/coetus/execution/infrastructure/adapters/llm_contract_drafter.py` | **crear** — adaptador `LlmContractDrafter` |
| `src/coetus/execution/infrastructure/presentation/schemas.py` | **modificar** — `DraftContractRequest`, `DraftUnitResponse`, `ProblemResponse`, `ContractDraftResponse` |
| `src/coetus/execution/infrastructure/presentation/routes.py` | **modificar** — `POST /api/v1/contracts/draft` |
| `src/coetus/execution/infrastructure/presentation/deps.py` | **modificar** — `get_draft_contract` |
| `src/coetus/execution/infrastructure/presentation/exception_handlers.py` | **modificar** — `ContractDraftUnavailableError` → `502` |
| `src/coetus/main.py` | **modificar** — singleton `app.state.contract_drafter` |
| `tests/execution/test_domain/test_contract_draft_rules.py` | **crear** |
| `tests/execution/test_use_cases/test_draft_contract.py` | **crear** |
| `tests/execution/test_infrastructure/test_llm_contract_drafter.py` | **crear** |
| `tests/execution/test_presentation/test_contracts_draft_routes.py` | **crear** |
| `tests/layout/test_execution_scope.py` | **modificar** — la aserción que fija **un solo** adaptador de red (§10.1) |
| `openapi.yaml` | **regenerar** — `python scripts/export_openapi.py` |

**No se toca** `src/coetus/agents/`, `src/coetus/tasks/`, `src/coetus/teams/`, `src/coetus/shared/` (solo
se **importa** `shared.infrastructure.llm_json` desde el adaptador, §6.1), `src/coetus/config/settings.py`,
`alembic/` (no hay migración), `docs/`,
`tests/execution/test_presentation/test_contracts_routes.py`, `tests/layout/test_http_contract.py` ni
`tests/layout/test_layer_dependencies.py`.

## 4. Dominio (puro, sin IO)

### 4.1 `ContractProblem` — el problema del borrador

```python
# domain/value_objects/contract_problem.py
RULE_EMPTY_UNITS = "empty_units"
RULE_DUPLICATE_UNIT = "duplicate_unit"
RULE_EMPTY_CRITERION = "empty_criterion"
RULE_UNIT_WITHOUT_ARTIFACTS = "unit_without_artifacts"
RULE_EMPTY_ARTIFACT = "empty_artifact"
RULE_AGENT_NOT_IN_TEAM = "agent_not_in_team"
RULE_DUPLICATE_ARTIFACT_OWNER = "duplicate_artifact_owner"
RULE_UNKNOWN_DEPENDENCY = "unknown_dependency"
RULE_CYCLIC_DEPENDENCY = "cyclic_dependency"
RULE_UNKNOWN_INTERFACE_UNIT = "unknown_interface_unit"
RULE_INTERFACE_ARTIFACT_NOT_OWNED = "interface_artifact_not_owned"
RULE_INVALID_INTERFACE = "invalid_interface"


@dataclass(frozen=True)
class ContractProblem:
    """Problema de un borrador de contrato: la regla que incumple y dónde."""

    rule: str
    detail: str
    unit_id: str = ""
    artifact: str = ""
```

`detail` es el mensaje **de la excepción de dominio** que la regla lanzaría (`str(exc)`), así que el
problema dice lo mismo que diría el rechazo del contrato, con las mismas palabras. `unit_id` y `artifact`
son «dónde» y quedan vacíos cuando la regla no habla de una unidad o de un artefacto concretos.

### 4.2 `collect_contract_problems` — las reglas, devueltas como datos

```python
# domain/services/contract_draft.py
def collect_contract_problems(
    units: list[Unit],
    interfaces: list[InterfaceDeclaration],
    member_ids: list[str],
) -> list[ContractProblem]:
    """Comprueba todas las reglas del contrato y devuelve los problemas, sin lanzar."""
```

Comprueba **las mismas reglas, en el mismo orden** que `Contract.__post_init__`, pero **todas** y
devolviendo el problema en lugar de lanzarlo:

| Orden | Regla (`RULE_*`) | Qué comprueba | Excepción de dominio que espeja |
|---|---|---|---|
| 1 | `empty_units` | el borrador no declara ninguna unidad | `EmptyContractError` |
| 2 | `duplicate_unit` | dos unidades con el mismo `id` | `DuplicateUnitError` |
| 3 | `empty_criterion` | `title` o `criterion` vacíos (una vez por unidad) | `EmptyCriterionError` |
| 4 | `unit_without_artifacts` | una unidad sin ningún artefacto (§2.3) | — (la aplica el schema de la #4) |
| 5 | `agent_not_in_team` | `unit.agent_id` fuera de `member_ids` (una vez por unidad) | `UnitAgentNotInTeamError` |
| 6 | `duplicate_artifact_owner` | un artefacto en dos unidades | `DuplicateArtifactOwnerError` |
| 7 | `unknown_dependency` | dependencia desconocida o de sí misma | `UnknownDependencyError` |
| 8 | `cyclic_dependency` | dependencias con ciclo | `CyclicDependencyError` |
| 9 | `unknown_interface_unit` | interfaz a una unidad que no está | `UnknownInterfaceUnitError` |
| 10 | `interface_artifact_not_owned` | artefacto de la interfaz ajeno a la productora | `InterfaceArtifactNotOwnedError` |

Las reglas **6, 7 y 8 se delegan** en las funciones puras que ya existen, cada una en su propio
`try/except` (R29):

```python
def _artifact_owner_problems(units: list[Unit]) -> list[ContractProblem]:
    try:
        assert_unique_artifact_owners(units)
    except DuplicateArtifactOwnerError as exc:
        return [ContractProblem(
            rule=RULE_DUPLICATE_ARTIFACT_OWNER, detail=str(exc), artifact=exc.path,
        )]
    return []
```

La regla **9 y 10** replica el bloque de interfaces de `Contract.__post_init__` (misma resolución del
artefacto vacío al primero de la unidad productora, misma validación de pertenencia), porque el agregado
resuelve y valida en el mismo bucle y el colector necesita **reportar en vez de lanzar**.

Los bloques **1, 2, 3, 4 y 5** se recorren con bucles explícitos: son por unidad, así que un borrador con
tres unidades malas devuelve **tres** problemas (R27), no uno.

Dos cosas que el colector **no** comprueba, y por qué:

- Que `member_ids` no esté vacío: `Team.__post_init__` garantiza al menos un miembro, y el equipo llega
  como dato (§2.5).
- Que la firma de una interfaz no esté vacía ni `produces == consumes`: eso son invariantes del **value
  object** `InterfaceDeclaration`, que lanza al construirse. Los recoge el caso de uso (§5.4, R25) con el
  mensaje del propio value object, para no duplicar su validación.

### 4.3 La equivalencia, fijada por test (R33)

El colector y el agregado pueden divergir si alguien añade una regla a uno y no al otro. La barrera no es
un comentario: es un test de tabla en `tests/execution/test_domain/test_contract_draft_rules.py`
(`test_the_problems_are_empty_if_and_only_if_the_contract_can_be_built`) que, para una tabla de borradores
(válido, sin unidades, id repetido, criterio vacío, sin artefactos, artefacto compartido, agente ajeno,
dependencia desconocida, ciclo, interfaz a unidad desconocida, artefacto de interfaz ajeno), comprueba que
`collect_contract_problems(...) == []` **si y solo si** construir el `Contract` con esas unidades e
interfaces no lanza y toda unidad declara al menos un artefacto.

## 5. Aplicación

### 5.1 Los DTOs del borrador

```python
# application/dtos/contract_draft_context.py
@dataclass(frozen=True)
class DraftProfile:
    """Perfil de tres arquetipos: el de la tarea o el de un miembro del equipo."""
    hard: str
    medium: str
    soft: str


@dataclass(frozen=True)
class DraftMember:
    """Miembro del equipo, con su nombre y su perfil, para repartir las unidades."""
    agent_id: str
    name: str
    profile: DraftProfile


@dataclass(frozen=True)
class ContractDraftContext:
    """Contexto cerrado que recibe el redactor: la tarea, el equipo y nada más."""
    task_id: str
    text: str
    title: str
    required_profile: DraftProfile
    criticity: str
    members: list[DraftMember]
    hints: str = ""
```

```python
# application/dtos/contract_draft.py
@dataclass(frozen=True)
class ContractDraft:
    """Lo que propone el modelo: unidades e interfaces, sin persistir y sin validar."""
    units: list[UnitDraft]
    interfaces: list[InterfaceDraft]
```

`ContractDraft` reutiliza **los mismos** `UnitDraft` e `InterfaceDraft` que usa `CreateContract`: el
borrador habla el idioma del contrato desde el primer momento.

```python
# application/dtos/contract_draft_result.py
@dataclass(frozen=True)
class ProblemResult:
    """Vista de un problema del borrador."""
    rule: str
    unit_id: str
    artifact: str
    detail: str

    @classmethod
    def from_problem(cls, problem: ContractProblem) -> "ProblemResult": ...


@dataclass(frozen=True)
class ContractDraftResult:
    """Vista completa del borrador: la tarea, el equipo, el plan y sus problemas."""
    task_id: str
    team_id: str
    member_ids: list[str]
    units: list[UnitDraft]
    interfaces: list[InterfaceDraft]
    problems: list[ProblemResult]

    @property
    def valid(self) -> bool:
        """Un borrador es válido cuando no incumple ninguna regla."""
        return not self.problems
```

`valid` es una **propiedad**, no un campo: no puede quedar desincronizado de `problems`.

### 5.2 El puerto `ContractDrafter`

```python
# application/interfaces/contract_drafter.py
class ContractDrafter(ABC):
    """Propone el borrador del contrato de una tarea y su equipo (una llamada al modelo)."""

    @abstractmethod
    async def draft(self, context: ContractDraftContext) -> ContractDraft: ...
```

Es el **único** método. El puerto no sabe de HTTP, ni de JSON, ni de prompts: recibe un contexto cerrado y
devuelve el borrador. El nombre del fichero y de la clase **no contiene `llm`**: `application/` no puede
nombrar al modelo (`tests/layout/test_execution_scope.py`, `FORBIDDEN_MODEL_HINTS`).

### 5.3 La excepción de aplicación

```python
# application/exceptions.py
class ContractDraftUnavailableError(UseCaseException):
    """El redactor no respondió o devolvió algo que no es un borrador."""
```

Reutiliza el patrón de `ClassifierUnavailableError` (feature #2): el adaptador la lanza, la presentación la
mapea a `502` (§7.5). Es lo que distingue «el modelo falló» (502) de «el borrador incumple una regla»
(200 con problemas, R31).

### 5.4 El caso de uso `DraftContract`

```python
# application/queries/draft_contract.py
class DraftContract:
    """Propone el borrador del contrato de una tarea con una sola llamada al modelo."""

    def __init__(
        self,
        task_reader: TaskReader | None = None,
        team_reader: TeamReader | None = None,
        agent_catalog: AgentCatalog | None = None,
        contract_drafter: ContractDrafter | None = None,
    ) -> None: ...

    async def execute(self, task_id: str, hints: str = "") -> ContractDraftResult:
        task = await self._task_reader.find_task(task_id)
        if task is None:
            raise TaskNotFoundError(task_id)                       # R5 → 404
        team = await self._team_reader.find_team_for_task(task_id)
        if team is None:
            raise TaskNotComposedError(task_id)                    # R6 → 409, sin llamar al modelo
        members = _team_members(await self._agent_catalog.list_agents(), team.member_ids)
        proposal = await self._contract_drafter.draft(            # UNA llamada (R8)
            ContractDraftContext(
                task_id=task.id,
                text=task.text,
                title=task.title,
                required_profile=DraftProfile(
                    hard=task.required_profile.hard.value,
                    medium=task.required_profile.medium.value,
                    soft=task.required_profile.soft.value,
                ),
                criticity=task.criticity.value,
                members=[
                    DraftMember(
                        agent_id=agent.id,
                        name=agent.name,
                        profile=DraftProfile(
                            hard=agent.profile.hard.value,
                            medium=agent.profile.medium.value,
                            soft=agent.profile.soft.value,
                        ),
                    )
                    for agent in members
                ],
                hints=hints,
            )
        )
        units, problems = _domain_units(proposal.units)
        interfaces, interface_problems = _domain_interfaces(proposal.interfaces)
        problems += interface_problems
        problems += collect_contract_problems(units, interfaces, list(team.member_ids))
        return ContractDraftResult(
            task_id=task.id,
            team_id=team.id,
            member_ids=list(team.member_ids),
            units=list(proposal.units),                            # R2: el borrador, tal cual
            interfaces=list(proposal.interfaces),
            problems=[ProblemResult.from_problem(problem) for problem in problems],
        )
```

Detalles que fijan el comportamiento sin ambigüedad:

- **No hay repositorio de contratos ni bus de eventos en el constructor** (R3): el borrador no se guarda y
  no publica nada. El test lo fija inspeccionando la firma, como hace `test_has_no_classifier_dependency`
  con `CreateContract`.
- **La respuesta lleva el borrador del modelo, no el borrador normalizado** (§2.4): el humano edita y el
  endpoint de la #4 crea.
- **`_domain_units` y `_domain_interfaces` son los traductores totales** de borrador a dominio: construyen
  los `Unit` (que no tienen invariantes) y los `Artifact`/`InterfaceDeclaration` (que sí), y **capturan
  `ValidationError`** para devolver el problema en vez de lanzarlo (R25, R26). Un artefacto de ruta vacía y
  una interfaz que el value object rechaza no abortan el borrador: se marcan. La traducción es la misma que
  hace `CreateContract` (`Unit(...)` con `ArtifactStatus(FREE_STATUS)`, `UnitStatus(PENDING_UNIT_STATUS)`)
  para que lo que se valida sea exactamente lo que se crearía.
- **`_team_members` conserva el orden del equipo y omite a quien no esté en el catálogo** (§2.6).
- **El caso de uso es una query**, no un command (R35): no muta estado, no publica eventos, no persiste. La
  carpeta `application/queries/` es la correcta y `tests/layout/test_execution_scope.py` sigue fijando los
  **cuatro** comandos de `execution` sin cambios.

## 6. Infraestructura

### 6.1 El adaptador `LlmContractDrafter`

```python
# infrastructure/adapters/llm_contract_drafter.py
DEFAULT_TIMEOUT_SECONDS = 20
VALID_RESPONSE_FORMATS = frozenset({"json_schema", "json_object", "text", "none"})
DEFAULT_RESPONSE_FORMAT = "json_schema"
RESPONSE_SCHEMA_NAME = "borrador_de_contrato"

CONTRACT_RULES = (
    "cada unidad declara al menos un artefacto, y cada artefacto tiene un solo dueño",
    "el agente de cada unidad es uno de los identificadores del equipo",
    "el titulo y el criterio de cada unidad no pueden estar vacios",
    "el criterio es un comando ejecutable",
    "cada dependencia apunta a otra unidad del borrador y no hay ciclos",
    "cada interfaz referencia unidades del borrador y vive en un artefacto de la unidad que la produce",
)

CONTRACT_DRAFT_RESPONSE_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "unidades": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "titulo": {"type": "string"},
                    "agente": {"type": "string"},
                    "artefactos": {"type": "array", "items": {"type": "string"}},
                    "depende_de": {"type": "array", "items": {"type": "string"}},
                    "criterio": {"type": "string"},
                },
                "required": ["id", "titulo", "agente", "artefactos", "depende_de", "criterio"],
            },
        },
        "interfaces": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "firma": {"type": "string"},
                    "produce": {"type": "string"},
                    "consume": {"type": "string"},
                    "artefacto": {"type": "string"},
                },
                "required": ["firma", "produce", "consume"],
            },
        },
    },
    "required": ["unidades"],
}

SYSTEM_PROMPT = (
    "Eres el planificador que propone el contrato de una tarea. Recibes la tarea y el equipo, "
    "con el perfil de tres arquetipos (hard, medium, soft) de cada miembro, y devuelves un JSON "
    "con las unidades del trabajo y las interfaces entre ellas. Cada unidad lleva un id corto, "
    "un titulo, el agente del equipo que la hace, los artefactos que solo el toca, las unidades "
    "de las que depende y un criterio ejecutable. Responde solo con el JSON: "
    '{"unidades": [{"id": "u1", "titulo": "Entidad User", "agente": "<id del equipo>", '
    '"artefactos": ["src/auth/entities.py"], "depende_de": [], "criterio": "pytest tests/auth"}], '
    '"interfaces": [{"firma": "create_user(email) -> UserId", "produce": "u1", "consume": "u2", '
    '"artefacto": "src/auth/entities.py"}]}'
)


class LlmContractDrafter(ContractDrafter):
    """Propone el borrador del contrato con una única llamada al modelo."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
        response_format: str = DEFAULT_RESPONSE_FORMAT,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if response_format not in VALID_RESPONSE_FORMATS:
            raise ValueError(
                f"formato de respuesta no admitido: {response_format}. "
                f"Admitidos: {', '.join(sorted(VALID_RESPONSE_FORMATS))}"
            )
        ...

    async def draft(self, context: ContractDraftContext) -> ContractDraft: ...
```

Es el **tercer** adaptador de modelo del proyecto y copia deliberadamente la forma de los otros dos
(`LlmTaskClassifier`, `LlmAgentRunner`): endpoint `{base_url}/chat/completions`, `temperature: 0`,
`response_format` configurable con `json_schema` por defecto y **su propio esquema**, cabecera
`Authorization` solo si hay clave, y los ayudantes de parseo del **shared kernel**
(`strip_code_fence`, `first_json_value` y `error_message`, de `coetus.shared.infrastructure.llm_json`)
que la feature #17 unificó precisamente para que este adaptador no sea la tercera copia: el parseo
tolerante de la #8 y el mensaje no vacío de la #7 llegan por import.

### 6.2 El cuerpo de la petición al modelo (R11)

```python
def _context_payload(self, context: ContractDraftContext) -> str:
    payload: dict[str, object] = {
        "tarea": {
            "id": context.task_id,
            "texto": context.text,
            "titulo": context.title,
            "perfil": {
                "hard": context.required_profile.hard,
                "medium": context.required_profile.medium,
                "soft": context.required_profile.soft,
            },
            "criticidad": context.criticity,
        },
        "equipo": {
            "miembros": [
                {
                    "id": member.agent_id,
                    "nombre": member.name,
                    "perfil": {
                        "hard": member.profile.hard,
                        "medium": member.profile.medium,
                        "soft": member.profile.soft,
                    },
                }
                for member in context.members
            ],
        },
        "reglas": list(CONTRACT_RULES),
    }
    if context.hints.strip():
        payload["pistas"] = context.hints
    return json.dumps(payload, ensure_ascii=False)
```

Tres claves (y `pistas` cuando las hay) y **nada más** (R11): ni el contrato de otras tareas, ni el
catálogo, ni el workspace, ni las tareas del backlog.

### 6.3 El parseo (R12, R13)

```python
from coetus.shared.infrastructure.llm_json import error_message, first_json_value


@staticmethod
def _parse(response: httpx.Response) -> ContractDraft:
    """Convierte la respuesta del modelo en el borrador, o lanza ContractDraftUnavailableError."""
    try:
        content = response.json()["choices"][0]["message"]["content"]
        raw = first_json_value(content)
        return ContractDraft(
            units=[
                UnitDraft(
                    id=str(item["id"]),
                    title=str(item["titulo"]),
                    agent_id=str(item["agente"]),
                    artifacts=[str(path) for path in item["artefactos"]],
                    depends_on=[str(dependency) for dependency in item["depende_de"]],
                    criterion=str(item["criterio"]),
                )
                for item in raw["unidades"]
            ],
            interfaces=[
                InterfaceDraft(
                    signature=str(item["firma"]),
                    produces=str(item["produce"]),
                    consumes=str(item["consume"]),
                    artifact=str(item.get("artefacto", "")),
                )
                for item in raw.get("interfaces", [])
            ],
        )
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise ContractDraftUnavailableError(f"respuesta inválida del redactor: {exc}") from exc
```

Un JSON que no tenga la forma del borrador es un **fallo del modelo** (502), no un problema de reglas: los
problemas son para lo que el modelo **sí** propuso y el dominio rechaza. Los valores se dejan tal cual
llegan (sin normalizar ni recortar): el borrador es editable y el que corrige es el humano.

El fallo de transporte se traduce igual que en los otros dos adaptadores, con el mensaje no vacío del
shared kernel:

```python
except httpx.HTTPError as exc:
    logger.warning("contract_drafter_call_failed", task_id=context.task_id, error=str(exc))
    raise ContractDraftUnavailableError(error_message(exc)) from exc
```

`error_message` (`str(exc) or type(exc).__name__`) es lo que hace que un `httpx.ReadTimeout()` sin mensaje
—el caso que la #7 midió en producción— no deje el motivo vacío (R12).

### 6.4 Sin migración Alembic

El borrador **no se persiste** (§1: propone, no decide). No hay tabla nueva, ni columna nueva, ni modelo
nuevo, así que no hace falta migración. Se verifica con `alembic check` (debe salir 0) en `tasks.md`,
porque dos features atrás hubo un defecto justo por un modelo sin importar en `alembic/env.py`.

## 7. Presentación

### 7.1 Schemas

```python
# infrastructure/presentation/schemas.py
class DraftContractRequest(BaseModel):
    """Cuerpo de la petición del borrador: la tarea y, si el humano quiere, sus pistas."""
    task_id: str = Field(..., min_length=1, max_length=36)
    hints: str = Field(default="", max_length=2000)


class DraftUnitResponse(BaseModel):
    """Unidad del borrador, con la misma forma que el cuerpo de POST /api/v1/contracts."""
    id: str
    title: str
    agent_id: str
    artifacts: list[str]
    depends_on: list[str]
    criterion: str

    @classmethod
    def from_draft(cls, draft: UnitDraft) -> "DraftUnitResponse": ...


class ProblemResponse(BaseModel):
    """Problema del borrador: la regla que incumple y dónde."""
    rule: str
    unit_id: str
    artifact: str
    detail: str

    @classmethod
    def from_dto(cls, dto: ProblemResult) -> "ProblemResponse": ...


class ContractDraftResponse(BaseModel):
    """Borrador de contrato: la tarea, el equipo, el plan, si es válido y sus problemas."""
    task_id: str
    team_id: str
    member_ids: list[str]
    units: list[DraftUnitResponse]
    interfaces: list[InterfaceResponse]
    valid: bool
    problems: list[ProblemResponse]

    @classmethod
    def from_dto(cls, dto: ContractDraftResult) -> "ContractDraftResponse": ...
```

`InterfaceResponse` **se reutiliza** (tiene ya `signature`, `produces`, `consumes` y `artifact`): el
borrador habla el idioma del contrato también en la respuesta.

### 7.2 La ruta

```python
# infrastructure/presentation/routes.py
router = APIRouter(prefix="/api/v1/contracts", tags=["contracts"])


@router.post("/draft", status_code=status.HTTP_200_OK)
async def draft_contract(
    body: DraftContractRequest,
    use_case: Annotated[DraftContract, Depends(get_draft_contract)],
) -> ContractDraftResponse:
    """Propone el borrador del contrato de la tarea; no lo persiste."""
    return ContractDraftResponse.from_dto(await use_case.execute(body.task_id, body.hints))
```

- **`200`**: no crea nada (§2.10).
- Se declara **antes** de las rutas con parámetros, por legibilidad; no hay colisión posible (§2.11).
- El router sigue declarando **solo** `GET` y `POST` (`TestContractsRouterScope` sigue verde).

### 7.3 Wiring

```python
# infrastructure/presentation/deps.py
def get_draft_contract(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DraftContract:
    """Construye el caso de uso que propone el borrador del contrato."""
    return DraftContract(
        task_reader=TaskReadAdapter(session),
        team_reader=TeamReadAdapter(session),
        agent_catalog=AgentCatalogAdapter(session),
        contract_drafter=request.app.state.contract_drafter,
    )
```

```python
# main.py — singleton, stateless (no tiene sesión), como LlmTaskClassifier
app.state.contract_drafter = LlmContractDrafter(
    base_url=settings.llm_base_url,
    api_key=settings.llm_api_key,
    model=settings.llm_model,
    timeout_seconds=settings.llm_timeout_seconds,
    response_format=settings.llm_response_format,
)
```

No se añade ninguna variable de entorno (§2.9) ni se toca el grafo de la ejecución.

### 7.4 El error del modelo, mapeado

`execution/infrastructure/presentation/exception_handlers.py` registra `ContractDraftUnavailableError` en un
grupo nuevo de `502` (el módulo no tenía ninguno: `AgentRunError` vive dentro de una tarea de fondo y nunca
llega a HTTP). El handler **no** devuelve el mensaje crudo del modelo: devuelve
`{"detail": "el redactor no está disponible"}`, como hace el del clasificador.

`TaskNotFoundError` (404) y `TaskNotComposedError` (409) **ya están registrados** en el módulo: no se toca
su mapeo (R5, R6).

### 7.5 El contrato HTTP

- **Qué se añade:** `POST /api/v1/contracts/draft` (ruta nueva) y sus schemas.
- **Qué NO cambia:** ninguna ruta, ningún método, ningún campo existente de `POST /api/v1/contracts`,
  `GET /api/v1/contracts/{contract_id}`, `GET /api/v1/contracts/{contract_id}/units`,
  `POST /api/v1/contracts/{contract_id}/units/{unit_id}/artifacts`,
  `POST /api/v1/contracts/{contract_id}/units/{unit_id}/deliver`, ni de `agents`, `tasks`, `teams` ni
  `executions` (R34).
- **Por qué el borrador es «el mismo cuerpo»:** el objeto que devuelve el borrador se puede enviar tal cual
  a `POST /api/v1/contracts` (descontando `team_id`, `member_ids`, `valid` y `problems`), y eso es lo que
  fija `test_the_draft_can_be_posted_to_the_contract_endpoint` (R32).

## 8. Trazabilidad con los criterios de aceptación de `feature_list.json`

| Criterio de aceptación | Requirements |
|---|---|
| `POST /api/v1/contracts/draft` devuelve un borrador de contrato (unidades con titulo, artefactos, dependencias y criterio; e interfaces) sin persistirlo | R1, R2, R3, R7, R34 |
| El borrador respeta las reglas del dominio: un artefacto por unidad, agentes del equipo de la tarea, criterios no vacíos y dependencias sin ciclos | R15–R24, R29, R33 |
| El borrador se genera con UNA llamada al modelo, detrás de un puerto `ContractDrafter` con su adaptador | R8, R9, R10, R11, R13, R14 |
| El borrador es editable: el humano puede cambiar cualquier campo y crear el contrato con `POST /api/v1/contracts` | R2, R30, R32 |
| Un borrador que no cumple las reglas se devuelve marcado con sus problemas, no como un error opaco | R12, R25, R26, R27, R28, R31 |
| El contrato HTTP existente no cambia | R34, R35, R36 |

Criterios derivados del encargo que van más allá de `feature_list.json` (y su cobertura): las pistas del
humano (R4), la tarea inexistente (R5) y la tarea sin equipo (R6), el contexto cerrado (R11) y la
verificación sin red ni procesos (R37).

## 9. Dependencias con las features #4–#8

Esta feature **da por hechos**: `Contract`, `Unit`, `Artifact`, `ArtifactStatus`/`FREE_STATUS`,
`UnitStatus`/`PENDING_UNIT_STATUS`, `InterfaceDeclaration` (con `artifact`),
`contract_rules.assert_unique_artifact_owners`/`assert_known_dependencies`/`assert_acyclic_dependencies`,
las excepciones `EmptyContractError`, `DuplicateUnitError`, `EmptyCriterionError`,
`EmptyArtifactPathError`, `UnitAgentNotInTeamError`, `DuplicateArtifactOwnerError`, `UnknownDependencyError`,
`CyclicDependencyError`, `UnknownInterfaceUnitError`, `InterfaceArtifactNotOwnedError`,
`TaskNotComposedError`; `UnitDraft`/`InterfaceDraft`; `TaskReader`, `TeamReader`, `AgentCatalog` (con
`find_task`, `find_team_for_task`, `list_agents`) y sus adaptadores; `TaskReadAdapter`, `TeamReadAdapter`,
`AgentCatalogAdapter`; `Task` (`text`, `title`, `required_profile`, `criticity`), `Team` (`id`,
`member_ids`), `Agent` (`id`, `name`, `profile`), `Archetype`/`AgentProfile`/`RequiredProfile` (con
`.value`); `TaskNotFoundError`; el patrón de los adaptadores `LlmTaskClassifier` y `LlmAgentRunner`; y los
ayudantes del shared kernel `strip_code_fence`, `first_json_value` y `error_message` de
`coetus.shared.infrastructure.llm_json`, que la feature #17 (en curso al escribir este spec: el módulo ya
está en el árbol de trabajo y los dos adaptadores ya lo importan) unificó justo para que este adaptador sea
el tercer usuario y no la tercera copia.

Los nombres se han **comprobado contra el código ya escrito** (`contract_rules.py`, `contract.py`, `unit.py`,
`artifact.py`, `interface_declaration.py`, `exceptions/contract.py`, `unit_draft.py`,
`application/interfaces/*`, `agent_catalog_adapter.py`, `task_read_adapter.py`, `team_read_adapter.py`,
`application/exceptions.py`, `presentation/{routes,schemas,deps,exception_handlers}.py`, `main.py`,
`config/settings.py`, `tests/execution/**`, `tests/layout/**`). Si el implementer encuentra una desviación,
ajusta la llamada **sin cambiar el diseño** y lo documenta en `progress/impl_contrato-asistido.md`.

## 10. Tests (por capa)

| Fichero | Qué fija | Requirements |
|---|---|---|
| `tests/execution/test_domain/test_contract_draft_rules.py` (**nuevo**) | Una tabla de tests, uno por regla: sin unidades; id repetido; título o criterio vacíos; unidad sin artefactos; artefacto con dos dueños; agente fuera del equipo; dependencia desconocida y de sí misma; ciclo; interfaz a unidad desconocida; artefacto de interfaz ajeno. Además: un borrador válido no da ningún problema; un borrador con tres reglas rota devuelve **tres** problemas; el colector es síncrono y su módulo no importa frameworks ni logging; y el colector **llama** a las tres funciones puras del contrato (espía sobre `contract_rules`); y la equivalencia «`problems == []` si y solo si el `Contract` se construye y toda unidad tiene artefacto» | R15–R24, R27–R30, R33 |
| `tests/execution/test_use_cases/test_draft_contract.py` (**nuevo**) | Con un fake de `ContractDrafter` y lectores falsos: devuelve el borrador de la tarea con su equipo y sus miembros; el borrador lleva las unidades y las interfaces del modelo tal cual; **una** llamada al puerto; el contexto lleva la tarea y los perfiles del equipo; las pistas viajan; una tarea inexistente lanza `TaskNotFoundError` **sin** llamar al modelo; una tarea sin equipo lanza `TaskNotComposedError` **sin** llamar al modelo; el constructor **no** recibe repositorio de contratos ni bus de eventos; un borrador válido sale con `valid` y sin problemas; un borrador con reglas rotas sale con sus problemas; una interfaz que el value object rechaza y un artefacto de ruta vacía salen como problema, no como excepción; se devuelven **todos** los problemas | R1–R8, R11, R25–R28, R30, R31, R35 |
| `tests/execution/test_infrastructure/test_llm_contract_drafter.py` (**nuevo**) | Con `httpx.MockTransport` (**sin red**): **una** petición por borrador; el cuerpo lleva la tarea (texto, título, perfil, criticidad), los miembros con su perfil y las reglas, y **ninguna otra clave**; las pistas solo cuando las hay; `json_schema` manda su esquema, `json_object` manda el formato plano y `text`/`none` no mandan el campo; un modo no admitido falla al construir el adaptador; el JSON se parsea con y sin vallas y con la cola `]}` de más; una respuesta rota, un error de red y un timeout sin mensaje se traducen en `ContractDraftUnavailableError` con mensaje no vacío; la cabecera `Authorization` solo viaja con clave | R4, R8–R14, R37 |
| `tests/execution/test_presentation/test_contracts_draft_routes.py` (**nuevo**) | `POST /api/v1/contracts/draft` devuelve `200` con la tarea, el equipo, las unidades (con `id`, `title`, `agent_id`, `artifacts` como lista de rutas, `depends_on` y `criterion`) y las interfaces; `valid` en `true` sin problemas y en `false` con ellos, **siempre 200**; `404` si la tarea no existe; `409` si no tiene equipo; `502` si el modelo no está; el borrador válido se puede enviar a `POST /api/v1/contracts` (caso de uso real con lectores y repositorio falsos) y devuelve `201`; el router sigue declarando solo `GET` y `POST`; no se persiste ningún contrato | R1–R7, R12, R30–R32, R34 |
| `tests/layout/test_http_contract.py` (**sin cambios**) | `EXISTING_PAIRS` intacto; las rutas de `contracts` y `executions` siguen sin pisar las existentes; no se borra ninguna ruta | R34 |
| `tests/layout/test_layer_dependencies.py` (**sin cambios**) | El dominio de `execution` sigue sin frameworks, sin logging y sin capas externas | R28, R36 |
| `tests/layout/test_execution_scope.py` (**una aserción actualizada**, §10.1) | El dominio y la aplicación no importan red ni procesos; los comandos siguen siendo **cuatro** (el borrador es una query); el redactor es el único adaptador **nuevo** con red | R35, R36 |

### 10.1 La aserción existente que cambia (R36, documentada)

`tests/layout/test_execution_scope.py` fija hoy que el **único** adaptador de `execution` que usa red es
`llm_agent_runner.py`:

```python
def test_the_execution_adapters_are_the_two_that_do_io() -> None:
    ...
    assert network == ["llm_agent_runner.py"]
```

Esta feature añade un **segundo** adaptador de modelo (`llm_contract_drafter.py`), así que la aserción pasa
a:

```python
def test_only_the_model_adapters_use_the_network() -> None:
    """Los únicos adaptadores de execution que usan red son los dos del modelo."""
    ...
    assert network == ["llm_agent_runner.py", "llm_contract_drafter.py"]
```

Es un cambio **de lista esperada**, no de regla: el test sigue prohibiendo que cualquier otro fichero del
módulo use red, y el nombre del test se ajusta porque el anterior («the two that do io») mentiría. El
encargo lo permite explícitamente («debe seguir verde sin cambios, o justificar el cambio») y aquí queda
justificado. **Ninguna otra línea del fichero cambia**: los cuatro comandos, la pureza de dominio y
aplicación y la ausencia de procesos siguen fijados igual.

## 11. Alternativas descartadas

1. **Validar el borrador construyendo el `Contract` y capturando la excepción.** Descartada: el agregado
   lanza en la **primera** violación, así que el humano vería un problema por intento (arreglar, volver a
   pedir, ver el siguiente), que es justo lo que el criterio de aceptación evita («se devuelve marcado con
   sus problemas»). El colector comprueba todas las reglas y devuelve la lista (R27), y su equivalencia con
   el agregado queda fijada por un test (R33).
2. **Leer «un artefacto por unidad» como «exactamente un artefacto por unidad».** Descartada: choca con la
   #4 y la #5, donde una unidad declara **sus artefactos** (una entidad y su test son dos ficheros de la
   misma unidad) y donde el registro de propiedad es por artefacto, no por unidad. La lectura que se adopta
   (§2.3) cubre las dos cosas que sí hacen falta para que un borrador válido sea creable: al menos un
   artefacto por unidad y un solo dueño por artefacto.
3. **Un comando `DraftContract` en `application/commands/`.** Descartada: no muta estado ni publica
   eventos, así que es una **query** (CQRS, `architecture.md` §CQRS); además añadiría un quinto comando y
   rompería `tests/layout/test_execution_scope.py`, que fija exactamente cuatro (R35).
4. **Persistir el borrador** (una tabla `contract_drafts`, o guardarlo como contrato en estado «borrador»).
   Descartada: el borrador es una **propuesta**, no un hecho del dominio; el contrato es del orquestador
   (§7.4) y el humano decide. Persistirlo exigiría una migración, un estado nuevo en el agregado y un
   camino de borrado, para un dato que dura lo que dura la conversación con el modelo.
5. **Que el modelo componga el equipo o puntúe el plan.** Descartada por §4.4 y §6: la composición es
   aritmética y tiene que ser reproducible y auditable; el borrador **recibe** el equipo compuesto y solo
   reparte el trabajo entre sus miembros.
6. **Un endpoint `POST /api/v1/contracts/draft` que devuelva `201` y cree el contrato directamente** (el
   modelo decide, sin humano). Descartada: es exactamente lo que el criterio de aceptación prohíbe («el
   humano lo valida»), y dejaría al modelo escribiendo el registro de propiedad sin revisión.
7. **Validar el borrador en el adaptador** (que el modelo solo devuelva borradores válidos, y lo demás sea
   `502`). Descartada: el adaptador no conoce las reglas del contrato ni el equipo de la tarea (recibe un
   contexto cerrado, §6.2), y convertiría un borrador con un problema en un error opaco — lo contrario de
   R31. El adaptador garantiza la **forma**; el dominio juzga el **fondo**.
8. **Una función de validación nueva, sin delegar en las de `contract_rules.py`.** Descartada: duplicaría
   las tres reglas que ya existen y son puras y testeadas (R29). El colector **reutiliza** esas funciones y
   solo añade los bucles por unidad que el agregado no necesita.
9. **Una variable de entorno `LLM_DRAFTER_RESPONSE_FORMAT`.** Descartada (§2.9): los otros dos adaptadores
   comparten `LLM_RESPONSE_FORMAT` y el encargo pide «configurable **como** los otros dos». Una tercera
   forma de configurar el mismo campo es deuda, no flexibilidad.
10. **Aceptar el borrador ya editado en un endpoint nuevo** (`POST /api/v1/contracts/draft/validate`).
    Descartada: el humano ya puede validar creando el contrato con `POST /api/v1/contracts`, que devuelve
    el error de la primera regla que falla. Añadir un endpoint de validación sería un cuarto camino para el
    mismo dato; el encargo pide **no** tocar el contrato existente y no pide validación aparte.

## 12. Riesgos y notas para el implementer

1. **La ruta `/draft` no debe capturarse como `contract_id`.** Se declara antes que las rutas con
   parámetros. No hay colisión real (§2.11), pero el orden deja la intención escrita.
2. **`POST /api/v1/contracts/draft` responde `200` y no `201`.** Un `201` haría creer al cliente que se creó
   un recurso.
3. **La respuesta lleva el borrador del modelo, sin normalizar** (§2.4): no reordenes las unidades, no
   recortes los espacios, no resuelvas el artefacto de la interfaz en la respuesta. La resolución del
   artefacto se usa **solo** para comprobar la regla (R24). Si normalizaras la respuesta, el humano dejaría
   de poder editar «cualquier campo» con lo que el modelo propuso (R32).
4. **Los problemas se devuelven con el mensaje de la excepción de dominio** (`str(exc)`), no con uno
   inventado: así el borrador dice lo mismo que diría el rechazo del contrato.
5. **No añadas un repositorio de contratos al caso de uso** para «comprobar» el borrador: sin repositorio
   no hay forma de persistirlo por accidente, y el test de la firma lo fija (R3).
6. **El `try/except ValidationError` de `_domain_units` y `_domain_interfaces` no puede tragarse otros
   errores**: solo `ValidationError` (del shared kernel) y solo alrededor de la construcción del `Artifact`
   y de la `InterfaceDeclaration`. Cualquier otra excepción debe subir.
7. **No metas `llm` en el nombre de nada que viva en `application/` o `domain/`**:
   `tests/layout/test_execution_scope.py` prohíbe los indicios de modelo en esas capas
   (`FORBIDDEN_MODEL_HINTS`). El puerto se llama `ContractDrafter` y vive en `contract_drafter.py`.
8. **`tests/layout/test_execution_scope.py` se toca en una sola línea** (§10.1) y
   `tests/execution/test_presentation/test_contracts_routes.py` **no se toca**. Si el implementer necesita
   cambiar cualquier otra aserción existente, es señal de que el diseño se ha torcido: páralo y
   documéntalo.
9. **`alembic check` debe salir 0.** No hay migración (§6.4), pero el defecto histórico fue un modelo sin
   importar: ejecútalo como verificación.
10. **`openapi.yaml` se regenera** con `python scripts/export_openapi.py`; la ruta nueva y los schemas del
    borrador aparecen en el fichero.
11. **El adaptador NO debe volver a duplicar los ayudantes de JSON.** `strip_code_fence`,
    `first_json_value` y `error_message` viven en `coetus.shared.infrastructure.llm_json` y se importan
    (la feature #17 los unificó exactamente para que este adaptador no fuera la tercera copia; el módulo ya
    está en el árbol de trabajo). `shared/` **no se modifica** en esta feature: solo se importa desde el
    adaptador, como ya hacen `LlmAgentRunner` y `LlmTaskClassifier`. Si el módulo no estuviera, **para** y
    repórtalo en vez de escribir una cuarta copia.
12. **Una llamada al modelo por borrador, nunca una por unidad.** Si el implementer se ve tentado de pedir
    una unidad por llamada, está fuera del diseño: R8 fija una sola llamada y su test la cuenta.

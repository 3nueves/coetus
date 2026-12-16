# Design — Feature #7 `ajustes-ejecucion-real`

> Módulo `execution/` (**ya existe** desde las features #4, #5 y #6: contrato, artefactos, propiedad,
> ejecución, criterio, `UnitOutcome`, reparación por niveles y escalada) más el adaptador del
> clasificador de `tasks/` (corrección 2). Esta feature **no añade capacidades nuevas**: arregla tres
> defectos que solo se vieron **ejecutando la aplicación de verdad** contra un modelo local.
>
> El **contrato HTTP existente no cambia** salvo el campo **opcional** del artefacto de la interfaz
> (corrección 1, §7). Ni rutas, ni métodos, ni campos existentes, ni respuestas existentes.

## 1. Lo que ya estaba decidido (y este spec respeta)

| Decisión (documento) | Consecuencia en el código |
|---|---|
| «El contrato es un fichero» y declara las interfaces (§7.2) | El artefacto donde vive la firma es **un dato del contrato**: se declara en la interfaz, viaja con ella y se persiste con el contrato |
| «El contexto viaja por el contrato, no por conversación» (§7.3) | El agente aprende de dónde importar **por el contrato**, sin hablar con nadie: la interfaz lleva su artefacto |
| «La propiedad se **aplica**, no se pide» (§7.5) | La reserva es de la **unidad**; liberar devuelve el artefacto a `libre` **sin cambiar de dueño** (`unit_id` intacto) |
| «El handoff es un cambio de estado + **una línea en el contrato**» (§7.7) | La liberación de artefactos es **un cambio de estado más una línea** en el handoff, igual que entregar |
| Estados del artefacto `libre → reservado → entregado` (§7.1) | La liberación es la transición `reservado → libre`; el artefacto entregado no se toca |
| «El dominio no sabe que existe FastAPI, SQLAlchemy ni `structlog`» (`architecture.md`, principio 1) | La transición `reservado → libre` y la línea de handoff se calculan en el dominio; el repositorio solo las persiste |
| «El logger vive en infraestructura» (principio 4) | El motivo legible de un fallo se construye en el **adaptador** (infraestructura), no en el dominio |
| Catálogo de eventos de `execution` (`architecture.md`): `ArtifactReserved`, `UnitDelivered`, `CriterionFailed`, `UnitRepaired`, `UnitEscalated`, `ExecutionFinished` | Esta feature **no añade eventos**: la liberación es un cambio de estado del contrato, no un hecho nuevo del catálogo |
| «Los tests con fakes, sin red y sin procesos» (`verification.md`) | Los tres arreglos se verifican con `httpx.MockTransport`, repositorios en memoria y SQLite in-memory |

### 1.1 Una decisión de la #6 que esta feature **revierte**, con evidencia

El `design.md` de la #6 (§11.11) descartaba explícitamente «liberar la reserva de los artefactos de
una unidad escalada» con este argumento: *«la reserva es propiedad aplicada (§7.5) y liberarla dejaría
que otro proceso escribiera encima del trabajo de una unidad que está esperando una decisión
humana»*.

La **ejecución real** demostró que el remedio era peor que la enfermedad: la unidad que falla o escala
deja sus artefactos en `reservado` **para siempre**, y como el registro rechaza reservar algo que no
está `libre` (`ArtifactAlreadyReservedError`), **ninguna ejecución posterior del mismo contrato puede
volver a intentarlo**. En la prueba real hubo que liberar los artefactos a mano con SQL.

Esta feature lo revierte con una regla acotada, que conserva lo que la #6 quería proteger:

- La liberación ocurre **solo al terminar la ejecución**, no durante el bucle de reparación: mientras
  una unidad se está reintentando, sus artefactos siguen `reservado`.
- La liberación **no cambia el dueño** (`unit_id` intacto): el trabajo de la unidad escalada sigue
  siendo suyo y el humano decide qué hacer con él.
- La liberación **queda registrada** en el handoff (una línea por unidad), así que el hecho es
  auditable, como cualquier otro cambio de estado.

## 2. Decisiones derivadas (no inventadas) que conviene fijar

Son los puntos donde el encargo fija **qué** debe quedar verdadero pero no **cómo**. El humano puede
corregir cualquiera antes de aprobar.

1. **El artefacto de la interfaz se resuelve al crear el contrato, no en el value object.** El VO
   `InterfaceDeclaration` no conoce las unidades, así que no puede resolver «el primer artefacto de la
   unidad que la produce». La resolución vive en `Contract.__post_init__`, que sí tiene las unidades.
   El campo del VO lleva **valor por defecto `""`** (al final): así todas las construcciones actuales
   (`InterfaceDeclaration(signature=..., produces=..., consumes=...)`) siguen siendo válidas y **no se
   rompe ningún test existente** (criterio de aceptación: «el campo nuevo es opcional»).
2. **La normalización del contrato es idempotente.** `Contract.__post_init__` resuelve los artefactos
   vacíos y reconstruye la lista de interfaces con `dataclasses.replace`. Como un artefacto ya
   resuelto siempre pertenece a su unidad productora, pasar el contrato otra vez por `__post_init__`
   (lo que hace el repositorio al reconstruirlo) no cambia nada.
3. **Una línea de handoff por unidad liberada**, no una línea por ejecución ni por artefacto: es la
   misma granularidad que usa `deliver_unit` («una línea en el contrato» por cambio de estado de una
   unidad, §7.7).
4. **La liberación la dispara `RunExecution` en su `finally`, a través de un método nuevo del puerto
   `ContractRepository`**, no un comando nuevo. Añadir un quinto comando a `application/commands/`
   rompería `tests/layout/test_execution_scope.py`, que fija exactamente cuatro comandos, y la
   liberación no es una operación del orquestador por HTTP: es el cierre de la ejecución (R21).
5. **El arreglo del mensaje vacío vive en cada adaptador.** `LlmAgentRunner` y `LlmTaskClassifier`
   construyen el mensaje del error con un ayudante de módulo propio
   (`str(exc) or type(exc).__name__`). No se toca `RunExecution`: su formato
   `f"{AGENT_FAILED_REASON}: {exc}"` ya produce un motivo no vacío en cuanto el adaptador deja de
   lanzar un error sin mensaje (R13).
6. **El campo `artifact` se añade también a la respuesta del contrato.** La interfaz declara su
   artefacto (R1) y eso solo es observable si `GET /api/v1/contracts/{id}` lo devuelve. Es un campo
   **nuevo** en un `InterfaceResponse` que ya existía: aditivo, no rompe a ningún consumidor.
7. **No hay migración Alembic.** El artefacto de la interfaz viaja dentro de la columna JSON
   `contracts.interfaces` (que ya existe) y la línea de liberación dentro de la columna JSON
   `contracts.handoff_log` (que ya existe). No se añade ninguna tabla ni ninguna columna, así que no
   hace falta migración y `alembic check` debe seguir saliendo 0 (se verifica en `tasks.md`, porque dos
   features atrás hubo un defecto justo por un modelo sin importar en `alembic/env.py`).

## 3. Alcance — ficheros

| Fichero | Acción |
|---|---|
| `src/coetus/execution/domain/value_objects/interface_declaration.py` | **modificar** — campo `artifact` (defecto `""`) |
| `src/coetus/execution/domain/entities/contract.py` | **modificar** — resolver y validar el artefacto; `release_reserved_artifacts()` |
| `src/coetus/execution/domain/entities/artifact.py` | **modificar** — `release()` (`reservado → libre`) |
| `src/coetus/execution/domain/exceptions/contract.py` | **modificar** — `InterfaceArtifactNotOwnedError` |
| `src/coetus/execution/application/dtos/unit_draft.py` | **modificar** — `InterfaceDraft.artifact` (opcional) |
| `src/coetus/execution/application/dtos/contract_result.py` | **modificar** — `InterfaceResult.artifact` |
| `src/coetus/execution/application/commands/create_contract.py` | **modificar** — pasar el artefacto del borrador |
| `src/coetus/execution/application/interfaces/contract_repository.py` | **modificar** — puerto `release_reserved_artifacts` |
| `src/coetus/execution/application/tasks/run_execution.py` | **modificar** — liberar al terminar |
| `src/coetus/execution/infrastructure/repositories/contract_repository.py` | **modificar** — persistir el artefacto y la liberación |
| `src/coetus/execution/infrastructure/adapters/llm_agent_runner.py` | **modificar** — mensaje no vacío y `artefacto` en el payload |
| `src/coetus/execution/infrastructure/presentation/schemas.py` | **modificar** — `artifact` en `InterfaceRequest` (opcional) y `InterfaceResponse` |
| `src/coetus/execution/infrastructure/presentation/routes.py` | **modificar** — pasar el artefacto del cuerpo al borrador |
| `src/coetus/execution/infrastructure/presentation/exception_handlers.py` | **modificar** — registrar `InterfaceArtifactNotOwnedError` en `UNPROCESSABLE_EXCEPTIONS` (§4.4: el registro es clase a clase, la herencia no mapea sola) |
| `src/coetus/tasks/infrastructure/adapters/llm_task_classifier.py` | **modificar** — mensaje no vacío |
| `tests/execution/**`, `tests/tasks/test_infrastructure/test_llm_task_classifier*.py` | tests nuevos y ampliados por capa (§10) |
| `openapi.yaml` | regenerar — `python scripts/export_openapi.py` (el campo nuevo aparece en el schema) |

**No se toca** `src/coetus/agents/`, `src/coetus/teams/`, `src/coetus/shared/`, `docs/`,
`tests/conftest.py`, `tests/layout/test_http_contract.py` (no hay rutas nuevas, R20),
`tests/layout/test_execution_scope.py` (siguen siendo cuatro comandos, R21) ni
`tests/layout/test_layer_dependencies.py`. **No se crea ninguna migración Alembic** (§2.7).

## 4. Dominio (puro, sin IO)

### 4.1 `InterfaceDeclaration` — el artefacto de la firma

```python
# domain/value_objects/interface_declaration.py
@dataclass(frozen=True)
class InterfaceDeclaration:
    """Interfaz declarada: firma, unidades que la producen y consumen y dónde vive la firma."""

    signature: str
    produces: str
    consumes: str
    artifact: str = ""          # nuevo, al final y con defecto: no rompe construcciones previas

    def __post_init__(self) -> None:
        # invariantes actuales intactos:
        #   ValidationError si la firma está vacía
        #   ValidationError si produces == consumes
```

El VO **no** exige el artefacto: la resolución necesita las unidades y ocurre en el `Contract` (§4.2).
Con el valor por defecto, la interfaz sin artefacto sigue siendo construible y el contrato la
completa.

### 4.2 `Contract` — resolver, validar y liberar

```python
# domain/entities/contract.py
@dataclass
class Contract:
    ...
    def __post_init__(self) -> None:
        ...                                    # invariantes actuales, sin cambios
        unit_ids = {unit.id for unit in self.units}
        resolved: list[InterfaceDeclaration] = []
        for interface in self.interfaces:
            if interface.produces not in unit_ids:
                raise UnknownInterfaceUnitError(interface.produces)
            if interface.consumes not in unit_ids:
                raise UnknownInterfaceUnitError(interface.consumes)
            producing = self.find_unit(interface.produces)
            paths = producing.artifact_paths()
            artifact = interface.artifact or (paths[0] if paths else "")
            if artifact not in paths:
                raise InterfaceArtifactNotOwnedError(interface.produces, artifact)
            resolved.append(replace(interface, artifact=artifact))
        self.interfaces = resolved

    def release_reserved_artifacts(self) -> list[str]:
        """Devuelve a libre los artefactos reservados de las unidades no entregadas."""
        lines: list[str] = []
        for unit in self.units:
            reserved = [
                artifact for artifact in unit.artifacts
                if artifact.status.value == RESERVED_STATUS
            ]
            if not reserved:
                continue
            unit.artifacts = [
                artifact.release() if artifact.status.value == RESERVED_STATUS else artifact
                for artifact in unit.artifacts
            ]
            line = f"{unit.id} liberada: {', '.join(artifact.path for artifact in reserved)}"
            self.handoff_log.append(line)
            lines.append(line)
        return lines
```

Detalles que fijan el comportamiento sin ambigüedad:

- **El orden de las validaciones no cambia.** Primero la pertenencia de `produces`/`consumes` a las
  unidades (como hoy: `UnknownInterfaceUnitError`), después la del artefacto
  (`InterfaceArtifactNotOwnedError`). El test existente
  `test_rejects_an_interface_to_an_unknown_unit` sigue viendo `UnknownInterfaceUnitError`.
- **El artefacto resuelto es el primero en orden de declaración** (`Unit.artifact_paths()` ya
  devuelve las rutas «en orden de declaración», §R2).
- **La liberación no distingue quién reservó**, solo el estado: los artefactos de una unidad entregada
  están `entregado` (la entrega exige que todos estén `reservado` y los pasa a `entregado`), así que el
  filtro por estado los deja intactos **por construcción** (R15). No hace falta un `if delivered`.
- **La línea de handoff** (`f"{unit.id} liberada: {paths}"`) la calcula el **dominio**, igual que
  `deliver_unit` calcula la suya; el repositorio solo la persiste (R16, R19).

### 4.3 `Artifact` — la transición `reservado → libre`

```python
# domain/entities/artifact.py
def release(self) -> "Artifact":
    """Devuelve el artefacto libre (reservado → libre)."""
    return replace(self, status=ArtifactStatus(FREE_STATUS))
```

Es la simétrica de `reserve()` y `deliver()`. El artefacto sigue siendo inmutable: liberar es
reemplazar.

### 4.4 Excepción nueva

```python
# domain/exceptions/contract.py
class InterfaceArtifactNotOwnedError(ValidationError):
    """El artefacto declarado en una interfaz no pertenece a la unidad que la produce."""

    def __init__(self, unit_id: str, path: str) -> None:
        super().__init__(
            f"la unidad {unit_id} no posee el artefacto {path} que declara su interfaz"
        )
        self.unit_id = unit_id
        self.path = path
```

Hereda de `ValidationError` (shared kernel), que es la base correcta según `docs/conventions.md`
(`ValidationError → 422`), **pero la herencia no basta para el mapeo HTTP**: el
`exception_handlers.py` de `execution` registra **clase a clase** (`_register`, que itera la tupla) y
Starlette resuelve el handler por **MRO contra los handlers registrados**, así que una subclase de
`ValidationError` que no esté en la tupla responde **500**. Por eso esta feature **sí** toca la capa de
presentación: añade `InterfaceArtifactNotOwnedError` a `UNPROCESSABLE_EXCEPTIONS`
(`infrastructure/presentation/exception_handlers.py`), con su import, y lo fija con un test HTTP
(`test_contracts_routes.py::TestCreateContractEndpoint::test_returns_422_when_the_artifact_is_not_owned_by_the_producing_unit`
y, por el caso de uso real, `::TestCreateContractEndpointWithTheRealUseCase::test_rejects_a_foreign_artifact_with_the_real_use_case`).
Medido: sin ese registro la respuesta era **500**; con él es **422**. Se **reutilizan** todas las demás
excepciones de la #4, #5 y #6.

## 5. Aplicación

### 5.1 `InterfaceDraft` y `InterfaceResult`

```python
# application/dtos/unit_draft.py
@dataclass(frozen=True)
class InterfaceDraft:
    signature: str
    produces: str
    consumes: str
    artifact: str | None = None        # nuevo, opcional: None = resolver por defecto

# application/dtos/contract_result.py
@dataclass(frozen=True)
class InterfaceResult:
    signature: str
    produces: str
    consumes: str
    artifact: str                      # nuevo
```

`InterfaceResult.from_entity` no existe hoy (se construye a mano en `ContractResult.from_entity`); se
añade `artifact=interface.artifact` allí.

### 5.2 `CreateContract`

```python
# application/commands/create_contract.py
interfaces=[
    InterfaceDeclaration(
        signature=interface.signature,
        produces=interface.produces,
        consumes=interface.consumes,
        artifact=interface.artifact or "",      # None → "" → lo resuelve el Contract (R2)
    )
    for interface in interfaces
],
```

El caso de uso **no** resuelve el artefacto: solo transporta lo que le llegó. La resolución es del
agregado (§4.2), que es quien conoce las unidades y quien valida la pertenencia (R3).

### 5.3 Puerto `ContractRepository`

```python
# application/interfaces/contract_repository.py
@abstractmethod
async def release_reserved_artifacts(self, contract_id: str) -> list[str]: ...
```

Devuelve las líneas de handoff escritas (`[]` si no había nada reservado). Es el **único** método
nuevo del puerto; el resto no cambia.

### 5.4 `RunExecution` — liberar al terminar

El cambio está en el `finally` de `execute`, después de cerrar la ejecución y **antes** del commit y
del evento (R18):

```python
finally:
    status = execution.finish()
    await self._execution_repo.finish(execution.id, status.value, execution.finished_at)
    await self._contract_repo.release_reserved_artifacts(contract.id)   # nuevo (R14)
    await self._commit()
    await self._publish_execution_finished(execution)
```

- **No añade commits**: la liberación viaja en el mismo `commit` que ya hacía el `finally`, así que el
  journal de `test_commits_after_every_unit` no cambia.
- **Corre en el camino de éxito y en el de fallo/escalada.** En el camino de éxito no hay nada
  `reservado` (todas las unidades entregadas), así que el método devuelve `[]` y no escribe nada.
- **No hay `if self._contract_repo is not None`**: `execute` ya usa `self._contract_repo` de forma
  incondicional al principio (línea de `find_by_id`).
- El bucle de reparación **no cambia**: la reserva sigue siendo de la unidad y única por unidad.

## 6. Infraestructura

### 6.1 Repositorio del contrato

```python
# infrastructure/repositories/contract_repository.py

async def save(self, contract: Contract) -> None:
    ...                                     # interfaces incluyen "artifact"
    "interfaces": [
        {
            "signature": interface.signature,
            "produces": interface.produces,
            "consumes": interface.consumes,
            "artifact": interface.artifact,       # nuevo
        }
        for interface in contract.interfaces
    ],

async def find_by_id(self, contract_id: str) -> Contract | None:
    ...                                     # tolera contratos guardados antes de esta feature
    InterfaceDeclaration(
        signature=item["signature"],
        produces=item["produces"],
        consumes=item["consumes"],
        artifact=item.get("artifact", ""),    # el Contract lo resuelve si falta
    )

async def release_reserved_artifacts(self, contract_id: str) -> list[str]:
    """Devuelve a libre los artefactos reservados que quedaron colgados y lo registra."""
    contract = await self.find_by_id(contract_id)
    if contract is None:
        return []
    lines = contract.release_reserved_artifacts()        # dominio: transición + líneas
    if not lines:
        return []
    await self._session.execute(
        update(ContractArtifactModel)
        .where(
            ContractArtifactModel.contract_id == contract_id,
            ContractArtifactModel.status == RESERVED_STATUS,
        )
        .values(status=FREE_STATUS)
    )
    await self._session.execute(
        update(ContractModel)
        .where(ContractModel.id == contract_id)
        .values(
            handoff_log=list(contract.handoff_log),
            updated_at=datetime.now(timezone.utc),
        )
    )
    return lines
```

- **Compatibilidad hacia atrás sin migración** (§2.7): `item.get("artifact", "")` hace que un contrato
  guardado por las features #4–#6 (que no tiene la clave) se lea igual y el `Contract` resuelva el
  artefacto por defecto. La columna `interfaces` es `JSON`, así que una clave más no exige DDL.
- El `UPDATE` de artefactos y el del handoff van en la **misma transacción** que el resto del cierre
  (el `commit_fn` los confirma juntos).

### 6.2 El payload del agente lleva el artefacto

```python
# infrastructure/adapters/llm_agent_runner.py — _context_payload
"interfaces": [
    {
        "firma": interface.signature,
        "produce": interface.produces,
        "consume": interface.consumes,
        "artefacto": interface.artifact,      # nuevo (R7): de aquí importa el agente
    }
    for interface in context.interfaces
],
```

No cambia ni el número de llamadas (sigue siendo **una** por intento), ni el esquema de la respuesta,
ni el `response_format`, ni el `SYSTEM_PROMPT`.

### 6.3 Mensaje no vacío en los dos adaptadores

Mismo patrón en `execution/infrastructure/adapters/llm_agent_runner.py` y en
`tasks/infrastructure/adapters/llm_task_classifier.py`:

```python
def _error_message(exc: Exception) -> str:
    """Mensaje del error; si la excepción no trae ninguno, al menos su tipo."""
    return str(exc) or type(exc).__name__
```

y en el `except` de la llamada:

```python
except httpx.HTTPError as exc:
    logger.warning("agent_runner_call_failed", unit_id=context.unit_id, error=str(exc))
    raise AgentRunError(_error_message(exc)) from exc
```

```python
except httpx.HTTPError as exc:
    logger.warning("classifier_call_failed", error=str(exc))
    raise ClassifierUnavailableError(_error_message(exc)) from exc
```

Un `httpx.ReadTimeout()` sin argumentos tiene `str(exc) == ""`, así que el mensaje pasa a ser
`"ReadTimeout"` (R10, R11) y el motivo de la unidad deja de ser `el agente no completó la unidad: `
(R13). Con mensaje (`httpx.ConnectError("sin red")`) se conserva tal cual (R12). El ayudante es
**local a cada adaptador**: `tasks` no puede importar `application/` de `execution` (regla de
dependencia) y el alcance de esta feature no incluye `shared/`.

### 6.4 Sin migración Alembic

No hay tabla ni columna nueva. Se verifica con `alembic check` (debe salir 0) en `tasks.md`; el
`alembic/env.py` ya importa `coetus.execution.infrastructure.persistence.models` (comprobado).

## 7. Presentación

### 7.1 Schemas

```python
# infrastructure/presentation/schemas.py
class InterfaceRequest(BaseModel):
    """Interfaz declarada en el contrato."""
    signature: str = Field(..., min_length=1, max_length=255)
    produces: str = Field(..., min_length=1, max_length=64)
    consumes: str = Field(..., min_length=1, max_length=64)
    artifact: str | None = Field(default=None, max_length=512)     # nuevo, OPCIONAL

class InterfaceResponse(BaseModel):
    """Interfaz declarada en el contrato."""
    signature: str
    produces: str
    consumes: str
    artifact: str                                                   # nuevo
```

`ContractResponse.from_dto` añade `artifact=interface.artifact`.

### 7.2 El cambio declarado en el contrato HTTP (el único)

- **Qué se añade:** el campo `artifact` a la interfaz, **opcional** en el cuerpo de
  `POST /api/v1/contracts` y **presente** en las respuestas de `POST /api/v1/contracts` y
  `GET /api/v1/contracts/{contract_id}`.
- **Por qué es necesario:** sin él el agente no sabe de qué fichero importar (evidencia 1) y el
  criterio de aceptación «la interfaz declara en qué artefacto vive la firma» no es observable.
- **Por qué no rompe el contrato:** no se quita ni se renombra ningún campo, no cambia ningún tipo ni
  ninguna ruta ni ningún método; el campo nuevo de la **petición** tiene valor por defecto (un cuerpo
  sin `artifact` se acepta igual que hoy y el sistema resuelve el primero de la unidad productora) y el
  de la **respuesta** es aditivo (un consumidor que lo ignore sigue funcionando).
- **Alternativa descartada:** resolver el artefacto solo en el payload del modelo, sin declararlo en el
  contrato. Descartada en §11.3.

La ruta `POST /api/v1/contracts` pasa el campo del cuerpo al borrador:

```python
InterfaceDraft(
    signature=interface.signature,
    produces=interface.produces,
    consumes=interface.consumes,
    artifact=interface.artifact,        # nuevo
)
```

`openapi.yaml` se regenera.

## 8. Trazabilidad con los criterios de aceptación de `feature_list.json`

| Criterio de aceptación | Requirements |
|---|---|
| La interfaz del contrato declara en qué artefacto vive la firma, y se valida que ese artefacto sea de la unidad que la produce | R1, R2, R3, R5, R9 |
| El contexto del agente (y el cuerpo de la petición al modelo) incluye, por cada interfaz que consume, el artefacto donde está definida | R6, R7 |
| El contexto sigue sin llevar el título, el criterio ni el agente de las otras unidades | R8, R24 |
| Un fallo del agente o del clasificador lleva siempre un motivo no vacío, incluido el tipo de excepción cuando el mensaje viene vacío | R10, R11, R12, R13 |
| Cuando una ejecución termina con unidades fallidas o escaladas, sus artefactos reservados vuelven a libre y queda registrado | R14, R15, R16, R18, R19 |
| Una ejecución posterior puede tomar esos artefactos sin cirugía manual | R17 |
| El contrato HTTP existente no cambia (el campo nuevo de la interfaz es opcional) | R4, R20, R21, R22 |

## 9. Dependencias con las features #4, #5 y #6

Esta feature **da por hechos**: `Contract` con `units`, `interfaces`, `member_ids`, `find_unit`,
`reserve_artifact`, `deliver_unit`; `Unit.artifact_paths()`; `Artifact.reserve()`/`deliver()`;
`ArtifactStatus`, `FREE_STATUS`, `RESERVED_STATUS`, `DELIVERED_STATUS`, `UnitStatus`,
`DELIVERED_UNIT_STATUS`; `InterfaceDeclaration`, `ContractRepository`, `CreateContract`,
`InterfaceDraft`, `InterfaceResult`, `ContractResult`, `ReserveArtifact`, `DeliverUnit`,
`RunExecution` con su `finally`, `LlmAgentRunner._context_payload`, `AgentRunError`,
`LlmTaskClassifier`, `ClassifierUnavailableError` y el `exception_handlers.py` que mapea
`ValidationError` a 422.

Los nombres se han **comprobado contra el código ya escrito** (`interface_declaration.py`,
`contract.py`, `artifact.py`, `exceptions/contract.py`, `unit.py`, `unit_draft.py`,
`contract_result.py`, `create_contract.py`, `contract_repository.py` (puerto e impl),
`run_execution.py`, `llm_agent_runner.py`, `llm_task_classifier.py`, `schemas.py`, `routes.py`,
`tests/execution/**`, `tests/tasks/test_infrastructure/test_llm_task_classifier*.py`). Si el
implementer encuentra una desviación, ajusta la llamada **sin cambiar el diseño** y lo documenta en
`progress/impl_ajustes-ejecucion-real.md`.

## 10. Tests (por capa)

| Fichero | Qué fija | Requirements |
|---|---|---|
| `tests/execution/test_domain/test_interface_declaration.py` | El VO acepta el artefacto y lo guarda; sin artefacto el defecto es `""`; la firma vacía y `produces == consumes` siguen rechazándose; el VO es inmutable | R1, R9 |
| `tests/execution/test_domain/test_contract_creation.py` (**ampliar**) | El contrato resuelve el artefacto vacío al **primero** de la unidad productora; un artefacto explícito y válido se conserva; un artefacto que no es de la unidad productora lanza `InterfaceArtifactNotOwnedError`; una interfaz con `produces` desconocido sigue lanzando `UnknownInterfaceUnitError`; la resolución es idempotente (reconstruir el contrato no la cambia) | R1, R2, R3, R9 |
| `tests/execution/test_domain/test_contract_registry.py` (**ampliar**) | `release_reserved_artifacts` devuelve a `libre` los reservados de la unidad no entregada, deja intactos los de una unidad entregada y añade **una línea por unidad** al handoff; sin reservas devuelve `[]` y no escribe nada; liberar no cambia el dueño ni la estructura declarada | R14, R15, R16, R19 |
| `tests/execution/test_domain/test_agent_context.py` (**ampliar**) | El contexto lleva el artefacto de cada interfaz (construido desde un `Contract`); sigue sin llevar título, agente ni criterio de las otras unidades; el artefacto de la interfaz es la **única** ruta ajena que aparece | R6, R8 |
| `tests/execution/test_use_cases/test_create_contract.py` (**ampliar**) | Un `InterfaceDraft` sin artefacto crea la interfaz con el primero de la unidad productora; con artefacto explícito lo respeta; el DTO de salida lleva el artefacto | R1, R2, R4 |
| `tests/execution/test_use_cases/test_run_execution.py` (**ampliar**) | Con los repositorios en memoria: una ejecución con una unidad fallida/escalada deja sus artefactos en `libre` y añade la línea de liberación; una ejecución **posterior** sobre el mismo contrato vuelve a reservarlos y los entrega (R17); una ejecución completa (todo entregado) **no** escribe ninguna línea de liberación; los artefactos de una unidad ya entregada no se tocan; el commit sigue siendo uno por unidad más el del cierre | R13, R14, R15, R16, R17, R18, R23 |
| `tests/execution/test_infrastructure/test_contract_repository.py` (**ampliar**) | SQLite in-memory: el artefacto de la interfaz sobrevive al viaje de ida y vuelta; un contrato guardado **sin** la clave `artifact` se lee y el `Contract` lo resuelve; `release_reserved_artifacts` pasa los reservados a `libre`, escribe la línea y devuelve `[]` cuando no hay nada que liberar | R5, R14, R16, R19 |
| `tests/execution/test_infrastructure/test_llm_agent_runner.py` (**ampliar**) | Con `httpx.MockTransport` (**sin red**): el cuerpo de la petición lleva `artefacto` en cada interfaz; un `httpx.ReadTimeout()` sin mensaje se traduce en `AgentRunError` cuyo mensaje contiene `ReadTimeout`; con mensaje se conserva; sigue siendo **una** petición por intento | R7, R10, R12 |
| `tests/tasks/test_infrastructure/test_llm_task_classifier.py` (**ampliar**) | Con `httpx.MockTransport` (**sin red**): un `httpx.ReadTimeout()` sin mensaje se traduce en `ClassifierUnavailableError` cuyo mensaje contiene `ReadTimeout`; con mensaje se conserva | R11, R12 |
| `tests/execution/test_presentation/test_contracts_routes.py` (**ampliar**) | `POST /api/v1/contracts` sin `artifact` → 201 y el artefacto resuelto en la respuesta; con `artifact` → se respeta; `GET` devuelve el artefacto; un `artifact` ajeno a la unidad productora → **422** (el handler registrado clase a clase, no por herencia); el router sigue declarando **solo** `GET` y `POST`; además, con el **caso de uso real** cableado, la resolución y el rechazo son observables por HTTP (R4) | R3, R4, R20 |
| `tests/layout/test_http_contract.py` (**sin cambios**) | `EXISTING_PAIRS` intacto y las rutas de `contracts` y `executions` sin cambios: no hay rutas nuevas | R20 |
| `tests/layout/test_execution_scope.py` (**sin cambios**) | Los comandos siguen siendo los cuatro (la liberación no añade caso de uso); el dominio y la aplicación no importan red ni procesos; los únicos adaptadores con IO siguen siendo el del agente y el del criterio | R21, R22 |
| `tests/layout/test_layer_dependencies.py` (**sin cambios**) | El dominio de `execution` sigue sin frameworks, sin logging y sin capas externas | R22 |

### 10.1 Aserciones existentes que **cambian** (R24, documentadas)

Cambian porque fijan el comportamiento **defectuoso** que esta feature corrige; el resto de la suite
debe seguir verde sin tocarse:

| Test | Antes | Después |
|---|---|---|
| `test_run_execution.test_a_red_criterion_does_not_deliver_the_unit` | `artifact_statuses["src/u1.py"] == RESERVED_STATUS` | `== FREE_STATUS` (la unidad no se entregó: el artefacto se libera) |
| `test_run_execution.test_an_agent_failure_keeps_the_execution_going` | `artifact_statuses["src/u1.py"] == RESERVED_STATUS` | `== FREE_STATUS` |
| `test_run_execution.test_a_foreign_file_from_the_agent_fails_the_unit` | `handoff_log == []` | el handoff lleva la línea de liberación de `u1` |
| `test_run_execution.test_the_structure_survives_a_failed_run` | `handoff_log == []` | el handoff lleva la línea de liberación de `u1` (**una**, no dos: `u1` escala y el `break` impide que `u2` llegue a reservar; el snapshot de la estructura sigue igual) |
| `test_run_execution.test_the_agent_only_sees_its_own_unit_and_its_interfaces` | `"src/u1.py" not in str(second)` | `src/u1.py` **sí** aparece, pero **solo** como el artefacto declarado de la interfaz `saluda(nombre)`; el título y el agente de `u1` siguen sin aparecer |
| `test_contracts_routes._contract_result` | `InterfaceResult(...)` sin `artifact` | pasa `artifact="src/u1.py"` (constructor del DTO, no aserción) |
| `test_run_execution.InMemoryContractRepository` | — | implementa el método nuevo `release_reserved_artifacts` (el ABC no se puede instanciar sin él) |

`tests/execution/test_domain/test_agent_context.py` y
`tests/execution/test_infrastructure/test_llm_agent_runner.py` construyen interfaces **sin** artefacto
(`artifact=""`), así que sus aserciones actuales de «nada de las otras unidades» siguen pasando; se les
**añaden** casos que fijan el artefacto declarado.

## 11. Alternativas descartadas

1. **Liberar los artefactos dentro del bucle de reparación** (al fallar cada intento). Descartada:
   mientras una unidad se reintenta sus artefactos deben seguir `reservado` (es la propiedad aplicada
   de §7.5 y lo que hace segura la reserva única por unidad); liberarlos ahí abriría una ventana en la
   que otro proceso escribe encima del trabajo en curso. La liberación es del **cierre** de la
   ejecución, no del intento.
2. **Un comando nuevo `ReleaseReservations`** en `application/commands/`. Descartada: la liberación no
   es una operación del orquestador por HTTP, es el cierre de la ejecución; además añadiría un quinto
   comando y rompería `tests/layout/test_execution_scope.py`, que fija exactamente cuatro (R21). El
   patrón correcto es un método del puerto del contrato, que la ejecución invoca en su `finally`.
3. **Declarar el artefacto solo en el payload del modelo** (calcularlo en el adaptador a partir de la
   unidad productora, sin guardarlo en el contrato). Descartada: el adaptador no conoce las demás
   unidades (el contexto es **cerrado**, R14 de la #5), así que no puede resolver a qué artefacto
   pertenece la firma de una interfaz que **consume**. La información tiene que viajar en la interfaz,
   y la interfaz es parte del contrato (§7.2).
4. **Exigir el artefacto en el value object** (`artifact: str` sin defecto). Descartada: rompería todas
   las construcciones actuales (`InterfaceDeclaration(signature, produces, consumes)`) y el criterio de
   aceptación pide que el campo sea **opcional** para no romper contratos ni tests existentes. El VO
   no puede resolver el defecto (no conoce las unidades); el contrato sí.
5. **Un campo nuevo en la tabla de unidades o una tabla `contract_interfaces`.** Descartada: la
   interfaz ya vive en la columna JSON `contracts.interfaces`; una clave más no necesita DDL, y una
   tabla aparte sería un `JOIN` y un modelo más para un dato que siempre se lee con el contrato. Por
   eso esta feature **no** lleva migración (§6.4).
6. **Arreglar el mensaje vacío en `RunExecution`** (formatear el tipo de excepción al construir el
   motivo) en vez de en los adaptadores. Descartada: el defecto está en el **origen** (el adaptador
   lanza `AgentRunError(str(exc))` con `str(exc)` vacío) y arreglarlo en el origen hace que el motivo
   sea legible allí donde se lea, no solo en el resultado de la unidad; además `tasks` no puede
   compartir un ayudante con `execution` (regla de dependencia) y `shared/` queda fuera del alcance.
7. **Un ayudante compartido en `shared/infrastructure/`** para el mensaje no vacío. Descartada por
   alcance: el encargo limita los cambios al módulo `execution` y a los adaptadores del clasificador
   de `tasks`. El ayudante es de dos líneas y se duplica en cada adaptador.
8. **Liberar solo los artefactos de las unidades del plan de esa ejecución.** Descartada por
   complejidad sin beneficio: el registro solo guarda el estado, no la ejecución que reservó, y el
   sistema tiene **un solo escritor** del contrato (§7.4); la regla por estado (`reservado → libre` de
   las unidades no entregadas) es la misma que pide el criterio de aceptación y no necesita más
   información.

## 12. Riesgos y notas para el implementer

1. **`Contract.__post_init__` muta `self.interfaces`.** Es correcto (la entidad no es `frozen` y el
   agregado normaliza en su construcción) pero conviene no leer `self.interfaces` antes de la
   normalización. La normalización es **idempotente** (§2.2): el repositorio reconstruye el agregado en
   cada lectura.
2. **El orden de las validaciones importa.** `UnknownInterfaceUnitError` (unidad desconocida) **antes**
   que `InterfaceArtifactNotOwnedError` (artefacto ajeno), o el test
   `test_rejects_an_interface_to_an_unknown_unit` cambia de excepción.
3. **`alembic check` debe salir 0.** No hay columnas nuevas, pero el defecto histórico fue un modelo sin
   importar; comprueba que `alembic/env.py` sigue importando los modelos de `execution` y ejecuta
   `alembic check` como verificación (no como paso de migración).
4. **El payload del modelo y el contexto son la misma información.** El `artefacto` se añade **solo**
   en `_context_payload`; no añadas nada más al contexto (R8): ni el título, ni el agente, ni el
   criterio, ni los artefactos-propios de las otras unidades.
5. **La liberación no debe crear un commit extra.** Va en el `finally` de `execute`, en la misma
   transacción que `finish()`; `test_commits_after_every_unit` fija el número de commits.
6. **El `InMemoryContractRepository` de los tests** implementa el ABC: sin el método nuevo, el test no
   arranca. Actualízalo junto con el puerto.
7. **`openapi.yaml`** se regenera con `python scripts/export_openapi.py`; el campo `artifact` aparece en
   el schema de la interfaz (opcional en la petición, presente en la respuesta).

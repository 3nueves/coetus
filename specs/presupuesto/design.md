# Design — Feature #10 `presupuesto`

> Modulo `execution/` (**ya existe** desde las features #4–#9: contrato, artefactos, propiedad,
> unidades, interfaces, ejecucion, criterio, reparacion, escalada y borrador asistido), el modulo
> `tasks/` (su clasificador), `config/settings.py`, `.env.example` y **dos ficheros nuevos del shared
> kernel**.
>
> Esta feature **no añade capacidades de negocio**: añade **medida y limite**. La ejecucion deja de
> ser un gasto sin fondo: acumula lo que cuesta (por intento, el original y los reintentos de la #6),
> para al alcanzar un techo configurable y devuelve el gasto en la respuesta.
>
> El **contrato HTTP existente no cambia**: ninguna ruta, ningun metodo y ningun campo existente. La
> respuesta de la ejecucion gana **campos nuevos** (§9) y `openapi.yaml` se regenera.

## 1. Lo que ya estaba decidido (y este spec respeta)

| Decision (documento) | Consecuencia en el codigo |
|---|---|
| «Escribir el codigo: si, **unico gasto irreducible**» (§4.2) | El gasto que se mide es el de las llamadas al modelo: el agente (una por intento) y, aparte, el clasificador y el redactor |
| «Se repara por unidad, de barato a caro» y **2 reintentos** por unidad (§8.3, §8.5) | El gasto se acumula **por intento** (`original`, `n1`, `n2`, `n3`), no por unidad: es donde se va el dinero |
| «Al agotarse: **para y avisa** con el estado y el motivo» (§8.5) | El techo de tokens usa el **mismo** camino que el presupuesto de reintentos: `UnitOutcome.escalated` + `break` en `execute` + la ejecucion cierra `escalada` |
| «El dominio no sabe que existe FastAPI, SQLAlchemy ni `structlog`» (`architecture.md`, principio 1) | La acumulacion (`TokenUsage.__add__`, `Execution.record_usage`) y el corte (`token_budget_exhausted`) son **puros**; el uso entra por los adaptadores y el techo por el constructor |
| «El logger vive en infraestructura» (principio 4) | El prompt y el esquema del proveedor se leen en el **adaptador**; el dominio nunca ve la respuesta HTTP |
| «**No** dupliques el dato: la fuente de verdad manda» (`AGENTS.md` de este repo) | El gasto por intento se guarda **una vez** (en el intento) y el total de la ejecucion es el **acumulador** que el agregado mantiene y persiste |
| «Los tests con fakes, sin red y sin procesos» (`verification.md`) | El corte se prueba con fakes de los cuatro puertos; los adaptadores con `httpx.MockTransport` |
| Catalogo de eventos de `execution`: `ArtifactReserved`, `UnitDelivered`, `CriterionFailed`, `UnitRepaired`, `UnitEscalated`, `ExecutionFinished` | Esta feature **no añade eventos**: la escalada por presupuesto es un `UnitEscalated` mas (el catalogo es una lista cerrada) |
| `tests/layout/test_http_contract.py` congela las rutas | No se toca ninguna ruta: solo campos **nuevos** en `ExecutionResponse` |

## 2. Decisiones derivadas (no inventadas) que conviene fijar

Son los puntos donde el encargo fija **que** debe quedar verdadero pero no **como**. El humano puede
corregir cualquiera antes de aprobar.

1. **El value object del uso vive en el shared kernel** (`shared/domain/token_usage.py`). El uso de
   tokens lo producen los adaptadores de **dos** modulos (`tasks` y `execution`) y lo consumen el
   dominio, la aplicacion y la presentacion. Ponerlo en `execution/domain/` obligaria a `tasks` a
   importar el dominio de `execution` (una inversion entre modulos: `execution` ya importa
   `tasks.domain.value_objects.required_profile` en `repair.py`) y ponerlo en `tasks/` al reves. El
   kernel es el sitio del vocabulario compartido y tiene precedente inmediato: la #17 movio los
   ayudantes de parseo a `shared/infrastructure/llm_json.py` por exactamente esta razon. La feature
   toca **dos ficheros nuevos** del kernel y **dos lineas** de `docs/architecture.md` (§3), que es la
   unica desviacion del alcance literal del encargo.
2. **El estimador tambien vive en el kernel, pero en infraestructura**
   (`shared/infrastructure/llm_usage.py`): lee el bloque `usage` de una respuesta del proveedor y
   estima cuando no viene. Es tecnico (conoce el nombre de las claves del proveedor) y solo lo usan
   adaptadores, asi que no puede vivir en `shared/domain/`; y como lo usan adaptadores de dos modulos,
   tampoco en uno de ellos.
3. **La estimacion es conservadora y se declara.** `estimated_usage` cuenta **3 caracteres por
   token** (el ratio real de castellano y codigo esta entre 3,5 y 4), asi que **sobreestima**: el
   techo se alcanza antes, nunca despues. Con 0 caracteres estima 0 tokens. Se documenta en
   `.env.example` y en el §8.2, **no** en la respuesta (§12.5).
4. **El gasto se acumula por intento y el acumulador de la ejecucion es un campo del agregado.**
   `UnitAttempt.usage` (por intento) es el **dato**; `Execution.tokens_spent` es el **acumulador** que
   el bucle actualiza intento a intento y que el repositorio persiste. El total de una unidad es una
   **propiedad derivada** (`UnitOutcome.tokens_spent`), no un campo: no puede desincronizarse. El
   unico dato materializado de mas es el acumulador de la ejecucion, y su equivalencia con la suma de
   los intentos queda fijada por un test (§11).
5. **El techo se comprueba antes de gastar, no despues de gastar.** Dos comprobaciones: al **empezar**
   la unidad (si el techo ya esta agotado, la unidad escala **sin llamar al agente**, R18) y **tras un
   intento fallido** (antes de decidir el siguiente reintento, R16). Asi el corte nunca paga un intento
   que ya no sirve, y el intento que agota el techo queda registrado con su uso.
6. **Un intento que pasa se entrega aunque el techo este agotado** (R20). El gasto ya esta hecho y
   entregar no cuesta nada mas; escalar una unidad cuyo criterio paso seria tirar el trabajo bueno
   (el espiritu de §8.4).
7. **Un fallo del agente no informa uso: el intento se registra con uso cero.** No hay respuesta que
   medir (`AgentRunError` no trae `usage`) y la unidad **no se reintenta** (regla de la #5/#6), asi que
   el gasto queda acotado por el numero de unidades. Es una decision explicita y documentada, no un
   olvido (§13.7).
8. **El coste es estimado y se calcula con una funcion pura de dominio** (`estimated_cost`), con el
   precio que llega del ajuste. El dominio no lee el entorno: el precio entra por el constructor del
   caso de uso (wiring de `main.py`/`deps.py`). Sin precio configurado, el coste es `null` (R5): la
   respuesta informa **solo** de los tokens.
9. **El clasificador y el redactor devuelven su uso pero no entran en el techo.** Ocurren **antes** y
   **fuera** de la ejecucion (crear la tarea, redactar el borrador), asi que sumarlos exigiria
   persistir su gasto en `tasks` y en el contrato y cambiar dos contratos HTTP congelados. Su uso
   queda disponible en sus DTOs para las features #15 (A/B) y #16 (tablero) (§12.6).
10. **El techo es un ajuste de entorno, no un campo de la peticion.** `POST /api/v1/executions` no
    cambia (R29): un techo por peticion seria un campo nuevo en el cuerpo, y el encargo pide un ajuste
    configurable (`EXECUTION_MAX_TOKENS`).
11. **El techo por defecto es finito pero generoso** (`200000` tokens). Una ejecucion normal (tres
    unidades con reintentos) ronda los 50 000 tokens, asi que el valor por defecto **no corta el uso
    normal** y a la vez deja de ser un gasto sin fondo. `0` desactiva el techo (R2).
12. **El orden de las escaladas no cambia.** Tras un criterio en rojo, la primera comprobacion sigue
    siendo el fallo de interfaz (regla de la #6: no se reintenta) y despues el techo de tokens, el
    techo global de reintentos y el presupuesto por unidad. Una interfaz rota escala por interfaz
    aunque el techo este agotado: el motivo sigue siendo el mas especifico.

## 3. Alcance — ficheros

| Fichero | Accion |
|---|---|
| `src/coetus/shared/domain/token_usage.py` | **crear** — `TokenUsage` (VO puro) |
| `src/coetus/shared/infrastructure/llm_usage.py` | **crear** — `provider_usage`, `estimated_usage` |
| `src/coetus/execution/domain/services/token_budget.py` | **crear** — `token_budget_exhausted`, `estimated_cost` (puras) |
| `src/coetus/execution/domain/value_objects/unit_attempt.py` | **modificar** — campo `usage` |
| `src/coetus/execution/domain/entities/unit_outcome.py` | **modificar** — `TOKEN_BUDGET_EXHAUSTED_REASON` y la propiedad `tokens_spent` |
| `src/coetus/execution/domain/entities/execution.py` | **modificar** — campo `tokens_spent` y `record_usage` |
| `src/coetus/execution/application/interfaces/execution_repository.py` | **modificar** — `record_usage` |
| `src/coetus/execution/application/tasks/run_execution.py` | **modificar** — `max_tokens`, acumulacion y corte |
| `src/coetus/execution/application/dtos/agent_run_dto.py` | **modificar** — `usage` |
| `src/coetus/execution/application/dtos/execution_dto.py` | **modificar** — `TokenUsageDTO` y los campos nuevos |
| `src/coetus/execution/application/queries/get_execution.py` | **modificar** — `price_per_million_tokens` |
| `src/coetus/execution/application/commands/launch_execution.py` | **modificar** — `price_per_million_tokens` |
| `src/coetus/execution/infrastructure/adapters/llm_agent_runner.py` | **modificar** — el uso de la llamada |
| `src/coetus/execution/infrastructure/adapters/llm_contract_drafter.py` | **modificar** — el uso de la llamada (fichero de la #9) |
| `src/coetus/execution/infrastructure/persistence/models.py` | **modificar** — columna `tokens_spent` |
| `src/coetus/execution/infrastructure/repositories/execution_repository.py` | **modificar** — `record_usage` y el mapeo del uso |
| `src/coetus/execution/infrastructure/presentation/schemas.py` | **modificar** — `TokenUsageResponse` y los campos nuevos |
| `src/coetus/execution/infrastructure/presentation/deps.py` | **modificar** — el precio a los dos casos de uso |
| `src/coetus/tasks/application/dtos/classified_task.py` | **modificar** — `usage` |
| `src/coetus/tasks/infrastructure/adapters/llm_task_classifier.py` | **modificar** — el uso de la llamada |
| `src/coetus/config/settings.py` | **modificar** — dos ajustes |
| `.env.example` | **modificar** — dos variables documentadas |
| `src/coetus/main.py` | **modificar** — `app.state.price_per_million_tokens` y `max_tokens` en `RunExecution` |
| `alembic/versions/0005_presupuesto.py` | **crear** — la columna del gasto acumulado |
| `docs/architecture.md` | **modificar** — el arbol del shared kernel lista los dos ficheros nuevos (dos lineas) |
| `openapi.yaml` | **regenerar** — `python scripts/export_openapi.py` |

**No se toca** `src/coetus/agents/`, `src/coetus/teams/`, el resto de `src/coetus/shared/`,
`src/coetus/execution/infrastructure/adapters/shell_criterion_verifier.py`, `alembic/env.py` (los
modelos de `execution` **ya estan importados**), `docs/` salvo las dos lineas de
`docs/architecture.md`, `tests/layout/test_http_contract.py`, `tests/layout/test_execution_scope.py`,
`tests/execution/test_presentation/test_contracts_routes.py`, las rutas y los campos existentes.

## 4. Shared kernel (puro y tecnico)

### 4.1 `TokenUsage` — el uso de una llamada

```python
# shared/domain/token_usage.py
@dataclass(frozen=True)
class TokenUsage:
    """Uso de tokens de una llamada al modelo: los de entrada y los de salida."""

    input_tokens: int
    output_tokens: int

    def __post_init__(self) -> None:
        if self.input_tokens < 0 or self.output_tokens < 0:
            raise ValidationError(
                f"el uso de tokens no puede ser negativo: "
                f"{self.input_tokens}/{self.output_tokens}"
            )

    @property
    def total(self) -> int:
        """Tokens totales de la llamada."""
        return self.input_tokens + self.output_tokens

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        """Suma dos usos: es como se acumula el gasto de una ejecucion."""
        return TokenUsage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
        )

    @classmethod
    def zero(cls) -> "TokenUsage":
        """Uso nulo: el punto de partida de la acumulacion."""
        return cls(0, 0)
```

`ValidationError` es la del shared kernel (`coetus.shared.domain.exceptions`): el kernel valida sus
propios tipos. Sin frameworks, sin IO y sin logger (R30, R32).

### 4.2 `llm_usage` — leer el uso del proveedor o estimarlo

```python
# shared/infrastructure/llm_usage.py
CONSERVATIVE_CHARS_PER_TOKEN = 3


def provider_usage(data: Mapping[str, object]) -> TokenUsage | None:
    """Uso que reporta el proveedor (bloque `usage` de la respuesta), o None si no lo trae."""


def estimated_usage(prompt: str, response: str) -> TokenUsage:
    """Estimacion conservadora del uso a partir del prompt y de la respuesta."""
```

- `provider_usage` lee `data["usage"]["prompt_tokens"]` y `["completion_tokens"]` (los nombres del
  formato OpenAI-compatible, que es el que sirven OpenRouter y LM Studio: el proyecto habla siempre
  contra `{base_url}/chat/completions`). Devuelve `None` si el bloque no esta, si no es un objeto o si
  alguno de los dos valores no es un entero no negativo: en ese caso el adaptador **estima** (R7, R8).
- `estimated_usage` cuenta `ceil(len(texto) / CONSERVATIVE_CHARS_PER_TOKEN)` por prompt y por
  respuesta, con `3` caracteres por token: **sobreestima** a proposito (R9, §2.3). Un texto vacio
  estima 0 tokens.

Es un ayudante de adaptadores, igual que `llm_json.py` de la #17: puro, sin red y sin dependencias
nuevas.

## 5. Dominio de `execution` (puro, sin IO)

### 5.1 `token_budget` — el techo y el coste

```python
# domain/services/token_budget.py
NO_CEILING = 0
TOKENS_PER_MILLION = 1_000_000
PRICE_DECIMALS = 6


def token_budget_exhausted(spent: TokenUsage, max_tokens: int) -> bool:
    """Si el gasto acumulado ya alcanzo el techo (0 significa sin techo)."""
    if max_tokens <= NO_CEILING:
        return False
    return spent.total >= max_tokens


def estimated_cost(tokens: TokenUsage, price_per_million_tokens: float) -> float | None:
    """Coste estimado en dolares, o None si no hay precio configurado."""
    if price_per_million_tokens <= 0:
        return None
    return round(tokens.total * price_per_million_tokens / TOKENS_PER_MILLION, PRICE_DECIMALS)
```

Sincronas, puras y sin logger: es la unica regla nueva de dominio de esta feature (R2, R5, R6, R16,
R19, R30). El nombre `token_budget_exhausted` evita la colision con `budget_exhausted` de
`domain/services/repair.py` (que cuenta **reintentos**, no tokens).

### 5.2 El uso en el intento

```python
# domain/value_objects/unit_attempt.py — campo nuevo, AL FINAL
@dataclass(frozen=True)
class UnitAttempt:
    level: str
    agent_id: str
    passed: bool
    reason: str | None
    criterion_log: str
    usage: TokenUsage = field(default_factory=TokenUsage.zero)   # NUEVO
```

Es un dato del intento (R13) y su valor por defecto deja **validas** todas las construcciones que ya
existen (los tests de la #6, los intentos de un fallo del agente). El VO es de otro modulo del kernel,
no de `execution`: por eso no hay ninguna dependencia nueva entre modulos.

### 5.3 El gasto de la unidad y el motivo de la escalada

```python
# domain/entities/unit_outcome.py
TOKEN_BUDGET_EXHAUSTED_REASON = "la ejecucion agoto su techo de tokens"   # NUEVO

@dataclass(frozen=True)
class UnitOutcome:
    ...
    @property
    def tokens_spent(self) -> TokenUsage:
        """Gasto de la unidad: la suma del uso de todos sus intentos."""
        total = TokenUsage.zero()
        for attempt in self.attempts:
            total = total + attempt.usage
        return total
```

`tokens_spent` es una **propiedad** (R15): derivarla del intento impide que el total de una unidad se
desincronice de sus intentos. El motivo nuevo se suma a los que ya existen
(`BUDGET_EXHAUSTED_REASON`, `GLOBAL_BUDGET_EXHAUSTED_REASON`, ...) y se usa como cualquier otro: la
unidad escalada **exige** un motivo no vacio (`EmptyEscalationReasonError`, #6).

### 5.4 El acumulador de la ejecucion

```python
# domain/entities/execution.py — campo nuevo, AL FINAL
@dataclass
class Execution:
    ...
    tokens_spent: TokenUsage = field(default_factory=TokenUsage.zero)   # NUEVO

    def record_usage(self, usage: TokenUsage) -> None:
        """Suma el uso de un intento al gasto de la ejecucion."""
        if self.status.value != RUNNING_EXECUTION_STATUS:
            raise ExecutionAlreadyStartedError(self.id)
        self.tokens_spent = self.tokens_spent + usage
        self.updated_at = datetime.now(timezone.utc)
```

La ejecucion **acumula** el gasto (R14): es el dato que el corte consulta
(`token_budget_exhausted(execution.tokens_spent, max_tokens)`) y el que la respuesta informa (R25). La
guarda de estado es la misma que la de `record_outcome` (`ExecutionAlreadyStartedError`): el gasto se
acumula **en curso**, nunca antes de arrancar ni despues de cerrar.

## 6. Aplicacion

### 6.1 El puerto del repositorio

```python
# application/interfaces/execution_repository.py — metodo nuevo
class ExecutionRepository(ABC):
    ...
    @abstractmethod
    async def record_usage(self, execution_id: str, tokens_spent: TokenUsage) -> None: ...
```

Un metodo **nuevo** en vez de cambiar `record_outcome`: el gasto se persiste **intento a intento**
(asi la traza es durable aunque el proceso muera a mitad de unidad, que es justo lo que se quiere
medir) y no se toca ninguna firma existente.

### 6.2 El DTO del agente

```python
# application/dtos/agent_run_dto.py
@dataclass(frozen=True)
class AgentRunDTO:
    """Artefactos que el agente escribio realmente, en orden, y el uso de la llamada."""

    written_paths: list[str]
    usage: TokenUsage = field(default_factory=TokenUsage.zero)   # NUEVO
```

### 6.3 Los DTOs de la ejecucion

```python
# application/dtos/execution_dto.py
@dataclass(frozen=True)
class TokenUsageDTO:
    """Vista del uso de tokens: entrada, salida y total."""

    input_tokens: int
    output_tokens: int

    @property
    def total(self) -> int: ...

    @classmethod
    def from_entity(cls, usage: TokenUsage) -> "TokenUsageDTO": ...


@dataclass(frozen=True)
class UnitAttemptDTO:
    level: str
    agent_id: str
    passed: bool
    reason: str | None
    criterion_log: str
    usage: TokenUsageDTO = field(default_factory=_zero_usage_dto)          # NUEVO


@dataclass(frozen=True)
class UnitOutcomeDTO:
    unit_id: str
    status: str
    reason: str | None
    criterion_log: str
    attempts: list[UnitAttemptDTO] = field(default_factory=list)
    tokens: TokenUsageDTO = field(default_factory=_zero_usage_dto)         # NUEVO
    estimated_cost: float | None = None                                    # NUEVO

    @classmethod
    def from_entity(
        cls,
        outcome: UnitOutcome,
        price_per_million_tokens: float = 0.0,
    ) -> "UnitOutcomeDTO": ...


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
    tokens: TokenUsageDTO = field(default_factory=_zero_usage_dto)         # NUEVO
    estimated_cost: float | None = None                                    # NUEVO

    @classmethod
    def from_entity(
        cls,
        execution: Execution,
        price_per_million_tokens: float = 0.0,
    ) -> "ExecutionDTO": ...
```

- `UnitOutcomeDTO.tokens` sale de la propiedad `outcome.tokens_spent` y su `estimated_cost` de
  `estimated_cost(tokens, price)` (R27, R28).
- `ExecutionDTO.tokens` sale del acumulador `execution.tokens_spent` (R25) y su `estimated_cost` del
  mismo ayudante (R26, R5).
- **Todos los campos nuevos llevan valor por defecto**: las construcciones que ya existen en los
  tests siguen siendo validas sin tocarlas.

### 6.4 Los casos de uso

```python
# application/queries/get_execution.py
class GetExecution:
    def __init__(
        self,
        execution_repository: ExecutionRepository | None = None,
        price_per_million_tokens: float = 0.0,          # NUEVO
    ) -> None: ...

    async def execute(self, execution_id: str) -> ExecutionDTO:
        execution = await self._execution_repo.find_by_id(execution_id)
        if execution is None:
            raise ExecutionNotFoundError(execution_id)
        return ExecutionDTO.from_entity(execution, self._price_per_million_tokens)
```

`LaunchExecution` recibe el **mismo** parametro para que `POST /api/v1/executions` y
`GET /api/v1/executions/{id}` devuelvan la **misma forma** (con precio: `0.0` al lanzar, porque aun no
se ha gastado nada; sin precio: `null`). El dominio no lee el entorno: el precio entra por
constructor.

### 6.5 `RunExecution` — acumular y cortar

```python
# application/tasks/run_execution.py
DEFAULT_MAX_TOKENS = 0

class RunExecution:
    def __init__(
        self,
        ...,
        max_tokens: int = DEFAULT_MAX_TOKENS,          # NUEVO
    ) -> None: ...
```

**Acumulacion (R13, R14, R23).** Tras cada llamada al agente, el bucle hace:

```python
run_result = await self._agent_runner.run(context, execution.workspace.value)
usage = run_result.usage
await self._record_usage(execution, usage)      # ejecucion + persistencia + commit
...
attempts.append(UnitAttempt(..., usage=usage))
```

```python
async def _record_usage(self, execution: Execution, usage: TokenUsage) -> None:
    """Suma el uso del intento a la ejecucion y lo persiste."""
    execution.record_usage(usage)
    await self._execution_repo.record_usage(execution.id, execution.tokens_spent)
    await self._commit()
```

**El corte (R16, R17, R18).** Dos comprobaciones, con el mismo motivo:

```python
async def _run_with_repair(self, execution, contract, unit) -> UnitOutcome:
    attempts: list[UnitAttempt] = []
    ...
    if token_budget_exhausted(execution.tokens_spent, self._max_tokens):
        return await self._escalate(
            execution, contract, unit, TOKEN_BUDGET_EXHAUSTED_REASON, "", attempts,
        )
    while True:
        ...  # intento, verificacion, registro del intento con su uso
        if result.passed:
            return await self._deliver(execution, contract, unit, result, attempts)
        await self._publish_criterion_failed(execution, unit, result)
        if is_interface_failure(result.exit_code):
            return await self._escalate(...)                        # #6, sin cambios
        if token_budget_exhausted(execution.tokens_spent, self._max_tokens):
            return await self._escalate(
                execution, contract, unit, TOKEN_BUDGET_EXHAUSTED_REASON, result.log, attempts,
            )
        if self._global_retries >= self._repair_global_budget:
            return await self._escalate(...)                        # #6, sin cambios
        if budget_exhausted(attempts, self._repair_budget):
            return await self._escalate(...)                        # #6, sin cambios
        ...  # siguiente intento (N1, N2, N3)
```

- La primera comprobacion (antes del bucle) cubre la unidad que **empieza** con el techo ya agotado
  por las anteriores: escala sin llamar al agente (R18) y no reserva nada nuevo que gastar.
- La segunda cubre el intento que **agota** el techo: el intento queda registrado con su uso y no se
  paga ninguno mas (R16, R17).
- Una unidad cuyo criterio **pasa** se entrega aunque el techo este agotado (R20).
- El techo se mide sobre `execution.tokens_spent` (la ejecucion entera), no sobre los intentos de la
  unidad en curso (R21).
- La escalada **no añade camino nuevo**: `execute` ya hace `break` cuando una unidad escala y `finish`
  ya cierra la ejecucion como `escalada` (#6). Ni un evento nuevo ni un estado nuevo.

## 7. Infraestructura

### 7.1 Los adaptadores devuelven el uso

Los **tres** adaptadores de modelo siguen **el mismo** patron, en tres piezas:

1. Un ayudante privado que calcula el uso de la llamada:

```python
# en cada adaptador
@staticmethod
def _usage(response: httpx.Response, prompt: str) -> TokenUsage:
    """Uso de la llamada: el que reporta el proveedor o, si no viene, el estimado."""
    payload = response.json()
    content = payload["choices"][0]["message"]["content"]
    return provider_usage(payload) or estimated_usage(prompt, content)
```

`prompt` es el texto exacto que se envia al modelo (`SYSTEM_PROMPT` concatenado con el contenido del
mensaje de usuario) y `content` es el contenido que devuelve el modelo (el mismo que ya se parsea).

2. Se llama **despues** de que el parseo haya ido bien (`_parse` ya valido que la respuesta tiene
   `choices[0].message.content`), para que una respuesta rota siga siendo el mismo error tolerante de
   siempre y **nunca** un `KeyError` suelto.

3. El uso entra en el DTO de salida. Donde el DTO es inmutable se construye una copia con
   `dataclasses.replace`, que es la forma documentada de modificar un objeto inmutable en este
   proyecto (`docs/architecture.md`, principio 3).

```python
# execution/infrastructure/adapters/llm_agent_runner.py
files = self._parse(response)
usage = self._usage(response, SYSTEM_PROMPT + self._context_payload(context))
...  # se escriben los ficheros
return AgentRunDTO(written_paths=written, usage=usage)

# execution/infrastructure/adapters/llm_contract_drafter.py
draft = self._parse(response)
usage = self._usage(response, SYSTEM_PROMPT + self._context_payload(context))
return replace(draft, usage=usage)

# tasks/infrastructure/adapters/llm_task_classifier.py
classified = self._parse(response)
usage = self._usage(response, SYSTEM_PROMPT + text)
return [replace(item, usage=usage) for item in classified]
```

Los tres adaptadores y sus DTOs:

| Adaptador | DTO que gana el uso | Requisito |
|---|---|---|
| `execution/.../llm_agent_runner.py` | `AgentRunDTO.usage` | R7, R8, R10 |
| `tasks/.../llm_task_classifier.py` | `ClassifiedTask.usage` (cada tarea del lote) | R7, R8, R11 |
| `execution/.../llm_contract_drafter.py` (fichero de la #9) | `ContractDraft.usage` | R7, R8, R12 |

`ClassifiedTask` gana el campo **al final** y con valor por defecto:

```python
# tasks/application/dtos/classified_task.py
@dataclass(frozen=True)
class ClassifiedTask:
    title: str
    hard: str
    medium: str
    soft: str
    criticity: str
    confidence: float
    usage: TokenUsage = field(default_factory=TokenUsage.zero)   # NUEVO
```

El uso es **el de la llamada que produjo el lote** y viaja en cada tarea del lote porque el puerto
`TaskClassifier.classify` devuelve una **lista** y su firma **no se toca** (un lote de una sola tarea
—el caso normal— no deja ninguna duda). `ClassifyAndCreateTask` **no** lo consume: el contrato HTTP de
`tasks` esta congelado (§12.6).

**Ningun adaptador cambia el numero de peticiones, el esquema de su respuesta, el `response_format`
ni la cabecera `Authorization`**: solo añaden un dato a su salida.

### 7.2 Persistencia del gasto

```python
# infrastructure/persistence/models.py — ExecutionModel
tokens_spent: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
```

Un solo campo materializado de mas (el acumulador), en la misma tabla y con el mismo tipo JSON que
los campos compuestos que ya tiene el modulo (`unit_ids`, `attempts`, `interfaces`, `handoff_log`). El
uso por intento viaja dentro de la columna `attempts` que ya existe, con dos claves nuevas
(`input_tokens` y `output_tokens`): **eso no es DDL**.

```python
# infrastructure/repositories/execution_repository.py
async def record_usage(self, execution_id: str, tokens_spent: TokenUsage) -> None:
    """Actualiza el gasto acumulado de la ejecucion."""
    stmt = (
        update(ExecutionModel)
        .where(ExecutionModel.id == execution_id)
        .values(tokens_spent=self._usage_dict(tokens_spent))
    )
    await self._session.execute(stmt)
```

- `save` escribe el acumulador y `_model_to_entity` lo reconstruye (R23).
- `_outcome_model` serializa `usage` en cada intento y `_load_outcomes` lo reconstruye **tolerando su
  ausencia**: un intento guardado por las features #6–#9 no tiene la clave y se lee con uso cero (R22
  y compatibilidad con las filas que ya existen).
- El resto de metodos (`save`, `mark_running`, `record_outcome`, `finish`) **no cambia**.

### 7.3 La migracion

```python
# alembic/versions/0005_presupuesto.py
revision = "0005_presupuesto"
down_revision = "0004_rectificacion"


def upgrade() -> None:
    """Añade el gasto acumulado de la ejecucion, con uso nulo por defecto."""
    op.add_column(
        "executions",
        sa.Column(
            "tokens_spent",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{\"input_tokens\": 0, \"output_tokens\": 0}'"),
        ),
    )


def downgrade() -> None:
    """Elimina la columna del gasto acumulado."""
    op.drop_column("executions", "tokens_spent")
```

`alembic/env.py` **ya importa** `coetus.execution.infrastructure.persistence.models` (el defecto de
dos features atras fue un modelo sin importar): no se toca, se **verifica** con `alembic check` = 0.

## 8. Presentacion, wiring y ajustes

### 8.1 Schemas

```python
# infrastructure/presentation/schemas.py
class TokenUsageResponse(BaseModel):
    """Uso de tokens de un intento, de una unidad o de una ejecucion."""

    input_tokens: int
    output_tokens: int
    total: int

    @classmethod
    def from_dto(cls, dto: TokenUsageDTO) -> "TokenUsageResponse": ...
```

| Schema existente | Campo nuevo |
|---|---|
| `UnitAttemptResponse` | `usage: TokenUsageResponse` |
| `UnitOutcomeResponse` | `tokens: TokenUsageResponse`, `estimated_cost: float \| None` |
| `ExecutionResponse` | `tokens: TokenUsageResponse`, `estimated_cost: float \| None` |

`total` viaja explicito (lo calcula el DTO) para que el cliente no tenga que sumar. Los campos
existentes **no se tocan** (R29).

### 8.2 Ajustes y `.env.example`

```python
# config/settings.py
llm_price_per_million_tokens: float = 0.0        # junto al bloque llm_*
execution_max_tokens: int = 200000               # junto al bloque execution_*
```

```bash
# .env.example
# ============================================================
# Presupuesto de una ejecucion (techo de tokens y coste)
# ============================================================
# Techo de tokens de UNA ejecucion: con OpenRouter cada llamada al modelo cuesta dinero,
# asi que la ejecucion acumula lo que gasta (el intento original y los reintentos de la
# rectificacion) y, al alcanzar el techo, la unidad en curso escala al humano y la
# ejecucion para. 0 = sin techo. Por defecto 200000: no corta una ejecucion normal.
EXECUTION_MAX_TOKENS=200000

# Precio, en dolares, de un millon de tokens (el que cobre el proveedor configurado).
# Con 0 no se estima coste: la respuesta informa solo de los tokens. El coste es estimado
# (tokens x precio / 1000000), no la factura real.
LLM_PRICE_PER_MILLION_TOKENS=0

# Cuando el proveedor no reporta el uso de una llamada, el sistema estima de forma
# conservadora con 3 caracteres por token (sobreestima: el techo se alcanza antes,
# nunca despues).
```

### 8.3 Wiring

```python
# main.py
app.state.price_per_million_tokens = settings.llm_price_per_million_tokens

# dentro de _build_run_execution_fn
task = RunExecution(
    ...,
    max_tokens=settings.execution_max_tokens,
)
```

```python
# infrastructure/presentation/deps.py
def get_launch_execution(request: Request, ...) -> LaunchExecution:
    return LaunchExecution(
        ...,
        price_per_million_tokens=request.app.state.price_per_million_tokens,
    )

def get_get_execution(request: Request, repository: ...) -> GetExecution:
    return GetExecution(
        execution_repository=repository,
        price_per_million_tokens=request.app.state.price_per_million_tokens,
    )
```

El precio y el techo se leen **una vez** en el composition root, como
`app.state.confidence_threshold`. Ningun ajuste se lee desde `domain/` ni `application/`.

## 9. El contrato HTTP

**Que se añade** (solo campos nuevos, todos informativos):

```json
{
  "execution_id": "...", "contract_id": "...", "workspace": "...", "status": "...",
  "unit_ids": ["u1"],
  "units": [
    {
      "unit_id": "u1", "status": "entregada", "reason": null, "criterion_log": "todo verde",
      "attempts": [
        {
          "level": "original", "agent_id": "a1", "passed": true, "reason": null,
          "criterion_log": "todo verde",
          "usage": {"input_tokens": 1200, "output_tokens": 300, "total": 1500}
        }
      ],
      "tokens": {"input_tokens": 1200, "output_tokens": 300, "total": 1500},
      "estimated_cost": 0.00045
    }
  ],
  "tokens": {"input_tokens": 1200, "output_tokens": 300, "total": 1500},
  "estimated_cost": 0.00045,
  "created_at": "...", "finished_at": "..."
}
```

- Sin precio configurado, `estimated_cost` es `null` en los dos niveles (R5).
- `POST /api/v1/executions` devuelve la **misma forma** con `tokens` a cero (aun no se ha gastado
  nada).
- **Que NO cambia:** ninguna ruta, ningun metodo, ningun campo existente, ni el cuerpo de ninguna
  peticion (R29). `tests/layout/test_http_contract.py` sigue verde **sin cambios**.
- `openapi.yaml` se **regenera** con `python scripts/export_openapi.py` y debe quedar **idempotente**
  (dos ejecuciones seguidas, el fichero identico).

## 10. Trazabilidad con los criterios de aceptacion de `feature_list.json`

| Criterio de aceptacion | Requirements |
|---|---|
| La respuesta de `GET /api/v1/executions/{id}` incluye los tokens consumidos y el coste estimado de la ejecucion | R5, R6, R25, R26, R29 |
| `EXECUTION_MAX_TOKENS` limita el gasto total de una ejecucion; al agotarse, la unidad en curso queda escalada con el motivo del presupuesto agotado | R1, R2, R16, R17, R18, R21 |
| El gasto se acumula por intento (el original y los reintentos) y queda registrado | R13, R14, R15, R22, R23, R27 |
| Los adaptadores devuelven el uso (tokens) que reporta el proveedor; si no lo reporta, se cuenta una estimacion conservadora | R7, R8, R9, R10, R11, R12, R34 |
| Una ejecucion que termina dentro del presupuesto no se ve afectada | R19, R20 |
| El contrato HTTP existente no cambia salvo los campos nuevos de la respuesta | R28, R29 |

Criterios derivados del encargo que van mas alla de `feature_list.json` (y su cobertura): el precio
configurable y su coste estimado (R3, R5, R6), la persistencia con migracion (R22–R24), la pureza de
las capas (R30–R32) y la verificacion con fakes y sin red (R33, R34).

## 11. Tests (por capa)

| Fichero | Que fija | Requirements |
|---|---|---|
| `tests/config/test_settings.py` (**ampliar**) | Lee `EXECUTION_MAX_TOKENS` y `LLM_PRICE_PER_MILLION_TOKENS` del entorno; sus valores por defecto; `.env.example` documenta las dos variables | R1, R3, R4 |
| `tests/shared/test_domain/test_token_usage.py` (**nuevo**) | El VO suma dos usos, calcula su total, rechaza tokens negativos, es inmutable y no importa frameworks; **es el tipo del `usage` de `ClassifiedTask` y de `UnitAttempt`** (el vocabulario es compartido) | R13, R14, R32 |
| `tests/shared/test_infrastructure/test_llm_usage.py` (**nuevo**) | Lee el uso del bloque `usage` del proveedor; devuelve `None` si no viene, si no es un objeto o si los valores no son enteros no negativos; estima con 3 caracteres por token (tabla: 0, 1, 3, 4, 300 caracteres) | R7, R8, R9 |
| `tests/execution/test_domain/test_token_budget.py` (**nuevo**) | El techo se agota al alcanzarlo (`>=`), un gasto por debajo no lo agota y `0` significa sin techo; el coste sale de `tokens x precio / 1000000` y es `None` sin precio; las dos funciones son sincronas y su modulo no importa frameworks ni logging | R2, R5, R6, R16, R19, R30 |
| `tests/execution/test_domain/test_unit_attempt.py` (**ampliar**) | Un intento lleva su uso y por defecto es cero; los invariantes de la #6 siguen igual | R13 |
| `tests/execution/test_domain/test_unit_outcome.py` (**ampliar**) | El gasto de una unidad es la suma de sus intentos; sin intentos es cero; el motivo del presupuesto agotado es un motivo valido de escalada | R15, R16 |
| `tests/execution/test_domain/test_execution_entity.py` (**ampliar**) | La ejecucion arranca sin gasto, acumula el uso de cada intento y rechaza acumular fuera de `en_curso` | R14 |
| `tests/execution/test_use_cases/test_run_execution.py` (**ampliar**) | Con fakes: una ejecucion holgada entrega sus tres unidades y **no** escala nada; cada intento (original y reintentos) registra su uso y la ejecucion lo acumula; el acumulador se persiste tras cada intento; el corte: la unidad en curso escala con el motivo del presupuesto agotado, la ejecucion cierra `escalada`, **no se ejecuta ninguna unidad mas** y **no se llama al agente** ni una vez mas; el techo se mide sobre la ejecucion (la segunda unidad escala sin llamar al agente); una unidad cuyo criterio pasa se entrega aunque el techo este agotado | R13, R14, R16, R17, R18, R19, R20, R21, R23, R33 |
| `tests/execution/test_infrastructure/test_execution_repository.py` (**ampliar**) | SQLite in-memory: el acumulador viaja de ida y vuelta; `record_usage` lo actualiza; el uso de cada intento se persiste con su unidad y se reconstruye; un intento guardado **sin** `usage` (features anteriores) se lee con uso cero; el acumulador persistido **coincide** con la suma de los intentos | R22, R23, R24 |
| `tests/execution/test_infrastructure/test_llm_agent_runner.py` (**ampliar**) | `httpx.MockTransport`: devuelve el uso que reporta el proveedor; lo estima cuando no viene; sigue siendo **una** peticion por intento y no cambia la escritura de ficheros | R7, R8, R10, R34 |
| `tests/tasks/test_infrastructure/test_llm_task_classifier.py` (**ampliar**) | Devuelve el uso del proveedor y lo estima cuando no viene; el parseo y el contrato del puerto no cambian | R7, R8, R11, R34 |
| `tests/execution/test_infrastructure/test_llm_contract_drafter.py` (**ampliar**, fichero de la #9) | Devuelve el uso del proveedor y lo estima cuando no viene; el borrador y su parseo no cambian | R7, R8, R12, R34 |
| `tests/execution/test_use_cases/test_get_execution.py` (**ampliar**) | El DTO lleva el gasto acumulado y su coste con precio; sin precio el coste es `None` y los tokens siguen informandose | R5, R25, R26 |
| `tests/execution/test_presentation/test_executions_routes.py` (**ampliar**) | `GET /api/v1/executions/{id}` → 200 con `tokens` y `estimated_cost` de la ejecucion, con `tokens`, `estimated_cost` y `usage` por unidad e intento, y con `null` sin precio; los campos y las rutas existentes siguen igual | R25, R26, R27, R28, R29 |
| `tests/layout/test_layer_dependencies.py` (**una linea**: `shared` entra en `MODULES`) | El kernel tambien esta vigilado: su dominio no importa frameworks ni logging y su aplicacion no importa infraestructura | R30, R31, R32 |
| `tests/layout/test_execution_scope.py` y `tests/layout/test_http_contract.py` (**sin cambios**) | El dominio y la aplicacion de `execution` siguen sin red, sin procesos y sin adaptadores de modelo; las rutas siguen congeladas | R29, R30, R31 |

## 12. Alternativas descartadas

1. **Guardar solo el uso por intento y derivar el total de la ejecucion (sin columna ni migracion).**
   Es la opcion con menos datos: el acumulador se recalcularia sumando los intentos. Descartada porque
   el encargo pide **persistir el gasto acumulado** de la ejecucion, porque la consulta y las features
   #15/#16 quieren el total sin recorrer el JSON de cada intento, y porque el corte necesita el gasto
   **mientras** la unidad esta en curso (todavia sin fila de resultado). El coste de la decision es un
   dato materializado de mas, y se acota con un test de equivalencia (el acumulador coincide con la
   suma de los intentos).
2. **Poner el value object del uso en `execution/domain/` y que `tasks` lo importe.** Descartada:
   `execution` ya importa `tasks.domain` (`repair.py`), asi que esto crearia una dependencia cruzada
   entre los dos modulos. El vocabulario compartido vive en el kernel (`architecture.md`, «Vocabulario
   de dominio compartido»), con el precedente de `llm_json.py` en la #17.
3. **Duplicar el VO y el estimador en cada modulo** (uno en `tasks/domain/` y otro en
   `execution/domain/`). Descartada: es exactamente la duplicacion que la #17 unifico para los
   ayudantes de JSON; dos tipos para el mismo dato obligan a traducir entre ellos en cuanto alguien
   quiera sumarlos.
4. **Estimar con `tiktoken` o con una tabla de precios por modelo.** Descartada: una dependencia nueva
   (y su tabla de modelos) para un dato que solo sirve para **cortar y trazar**. La estimacion
   conservadora por caracteres no añade dependencias, es determinista y **sobreestima**, que es el lado
   seguro del techo.
5. **Un flag `estimated: true/false` en la respuesta.** Descartada: ensancha el contrato HTTP con un
   detalle de diagnostico que el encargo no pide. Se documenta donde se lee el ajuste
   (`.env.example`) y en este diseño (§2.3).
6. **Sumar el gasto del clasificador y del redactor al techo de la ejecucion.** Descartada: ocurren
   **antes** de la ejecucion (crear la tarea, redactar el borrador) y sumarlos exigiria persistir su
   gasto en `tasks` y en el contrato, ademas de cambiar dos contratos HTTP congelados. Los adaptadores
   **si** devuelven su uso (R11, R12), disponible para #15 y #16.
7. **Un techo por peticion** (`max_tokens` en el cuerpo de `POST /api/v1/executions`). Descartada: el
   encargo pide un ajuste configurable por entorno y el cuerpo de la peticion no se toca (R29). Si
   algun dia hace falta, el techo de la peticion solo tendria que ganar al del entorno en el
   composition root.
8. **Contar el intento fallido del agente con una estimacion del prompt.** Descartada: cuando
   `AgentRunner.run` lanza, no hay respuesta que medir y la unidad **no se reintenta** (regla de la
   #5/#6), asi que el gasto no puede crecer sin control. El intento se registra con uso cero y queda
   documentado (§2.7).
9. **Un campo `tokens_spent` en `execution_outcomes`** (el total de la unidad como columna). Descartada
   por redundante: el total de la unidad **se deriva** de sus intentos y ya se persiste con ellos. La
   unica agregacion materializada es la de la ejecucion, que es la que el corte necesita en caliente.

## 13. Riesgos y notas para el implementer

1. **`record_usage` es un metodo abstracto nuevo del puerto.** El repositorio en memoria de
   `tests/execution/test_use_cases/test_run_execution.py` (`InMemoryExecutionRepository`) tiene que
   implementarlo o los tests no podran ni instanciarlo. Es el **unico** test existente que se toca por
   esta razon.
2. **No cambies las firmas existentes** de `save`, `mark_running`, `record_outcome` ni `finish`, ni las
   de `AgentRunDTO`, `UnitAttempt`, `UnitOutcome`, `Execution`, `ExecutionDTO`, `UnitOutcomeDTO`,
   `UnitAttemptDTO`, `ClassifiedTask`, `ExecutionRepository`. Todo lo nuevo va **al final y con valor
   por defecto**: si un test existente se pone rojo, es señal de que has roto un contrato.
3. **El corte no puede llamar al agente ni una vez mas.** El test lo cuenta (llamadas al `AgentRunner`):
   `R17` y `R18` se verifican contando llamadas, no leyendo el estado.
4. **`tokens_spent` de la ejecucion es un campo; `tokens_spent` de la unidad es una propiedad.** No
   conviertas la de la unidad en campo (se desincronizaria de sus intentos) ni dejes el acumulador de
   la ejecucion como propiedad derivada (el corte lo necesita en caliente).
5. **`estimated_cost` es `None`, no `0`, cuando no hay precio.** Y `0.0` cuando hay precio y no se ha
   gastado nada. Redondea a 6 decimales para que la respuesta sea estable y el `openapi.yaml`
   idempotente.
6. **Los intentos guardados por las features #6–#9 no tienen la clave `usage`.** `_load_outcomes` debe
   leerlos con uso cero (`attempt.get("usage", {})`): una fila vieja no puede romper la lectura de una
   ejecucion. Cubrelo con un test que inserte la fila a mano.
7. **Un fallo del agente registra uso cero** (§2.7): no inventes una estimacion del prompt ahi.
8. **No toques el prompt, el esquema, el `response_format` ni el numero de peticiones** de ningun
   adaptador: esta feature solo **lee** un dato mas de la respuesta.
9. **El estimador es del kernel y se importa, no se copia.** `provider_usage` y `estimated_usage` viven
   en `coetus.shared.infrastructure.llm_usage`; los tres adaptadores los importan, igual que importan
   `llm_json` desde la #17. Si el fichero no estuviera, **para** y reportalo en vez de escribir una
   copia por adaptador.
10. **El redactor del contrato es de la #9** (`in_progress` al escribir este spec): su adaptador
    (`llm_contract_drafter.py`) y su DTO (`ContractDraft`) tienen que existir antes de empezar. Si no
    estan, **para** y reportalo: no los escribas tu (no son de esta feature).
11. **El clasificador no entra en el techo** y su uso **no** se expone: el contrato HTTP de `tasks`
    esta congelado. No añadas campos a `TaskResponse` ni a `TaskListResponse`.
12. **`alembic check` debe salir 0** y `alembic upgrade head` debe aplicar `0005_presupuesto` sobre la
    cadena de la #6 (`0004_rectificacion`). `alembic/env.py` ya importa los modelos de `execution`: no
    lo toques, solo verificalo.
13. **`openapi.yaml` se regenera dos veces**: la segunda ejecucion no debe cambiar el fichero
    (idempotencia).
14. **`tests/layout/test_execution_scope.py` y `tests/layout/test_http_contract.py` no se tocan.** Si
    alguno se pone rojo, es que el diseño se ha torcido: documentalo y para. La unica linea de test
    existente que cambia en toda la feature es `MODULES` de
    `tests/layout/test_layer_dependencies.py` (§11).

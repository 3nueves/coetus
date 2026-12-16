# Tasks — Feature #10 `presupuesto`

> El `implementer` marca `[x]` cada task al completarla. El `reviewer` rechaza si queda alguna
> `[ ]` sin justificacion documentada.
> Orden sugerido: kernel (T1–T3) → dominio (T4–T7) → aplicacion (T8–T13) → infraestructura (T14–T17) →
> `tasks` (T18–T19) → presentacion y wiring (T20–T22) → ajustes (T23) → migracion (T24) →
> tests (T25–T42) → verificacion (T43–T45).
>
> **Precondiciones**: las features **#4–#9** tienen que estar mergeadas y verdes (esta feature reutiliza
> `Execution`, `UnitOutcome`, `UnitAttempt`, `RunExecution`, `ExecutionRepository`, `LlmAgentRunner`,
> `LlmTaskClassifier`, `LlmContractDrafter`, `ContractDraft` y la migracion `0004_rectificacion`). El
> **redactor del contrato es de la #9**: si `src/coetus/execution/infrastructure/adapters/llm_contract_drafter.py`
> o `src/coetus/execution/application/dtos/contract_draft.py` no existen al empezar, **para** y
> reportalo (no los escribas tu).
>
> Regla de oro de esta feature: **todo lo nuevo va al final y con valor por defecto**. Ningun campo,
> ninguna firma y ningun contrato existente cambia; si un test existente se pone rojo, se ha roto algo.

## Shared kernel (puro y tecnico)

- [x] T1 — Crear `src/coetus/shared/domain/token_usage.py` con el value object `TokenUsage`
  (`@dataclass(frozen=True)`, `input_tokens: int`, `output_tokens: int`): `__post_init__` lanza
  `ValidationError` (del shared kernel) si alguno es negativo; `total` como propiedad; `__add__` que
  suma los dos lados; y `zero()` como punto de partida. Sin frameworks, sin IO y sin logger. Cubre: R13, R14, R32.
- [x] T2 — Crear `src/coetus/shared/infrastructure/llm_usage.py` con `CONSERVATIVE_CHARS_PER_TOKEN = 3`,
  `provider_usage(data: Mapping[str, object]) -> TokenUsage | None` (lee `data["usage"]["prompt_tokens"]`
  y `["completion_tokens"]`; devuelve `None` si el bloque no esta, no es un objeto o algun valor no es
  un entero no negativo) y `estimated_usage(prompt: str, response: str) -> TokenUsage` (estima cada lado
  como `ceil(caracteres / 3)`). Puro y sin dependencias nuevas: es un ayudante de adaptadores, como
  `llm_json.py` de la #17. Cubre: R7, R8, R9.
- [x] T3 — Añadir a `docs/architecture.md` los dos ficheros nuevos del kernel en el arbol del Shared
  Kernel (`token_usage.py` en `domain/`, `llm_usage.py` en `infrastructure/`), en las **dos** listas
  donde la #17 añadio `llm_json.py`. Dos lineas; nada mas del documento cambia. Cubre: R32.

## Dominio de `execution` (puro, sin IO)

- [x] T4 — Crear `src/coetus/execution/domain/services/token_budget.py` con `NO_CEILING = 0`,
  `TOKENS_PER_MILLION = 1_000_000`, `PRICE_DECIMALS = 6`, y las funciones **puras y sincronas**
  `token_budget_exhausted(spent: TokenUsage, max_tokens: int) -> bool` (falso si `max_tokens <= 0`;
  si no, `spent.total >= max_tokens`) y `estimated_cost(tokens: TokenUsage, price_per_million_tokens: float) -> float | None`
  (`None` si el precio es `<= 0`; si no, `round(total * precio / 1_000_000, 6)`). Sin IO, sin logger y
  sin reimplementar nada de `repair.py`. Cubre: R2, R5, R6, R16, R19, R30.
- [x] T5 — Añadir a `src/coetus/execution/domain/value_objects/unit_attempt.py` el campo
  `usage: TokenUsage = field(default_factory=TokenUsage.zero)` **al final** del VO, con su docstring
  (el uso de **ese** intento). Los invariantes de la #6 no cambian. Cubre: R13.
- [x] T6 — Añadir a `src/coetus/execution/domain/entities/unit_outcome.py` la constante
  `TOKEN_BUDGET_EXHAUSTED_REASON = "la ejecucion agoto su techo de tokens"` junto a las que ya existen,
  y la **propiedad** `tokens_spent -> TokenUsage` que suma el uso de todos los intentos (cero si no hay
  intentos). No añadir ningun campo: el gasto de la unidad se deriva de sus intentos. Cubre: R15, R16.
- [x] T7 — Añadir a `src/coetus/execution/domain/entities/execution.py` el campo
  `tokens_spent: TokenUsage = field(default_factory=TokenUsage.zero)` **al final** de la entidad y el
  metodo `record_usage(usage: TokenUsage) -> None`: lanza `ExecutionAlreadyStartedError` si la
  ejecucion no esta `en_curso`, suma el uso al acumulador y sella `updated_at` en UTC. No tocar
  `start`, `record_outcome`, `finish` ni `__post_init__`. Cubre: R14.

## Aplicacion

- [x] T8 — Añadir a `src/coetus/execution/application/interfaces/execution_repository.py` el metodo
  abstracto `async def record_usage(self, execution_id: str, tokens_spent: TokenUsage) -> None`.
  No cambiar ninguna firma existente del puerto. Cubre: R23.
- [x] T9 — Añadir a `src/coetus/execution/application/dtos/agent_run_dto.py` el campo
  `usage: TokenUsage = field(default_factory=TokenUsage.zero)` **al final** de `AgentRunDTO`, con su
  docstring. Cubre: R10.
- [x] T10 — Ampliar `src/coetus/execution/application/dtos/execution_dto.py`: crear `TokenUsageDTO`
  (`input_tokens`, `output_tokens`, propiedad `total`, `from_entity`); añadir
  `usage: TokenUsageDTO` **al final** de `UnitAttemptDTO`; añadir `tokens: TokenUsageDTO` y
  `estimated_cost: float | None = None` **al final** de `UnitOutcomeDTO` y de `ExecutionDTO`; y ampliar
  los dos `from_entity` con `price_per_million_tokens: float = 0.0`, calculando el coste con
  `estimated_cost` del dominio y tomando `tokens` de `outcome.tokens_spent` y de
  `execution.tokens_spent`. Todos los campos nuevos con valor por defecto. Cubre: R5, R6, R15, R25, R26, R27, R28.
- [x] T11 — Ampliar `src/coetus/execution/application/queries/get_execution.py` con
  `price_per_million_tokens: float = 0.0` en el constructor y pasarlo a `ExecutionDTO.from_entity`.
  No cambiar la firma de `execute`. Cubre: R25, R26, R28.
- [x] T12 — Ampliar `src/coetus/execution/application/commands/launch_execution.py` con el **mismo**
  parametro `price_per_million_tokens: float = 0.0` y pasarlo a `ExecutionDTO.from_entity`, para que
  `POST /api/v1/executions` y `GET /api/v1/executions/{id}` devuelvan la misma forma (tokens a cero y
  coste `0.0` con precio, `null` sin el). No cambiar el cuerpo de la peticion. Cubre: R25.
- [x] T13 — Ampliar `src/coetus/execution/application/tasks/run_execution.py`:
  (a) constante `DEFAULT_MAX_TOKENS = 0` y parametro `max_tokens: int = DEFAULT_MAX_TOKENS` en el
  constructor (guardado en `self._max_tokens`);
  (b) **acumulacion**: capturar el `AgentRunDTO` de `agent_runner.run`, sumar su `usage` con
  `execution.record_usage(usage)`, persistirlo con `execution_repository.record_usage(execution.id, execution.tokens_spent)`
  y confirmar con `_commit()` (un metodo auxiliar `_record_usage(execution, usage)`), y registrar ese
  `usage` en el `UnitAttempt` del intento;
  (c) **el corte**: con `token_budget_exhausted(execution.tokens_spent, self._max_tokens)`, escalar con
  `TOKEN_BUDGET_EXHAUSTED_REASON` **al empezar la unidad** (antes de llamar al agente, sin intentos) y
  **tras un intento fallido** (antes de decidir el siguiente reintento, con el `criterion_log` del
  intento). El orden de las escaladas que ya existen no cambia: interfaz rota, techo de tokens, techo
  global de reintentos, presupuesto por unidad. Una unidad cuyo criterio pase se entrega igual. No
  tocar `_run_unit` (dependencia bloqueada y artefacto no libre siguen sin reintento), ni `_deliver`,
  ni `_next_repair`, ni los eventos. Cubre: R13, R14, R16, R17, R18, R19, R20, R21, R23, R33.

## Infraestructura

- [x] T14 — Añadir a `src/coetus/execution/infrastructure/persistence/models.py` la columna
  `tokens_spent: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)` en `ExecutionModel`.
  No tocar los demas modelos ni las columnas existentes. Cubre: R23, R24.
- [x] T15 — Ampliar `src/coetus/execution/infrastructure/repositories/execution_repository.py`:
  implementar `record_usage` (un `UPDATE` del acumulador), escribir el acumulador en `save` y
  reconstruirlo en `_model_to_entity`; serializar `usage` (`{"input_tokens", "output_tokens"}`) en
  `_outcome_model` y reconstruirlo en `_load_outcomes` **tolerando su ausencia** (un intento de las
  features #6–#9 se lee con uso cero). No cambiar las firmas de `save`, `mark_running`,
  `record_outcome` ni `finish`. Cubre: R22, R23.
- [x] T16 — Ampliar `src/coetus/execution/infrastructure/adapters/llm_agent_runner.py`: añadir el
  ayudante privado `_usage(response, prompt)` (`provider_usage(response.json()) or estimated_usage(prompt, content)`,
  con `prompt = SYSTEM_PROMPT + self._context_payload(context)`), llamarlo **despues** de que `_parse`
  haya ido bien y devolverlo en `AgentRunDTO(written_paths=..., usage=...)`. No cambiar `_parse`, el
  numero de peticiones, el esquema, el `response_format`, la cabecera ni la escritura de ficheros (una
  respuesta rota sigue dando el mismo `AgentRunError`). Cubre: R7, R8, R10.
- [x] T17 — Ampliar `src/coetus/execution/infrastructure/adapters/llm_contract_drafter.py` (fichero de
  la #9) con el **mismo** patron: el ayudante `_usage(response, prompt)` y
  `replace(draft, usage=usage)` sobre el `ContractDraft` que ya devuelve `_parse`. Añadir el campo
  `usage: TokenUsage = field(default_factory=TokenUsage.zero)` **al final** de
  `src/coetus/execution/application/dtos/contract_draft.py`. No tocar su prompt, su esquema, su parseo
  ni su `response_format`. Cubre: R7, R8, R12.

## Modulo `tasks` (el clasificador)

- [x] T18 — Añadir a `src/coetus/tasks/application/dtos/classified_task.py` el campo
  `usage: TokenUsage = field(default_factory=TokenUsage.zero)` **al final** de `ClassifiedTask`, con su
  docstring: es el uso de la llamada que produjo el lote. No cambiar la firma de
  `TaskClassifier.classify` ni de `ClassifyAndCreateTask`. Cubre: R11.
- [x] T19 — Ampliar `src/coetus/tasks/infrastructure/adapters/llm_task_classifier.py` con el mismo
  patron (el ayudante `_usage(response, prompt)` con `prompt = SYSTEM_PROMPT + text`, llamado tras
  `_parse`, y `replace(item, usage=usage)` en **cada** `ClassifiedTask` del lote). No tocar el parseo,
  el esquema, el `response_format`, la cabecera ni el contrato HTTP de `tasks`. Cubre: R7, R8, R11.

## Presentacion y wiring

- [x] T20 — Ampliar `src/coetus/execution/infrastructure/presentation/schemas.py`: crear
  `TokenUsageResponse` (`input_tokens`, `output_tokens`, `total`, con `from_dto`) y añadir
  `usage: TokenUsageResponse` a `UnitAttemptResponse`, `tokens: TokenUsageResponse` y
  `estimated_cost: float | None` a `UnitOutcomeResponse` y a `ExecutionResponse`, con sus `from_dto`.
  Es el **unico** cambio del contrato HTTP (campos nuevos); no tocar rutas, metodos ni campos
  existentes. Cubre: R25, R26, R27, R28, R29.
- [x] T21 — Cablear en `src/coetus/execution/infrastructure/presentation/deps.py` el precio:
  `get_launch_execution` y `get_get_execution` reciben `request: Request` y pasan
  `price_per_million_tokens=request.app.state.price_per_million_tokens`. No tocar los demas factories.
  Cubre: R25, R26.
- [x] T22 — Cablear en `src/coetus/main.py`: `app.state.price_per_million_tokens = settings.llm_price_per_million_tokens`
  (junto a `app.state.confidence_threshold`) y `max_tokens=settings.execution_max_tokens` en el
  `RunExecution` de `_build_run_execution_fn`. No tocar routers, handlers ni el wiring de otros
  modulos. Cubre: R1, R3, R16, R25.

## Ajustes

- [x] T23 — Añadir a `src/coetus/config/settings.py` `llm_price_per_million_tokens: float = 0.0` (junto
  al bloque `llm_*`) y `execution_max_tokens: int = 200000` (junto al bloque `execution_*`), y
  documentar `EXECUTION_MAX_TOKENS` y `LLM_PRICE_PER_MILLION_TOKENS` en `.env.example` con su porque
  (el techo, el `0` como sin techo, el coste estimado y la estimacion conservadora de 3 caracteres por
  token). Cubre: R1, R2, R3, R4.

## Migracion

- [x] T24 — Crear `alembic/versions/0005_presupuesto.py`: `revision = "0005_presupuesto"`,
  `down_revision = "0004_rectificacion"`; `upgrade` añade la columna `tokens_spent` (JSON,
  `nullable=False`, `server_default=sa.text("'{\"input_tokens\": 0, \"output_tokens\": 0}'")`) a
  `executions`; `downgrade` la elimina. Sin datos iniciales. **No** tocar `alembic/env.py` (ya importa
  los modelos de `execution`): solo verificarlo en T43. Cubre: R24.

## Tests — kernel y dominio

- [x] T25 — Ampliar `tests/config/test_settings.py`: `EXECUTION_MAX_TOKENS` se lee del entorno y su
  valor por defecto es `200000`; `LLM_PRICE_PER_MILLION_TOKENS` se lee del entorno y su valor por
  defecto es `0`; `.env.example` documenta las dos variables (mismo patron que
  `test_env_example_declares_json_schema`). Cubre: R1, R2, R3, R4.
- [x] T26 — Crear `tests/shared/__init__.py`, `tests/shared/test_domain/__init__.py` y
  `tests/shared/test_domain/test_token_usage.py`: `TokenUsage` suma dos usos y su `total` es la suma de
  los dos lados; `zero()` es el neutro; un token negativo lanza `ValidationError`; el VO es inmutable
  (`FrozenInstanceError`); el modulo no importa frameworks ni logging (pureza por `ast`); y **es el tipo
  del campo `usage`** de `ClassifiedTask` (modulo `tasks`) y de `UnitAttempt` (modulo `execution`)
  —el vocabulario es compartido—. Cubre: R13, R14, R32.
- [x] T27 — Crear `tests/shared/test_infrastructure/__init__.py` y
  `tests/shared/test_infrastructure/test_llm_usage.py`: `provider_usage` lee `prompt_tokens` y
  `completion_tokens` del bloque `usage`; devuelve `None` si el bloque falta, no es un objeto, o
  alguno de los valores no es un entero no negativo; `estimated_usage` con una tabla de tamaños
  (0 → 0, 1 → 1, 3 → 1, 4 → 2, 300 → 100) y con prompt y respuesta distintos. Cubre: R7, R8, R9.
- [x] T28 — Crear `tests/execution/test_domain/test_token_budget.py`: `token_budget_exhausted` es falso
  por debajo del techo, verdadero al alcanzarlo (`>=`) y falso con techo `0`; `estimated_cost` calcula
  `tokens x precio / 1000000` redondeado a 6 decimales y devuelve `None` sin precio (`0` y negativo); las
  dos funciones son sincronas (`inspect.iscoroutinefunction` es `False`) y el modulo no importa
  `sqlalchemy`, `httpx`, `structlog` ni `logging`. Cubre: R2, R5, R6, R16, R19, R30.
- [x] T29 — Ampliar `tests/execution/test_domain/test_unit_attempt.py`: un intento lleva su `usage` y
  por defecto es cero; los invariantes de la #6 (niveles, agente, motivo) siguen igual. Cubre: R13.
- [x] T30 — Ampliar `tests/execution/test_domain/test_unit_outcome.py`: `tokens_spent` de una unidad con
  varios intentos es la suma de sus usos; sin intentos es cero; el motivo del presupuesto agotado
  construye una unidad `escalada` valida y sigue exigiendo motivo no vacio. Cubre: R15, R16.
- [x] T31 — Ampliar `tests/execution/test_domain/test_execution_entity.py`: una ejecucion arranca con
  gasto cero; `record_usage` acumula el uso de cada intento; acumular fuera de `en_curso` lanza
  `ExecutionAlreadyStartedError`. Cubre: R14.

## Tests — casos de uso (fakes, sin red y sin procesos)

- [x] T32 — Ampliar `tests/execution/test_use_cases/test_run_execution.py`: implementar `record_usage`
  en `InMemoryExecutionRepository` (apuntando el acumulador); con un `FakeAgentRunner` que informa de
  su uso, una ejecucion holgada entrega sus tres unidades **sin** escalar nada y su gasto acumulado es
  la suma de los intentos; con un criterio que falla una vez, el intento original y el reintento
  registran **cada uno** su uso y el acumulador es la suma de los dos; el acumulador se persiste tras
  cada intento (una llamada a `record_usage` del repositorio por intento). Todos los tests del fichero
  usan fakes: sin red y sin lanzar procesos. Cubre: R13, R14, R19, R23, R33.
- [x] T33 — En el mismo fichero, cubrir **el corte**: con un techo pequeño, la unidad en curso queda
  `escalada` con el motivo del presupuesto agotado y sus intentos, la ejecucion cierra `escalada`, las
  unidades restantes del plan **no se ejecutan** y el agente **no se llama ni una vez mas** (contando
  llamadas); el intento que agota el techo queda registrado con su uso; el motivo es el de la
  constante nueva (no el del techo de reintentos). Cubre: R16, R17, R33.
- [x] T34 — En el mismo fichero, cubrir **el alcance del techo**: el techo se mide sobre la ejecucion
  (una primera unidad que lo agota hace que la segunda escale **sin llamar al agente**, R18/R21); y una
  unidad cuyo criterio **pasa** se entrega aunque el techo este agotado (R20). Cubre: R18, R20, R21, R33.

## Tests — infraestructura y presentacion

- [x] T35 — Ampliar `tests/execution/test_infrastructure/test_execution_repository.py` (SQLite
  in-memory): el acumulador viaja de ida y vuelta con `save` + `find_by_id`; `record_usage` lo
  actualiza; el uso de cada intento se persiste con su unidad y se reconstruye; un intento insertado a
  mano **sin** la clave `usage` (fila de las features anteriores) se lee con uso cero; el acumulador
  persistido coincide con la suma de los intentos de los resultados. Cubre: R22, R23, R24.
- [x] T36 — Ampliar `tests/execution/test_infrastructure/test_llm_agent_runner.py` (`httpx.MockTransport`,
  **sin red**): con un bloque `usage` en la respuesta, `AgentRunDTO.usage` lleva esos tokens; sin el
  bloque (o con valores invalidos), estima con el prompt y el contenido; sigue siendo **una** peticion
  por intento y no cambia la escritura de ficheros ni la validacion de rutas. Cubre: R7, R8, R10, R34.
- [x] T37 — Ampliar `tests/tasks/test_infrastructure/test_llm_task_classifier.py` (sin red): con bloque
  `usage`, cada `ClassifiedTask` del lote lleva esos tokens; sin el bloque, los estima; el parseo (con
  vallas, con la cola `]}` de mas) y el contrato del puerto no cambian. Cubre: R7, R8, R11, R34.
- [x] T38 — Ampliar `tests/execution/test_infrastructure/test_llm_contract_drafter.py` (fichero de la
  #9, sin red): el borrador lleva el uso del proveedor y, sin bloque `usage`, el estimado; el parseo,
  el esquema y las pistas no cambian. Cubre: R7, R8, R12, R34.
- [x] T39 — Ampliar `tests/execution/test_use_cases/test_get_execution.py`: con una ejecucion que
  acumulo gasto, el DTO lleva `tokens` y el coste estimado con precio; sin precio, `estimated_cost` es
  `None` y los tokens siguen informandose. Cubre: R5, R25, R26.
- [x] T40 — Ampliar `tests/execution/test_presentation/test_executions_routes.py` con fakes:
  `GET /api/v1/executions/{id}` → 200 con `tokens` y `estimated_cost` de la ejecucion, `tokens`,
  `estimated_cost` y el `usage` de cada intento por unidad, y `estimated_cost` nulo sin precio; los
  campos existentes (`execution_id`, `contract_id`, `workspace`, `status`, `unit_ids`, `units`,
  `attempts`, `created_at`, `finished_at`) siguen con el mismo nombre y el mismo significado; el router
  sigue declarando **solo** `GET` y `POST` y no hay ninguna ruta nueva. Cubre: R25, R26, R27, R28, R29.
- [x] T41 — Ampliar `tests/layout/test_layer_dependencies.py` añadiendo `"shared"` a `MODULES`, para
  que el kernel tambien este vigilado: su dominio no importa frameworks ni logging, su aplicacion no
  importa infraestructura y su dominio no usa `print()`. Debe quedar **verde** (hoy lo esta: el kernel
  solo tiene tipos base y el puerto del bus). Si se pone rojo, es un defecto real del kernel:
  documentalo y para. Cubre: R30, R31, R32.
- [x] T42 — Comprobar que `tests/layout/test_execution_scope.py` (dominio y aplicacion de `execution`
  sin red, sin procesos y sin adaptadores de modelo; los comandos siguen siendo cuatro) y
  `tests/layout/test_http_contract.py` (`EXISTING_PAIRS` intacto y `/api/v1/executions` con
  exactamente `POST` y `GET /{execution_id}`) siguen verdes **sin cambios**. Si alguno necesita
  cambiar, es que el diseño se ha torcido: documentalo y para. Cubre: R29, R30, R31.

## Verificacion y cierre

- [x] T43 — Comprobar que `alembic/env.py` ya importa `coetus.execution.infrastructure.persistence.models`
  (no se toca) y ejecutar `alembic upgrade head` y `alembic check`: la columna `tokens_spent` queda
  aplicada y no hay operaciones pendientes (checkpoint C22/C23). Cubre: R24.
- [x] T44 — Regenerar `openapi.yaml` con `python scripts/export_openapi.py` y comprobar la
  **idempotencia**: una segunda ejecucion seguida no cambia el fichero (checkpoint C24). Cubre: R29.
- [x] T45 — Ejecutar la suite completa y `./init.sh` con todo verde y documentar el mapa `R<n> → test`
  en `progress/impl_presupuesto.md`. Cubre: R1–R34 (trazabilidad).

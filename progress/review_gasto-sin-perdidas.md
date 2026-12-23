# Review — feature #18 `gasto-sin-perdidas`

**Veredicto:** APPROVED

> Bugfix `sdd: false`: **no hay `specs/gasto-sin-perdidas/`**, así que **no hay `R<n>`**. La
> trazabilidad se hace contra los **7 `acceptance` de la feature 18** en `feature_list.json`
> (líneas 324–331), que el implementer cita como **C1–C7** (mismo patrón que
> `progress/review_deuda-menor.md`). Cada `C<n>` tiene al menos un test concreto y **verifiqué que
> los tests no son decorativos** revirtiendo el arreglo en una copia fuera del árbol (ver §Pruebas
> independientes).
>
> Recorrido: `docs/architecture.md`, `docs/conventions.md`, `docs/tech_stack.md`, `docs/specs.md`,
> `CHECKPOINTS.md`, `feature_list.json`, el informe `progress/impl_gasto-sin-perdidas.md` y el
> diff completo de `src/` y `tests/`. `./init.sh` → **exit 0, 864 passed**.

## Trazabilidad criterios ↔ tests (sustituye a `R<n>`)

- **C1** [x] «CUANDO el modelo contesta y su escritura se rechaza porque una ruta no esta
  declarada, el uso conocido de ese turno se suma al gasto»
  → adaptador: `tests/execution/test_infrastructure/test_llm_agent_runner.py:632`
  `test_a_rejected_write_reports_the_known_usage` (el `AgentRunError` lleva
  `usage == TokenUsage(1200, 300)`); tarea: `tests/execution/test_use_cases/test_run_execution.py:1740`
  `test_a_rejected_write_still_records_the_known_usage` (`attempts[0].usage.total == 150`,
  `usage_updates == [usage]`, `tokens_spent == usage`).
  **Leído en el código**: `llm_agent_runner.py:154` calcula `usage` y `:157-158` envuelve el rechazo
  de `context.assert_can_write` (`DomainException` → `ArtifactNotOwnedError`) en
  `AgentRunError(str(exc), usage=usage)`; `run_execution.py:207-209` lo lee con `_known_usage` y
  llama a `_record_usage`, que suma (`execution.py:85`).
- **C2** [x] «CUANDO la respuesta no se puede parsear, el uso conocido se suma al gasto»
  → adaptador: `test_llm_agent_runner.py:646` `test_an_unparseable_response_reports_the_known_usage`;
  tarea: `test_run_execution.py:1761` `test_an_unparseable_response_still_records_the_known_usage`.
  **Leído**: `_parse` (`llm_agent_runner.py:202-212`) lanza `AgentRunError` y `:157` lo reenvuelve
  con `usage`; el mensaje no se duplica porque `str(AgentRunError(msg)) == msg`.
- **C3** [x] «El uso se contabiliza en todas las ramas de salida de una unidad (entregada, criterio
  fallido, escalada, interfaz rota), no solo en las que acaban bien» → cinco ramas, con test propio:
  - entregada → `test_run_execution.py:1485` `test_a_roomy_execution_delivers_every_unit_and_accumulates_the_usage`;
  - criterio fallido (original + reintento) → `:1506` `test_the_original_attempt_and_the_retry_each_record_their_usage`;
  - escalada por presupuesto → `:1817` `test_an_escalated_unit_records_the_usage_of_its_attempts`
    (`[150, 150, 150]`, `tokens_spent == TokenUsage(300, 150)`);
  - interfaz rota → `:1831` `test_an_interface_broken_unit_records_the_usage_of_its_attempt`;
  - agente rechazado (la rama que estaba rota) → los tests de C1/C2.
  **Verificado leyendo el flujo completo** (`run_execution.py`): la única llamada al puerto es la de
  `:204`, y **todas** las salidas posteriores contabilizan: la rama buena en `:221-222`
  (`usage = run_result.usage` → `_record_usage` **antes** del verificador y antes de cualquier
  retorno) y la rama de excepción en `:207-209` (el arreglo de esta feature). Las ramas que
  devuelven sin contabilizar son `:158` (criterio no permitido), `:165` (dependencia bloqueada) y
  `:173` (artefacto no reservable): las tres ocurren **antes** de llamar al agente, así que no hay
  turno pagado que perder. No queda ninguna salida con turno pagado sin sumar.
- **C4** [x] «SI el proveedor no reporta el uso y no se puede estimar ENTONCES no se inventa ninguna
  cifra: la unidad falla con su motivo y el gasto queda como estaba»
  → adaptador: `test_llm_agent_runner.py:671` `test_a_response_without_readable_usage_reports_none`
  (`exc_info.value.usage is None`); tarea: `test_run_execution.py:1845`
  `test_an_unknown_usage_records_nothing` (`attempts[0].usage.total == 0`, `usage_updates == []`,
  `tokens_spent == TokenUsage.zero()`), más el preexistente `:1534`
  `test_a_failed_agent_records_no_usage`. **Leído**: `_usage`
  (`llm_agent_runner.py:181-199`) devuelve `None` si el cuerpo no es JSON, no es un dict, no trae
  `choices`, o el contenido no es una cadena (los tres casos en que no se puede **estimar**;
  cuando hay cadena sí estima, como manda el `acceptance` de la feature 10); el uso viaja como
  `None` y `run_execution._known_usage` (`:305-309`) **no registra nada**, dejando el intento en
  `TokenUsage.zero()` (`:217`). Ninguna cifra inventada.
- **C5** [x] «El gasto acumulado es siempre ≥ la suma de los usos conocidos de los turnos pagados»
  → `test_run_execution.py:1779` `test_the_spent_is_the_sum_of_the_known_usages_of_a_failed_run`
  (dos turnos pagados ⇒ `tokens_spent == TokenUsage(200, 100)`, `result.tokens.total == 300`),
  más `:1740`. **Estructuralmente**: `record_usage` solo suma (`execution.py:85`), nunca resta, y el
  uso se registra en cada turno pagado (§C3) ⇒ el acumulado no puede quedar por debajo.
- **C6** [x] «El techo `EXECUTION_MAX_TOKENS` se evalúa contra ese gasto completo: una ejecución que
  lo agota escala con el motivo del presupuesto agotado»
  → `test_run_execution.py:1797` `test_the_ceiling_counts_the_usage_of_a_failed_unit`: con
  `max_tokens=150` y u1 fallando con 150, u2 escala con `TOKEN_BUDGET_EXHAUSTED_REASON` **sin
  llamar al agente** (`contexts == ["u1"]`). **Leído**: `token_budget_exhausted` compara
  `spent.total >= max_tokens` (`token_budget.py:10-14`) y el techo se evalúa en `:187` (entrada de
  la unidad) y `:249` (tras el criterio) contra `execution.tokens_spent`, que ya incluye la rama de
  excepción. El valor viene de la config real: `main.py:94` `max_tokens=settings.execution_max_tokens`
  (`settings.py:31`).
- **C7** [x] «El contrato HTTP existente no cambia»
  → `tests/layout/test_openapi.py::test_openapi_yaml_matches_the_app_schema` y
  `tests/layout/test_http_contract.py::test_the_existing_http_contract_is_frozen` **verdes sin
  tocarlos** (`tests/layout/` → 16 passed; `git diff --name-only -- tests/` no lista ningún fichero
  de `tests/layout/`). `git diff --quiet openapi.yaml` ⇒ **sin cambios**; md5 del working tree
  `13e108bb6a965b1f3962eec842da0e69`, **el mismo que dejó el reviewer de la #15** anotado en
  `progress/current.md`. No se tocó `routes.py`, `schemas.py` ni `deps.py`.

## Tasks completas

- **No aplica**: la feature es `sdd: false` y **no existe `specs/gasto-sin-perdidas/tasks.md`**, así
  que el paso «tasks completas» del protocolo (CHECKPOINT C20) es **N/A**, no un `[ ]` pendiente.
  El leader dejó el plan en `progress/current.md` («Plan») y el implementer lo siguió; las dos
  tasks con checkbox que aparecen en el árbol (`specs/ab-composicion/tasks.md`) pertenecen a la
  feature #15, no a esta.

## Checkpoints

- C1: [x] `pytest tests/` → **864 passed, 0 fallos** (reproducido por mí con `./init.sh`).
- C2: [x] `./init.sh` → **exit 0**, `[OK] Entorno listo. Puedes empezar a trabajar.`
- C3: [x] Sin `print()` de debug: `grep -rn "print(" src/ --include=*.py` → **nada**.
- C4: [x] Sin TODOs sin issue: `grep -rn "TODO\|FIXME\|XXX" src/ --include=*.py` → **nada**.
- C5: [x] Sin temporales: `git status --short` solo lista los ficheros del cambio, el informe y
  `specs/tablero/` (trabajo de `spec_author` de la #16, ajena a esta feature). No hay sondas ni
  restos de la mía (la hice en `$TMPDIR` y la borré).
- C6: [x] El dominio no importa `infrastructure/` ni `application/`: sin cambios en `domain/`;
  `tests/layout/test_layer_dependencies.py` verde.
- C7: [x] La aplicación no importa `infrastructure/`: lo nuevo en `application/` es
  `from coetus.shared.domain.token_usage import TokenUsage` (`exceptions.py:2`) — **shared.domain**,
  dirección permitida por `docs/architecture.md` L46 — y `run_execution.py` reutiliza el import de
  `TokenUsage` que ya tenía (`:68`). Test de layout de capas verde.
- C8: [x] Comunicación por puertos intacta. El **puerto `AgentRunner` no cambió de firma**
  (`agent_runner.py:15-16`: mismo `async def run(...) -> AgentRunDTO`); solo se amplió su docstring
  (`:9-13`) para declarar que un rechazo se lanza como `AgentRunError` con el uso. El import nuevo
  del adaptador es `coetus.shared.domain.exceptions.DomainException` (kernel), permitido.
- C9–C13: [x] N/A: no se tocan entidades, VOs de dominio, DTOs (`AgentRunDTO` sin cambios), commands
  ni repositorios. `AgentRunError` es excepción de **aplicación** (sigue heredando de
  `UseCaseException`, `exceptions.py:7`), no de dominio.
- C14: [x] Nombres coherentes: `_known_usage` (ayudante privado de la tarea), `_write` (refactor del
  adaptador), `usage`/`error_usage` en los dobles. Sin clases nuevas.
- C15–C16: [x] N/A (ni DTOs ni handlers nuevos).
- C17: [x] `get_logger(__name__)` intacto en `llm_agent_runner.py:18`; la tarea sigue sin logger.
- C18: [x] `domain/` y `application/` siguen sin `structlog`/`logging`.
- C19–C20: [x] N/A sin spec (§Tasks completas).
- C21: [x] El mapa `C<n> → test` está documentado en `progress/impl_gasto-sin-perdidas.md` §4 y aquí.
- C22–C23: [x] N/A: sin modelos ni columnas nuevas ⇒ sin migración. `git status --short alembic/`
  → **vacío**.
- C24: [x] `openapi.yaml` **byte a byte igual** (md5 `13e108bb...`), no se tocaron `routes.py` ni
  `schemas.py` ⇒ no hay que re-exportar. `tests/layout` verde.

## Pruebas independientes (que los tests no son decorativos)

No me fié del informe para la parte crítica. Copié el repositorio a `$TMPDIR` (fuera del árbol, sin
tocar el repo) y **revertí el arreglo** en dos puntos para comprobar que los tests nuevos lo
detectan:

1. `run_execution.py`: devolví la rama de excepción a su estado previo (sin `_known_usage` ni
   `_record_usage`) → **fallan 4** de los 7 tests de `TestRunExecutionUsageOnFailure`
   (`test_a_rejected_write_still_records_the_known_usage`, `test_an_unparseable_response_still_records_the_known_usage`,
   `test_the_spent_is_the_sum_of_the_known_usages_of_a_failed_run`, `test_the_ceiling_counts_the_usage_of_a_failed_unit`).
2. `llm_agent_runner.py`: quité `usage=usage` del `AgentRunError` de `:158` → **fallan 3** de los 4
   tests de `TestLlmAgentRunnerUsageOnRejection` (los tres que exigen uso conocido). Los que quedan
   verdes son exactamente los de C4 (`…reports_none`, `…records_nothing`) y los de las ramas que ya
   funcionaban (escalada / interfaz rota), que **deben** seguir verdes sin el arreglo: es la
   confirmación de que el agujero era solo la rama de excepción.

Resultado global de la prueba: **7 failed, 4 passed** con el arreglo revertido; **11 passed** con el
código del implementer. Los tests fijan el defecto real, no una réplica.

## Cambios requeridos

Ninguno.

## Observaciones (ninguna bloqueante)

1. **El enlace adaptador ↔ tarea se prueba en dos piezas, no de una vez.** El adaptador demuestra que
   el `AgentRunError` lleva `usage` (`test_llm_agent_runner.py:632`) y la tarea demuestra que lo lee
   del error (`test_run_execution.py:1740`), pero ese segundo test lo comprueba con un `FakeAgentRunner`
   que lanza un `AgentRunError` construido a mano (`test_run_execution.py:386-387`), no con el
   adaptador real. Como `_known_usage` usa `getattr(exc, "usage", None)` sobre la **misma** clase
   `AgentRunError` en ambos lados, el contrato queda cerrado; un test único con
   `LlmAgentRunner` + `httpx.MockTransport` cableado dentro de `RunExecution` lo dejaría blindado
   contra un futuro cambio de tipo. Es sugerencia, no defecto de esta feature.
2. **La envoltura del adaptador es una lista blanca.** `llm_agent_runner.py:157` captura
   `(AgentRunError, DomainException, OSError)`. Revisé `_write` (`:162-179`) y esos tres tipos son
   los únicos que pueden salir de ahí (`assert_can_write` → `ArtifactNotOwnedError` (dominio),
   `resolve_artifact_path` → `InvalidWorkspacePathError` (dominio), `mkdir`/`write_text` → `OSError`,
   parseo → `AgentRunError`), así que hoy no queda hueco. Si mañana `_write` pudiera lanzar otra cosa,
   el turno se volvería a perder en silencio; un `except Exception` con re-lanzado tipado sería más
   robusto. No afecta a los criterios C1/C2, que nombran exactamente esas rutas.
3. **`usage if usage is not None else TokenUsage.zero()` (`run_execution.py:217`) es redundante**:
   `AgentRunError.usage` o es un `TokenUsage`, o es `None`, y en ese caso no se registró nada. Es un
   `or TokenUsage.zero()` disfrazado. Cosmético.
4. **`AgentRunError` cambió de tipo a la salida del adaptador (5 tests existentes, documentado).**
   Antes `ArtifactNotOwnedError` / `InvalidWorkspacePathError` subían tal cual; ahora suben envueltas
   en `AgentRunError` (el error del **puerto**, que es la convención: `docs/conventions.md:180-184`
   dice que un adaptador traduce el fallo al error de su puerto). El cambio **no rompe HTTP**:
   el único consumidor de `AgentRunner.run` es `run_execution.py:204`, que captura `Exception`
   (`grep` de callers confirma que no hay otro), y los handlers que mapean esas dos excepciones de
   dominio (`execution/infrastructure/presentation/exception_handlers.py:50-55`) sirven a la
   creación de contratos y a la reserva de artefactos, que **no** pasan por el adaptador. Los 5
   tests que cambiaron son exactamente los 5 que fijaban el tipo antiguo
   (`test_llm_agent_runner.py`: 3 en `TestLlmAgentRunnerOwnership` — `test_a_foreign_path…`,
   `test_a_path_that_escapes…`, `test_an_absolute_path…` — y 2 en `TestLlmAgentRunnerRetryContext`),
   y los que comprobaban la ruta ofensora en el mensaje la siguen comprobando (`assert "src/u2.py" in
   str(exc_info.value)`, `assert "fuera.py" in …`). Justificado.
5. **Ficheros de test existentes que cambiaron (para el acta):** solo dos, ambos del módulo
   `execution`, más sus `.pyc` versionados:
   - `tests/execution/test_infrastructure/test_llm_agent_runner.py`: −2 imports
     (`ArtifactNotOwnedError`, `InvalidWorkspacePathError`), 5 `pytest.raises` retipados y **+4**
     tests (clase `TestLlmAgentRunnerUsageOnRejection`, `:631-683`).
   - `tests/execution/test_use_cases/test_run_execution.py`: `FakeAgentRunner.__init__`/`run`
     (`:368`, `:376`, `:386-387`), `Wiring` (`:516`, `:527`) y `_wiring` (`:574`, `:592`) ganan
     `error_usage` con valor por defecto `None` ⇒ **el resto de la suite no cambia**; **+7** tests
     (clase `TestRunExecutionUsageOnFailure`, `:1739-1859`).
   Total **+11** (853 → 864), que cuadra con lo que dice el informe y con lo que imprime
   `./init.sh`. Los dobles de los scripts de la #15
   (`tests/scripts/test_ab_composicion_*.py`) implementan `AgentRunner` pero **no** cambian: la
   firma del puerto no se tocó.
6. **Ruido en `git status` (ajeno a esta feature).** El repo versiona `__pycache__/*.pyc`, así que
   el diff muestra `.pyc` modificados; y el árbol trae cambios sin commitear de la **#15**
   (`docs/diagramas.md`, `progress/ab_composicion.*`, `progress/review_ab-composicion.md`,
   `specs/ab-composicion/tasks.md`, `feature_list.json` con #15 → `done` y #16 → `spec_ready`) y
   `specs/tablero/` sin seguimiento (trabajo de `spec_author` de la #16). **Nada de eso es del
   implementer de esta feature.** Su diff real es: `exceptions.py`, `interfaces/agent_runner.py`,
   `tasks/run_execution.py`, `infrastructure/adapters/llm_agent_runner.py`, los dos ficheros de
   test citados y `progress/current.md` (+ el informe). Sin `routes.py`, sin `schemas.py`, sin
   `openapi.yaml`, sin `alembic/`, sin red en ningún test nuevo (adaptador con `httpx.MockTransport`;
   tarea con dobles de los puertos).
7. **Alcance declarado y respetado.** El informe §5 deja fuera, con decisión del leader, sumar el uso
   del clasificador y del redactor del contrato: esas llamadas ocurren antes de que exista la
   ejecución y no forman parte de `EXECUTION_MAX_TOKENS`. Confirmado: `grep` no muestra cambios en
   `llm_task_classifier.py` ni en `llm_contract_drafter.py`.

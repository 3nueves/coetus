# Implementación — Feature #18 `gasto-sin-perdidas` (bugfix, `sdd: false`, sin spec)

> Los criterios de aceptación viven en `feature_list.json` (feature 18); no hay `specs/gasto-sin-perdidas/`
> porque es un bugfix. Este informe mapea **C1–C7** (los siete criterios) → evidencia.
> Suite: **864 tests verdes** (853 de partida + 11 nuevos) y `./init.sh` en verde.
> `ruff check src tests alembic` limpio. Sin cambios en la capa de presentación ⇒ `openapi.yaml` no se
> toca (`git diff --quiet openapi.yaml` sigue diciendo «sin cambios»).

## 1. El defecto y el arreglo en una frase

El uso de un turno **se conocía** (`llm_agent_runner.py` lo calculaba tras la respuesta del modelo) pero
**se perdía** por dos salidas que lo tiraban: el adaptador lo descartaba al rechazar la escritura (ruta
ajena, ruta que escapa, JSON ilegible) y `run_execution` salía por el `except` **antes** de
`usage = run_result.usage` / `_record_usage`. El turno se pagaba y no se contaba, así que el techo
`EXECUTION_MAX_TOKENS` se quedaba corto. El arreglo lleva el uso conocido **fuera del adaptador dentro
del error del puerto** y hace que `run_execution` lo registre **en la rama de excepción**, igual que ya
lo hacía en las ramas que acaban bien.

## 2. Decisiones de diseño (y por qué)

### 2.1 El uso viaja en el error del puerto (`AgentRunError.usage`)

`AgentRunError` gana un campo opcional `usage: TokenUsage | None`. El adaptador calcula el uso justo
después de la respuesta (`_usage`) y envuelve **todo fallo posterior** en
`AgentRunError(str(exc), usage=usage)`:

| Fallo tras la respuesta | Antes lanzaba | Ahora lanza |
|---|---|---|
| Ruta que no es de la unidad (`context.assert_can_write`) | `ArtifactNotOwnedError` | `AgentRunError(..., usage=conocido)` |
| Ruta que escapa del workspace (`resolve_artifact_path`) | `InvalidWorkspacePathError` | `AgentRunError(..., usage=conocido)` |
| JSON ilegible (`_parse`) | `AgentRunError` (sin uso) | `AgentRunError(..., usage=conocido)` |
| Fallo de escritura en disco (`write_text`) | `OSError` | `AgentRunError(..., usage=conocido)` |

Por qué **así** y no «devolver el rechazo en el `AgentRunDTO`» (la alternativa que sugería el leader):
la convención del proyecto es de **errores explícitos** (`docs/architecture.md` §2: «las funciones que
pueden fallar lanzan excepciones nombradas»), y el adaptador ya traduce el fallo del servicio externo al
error de su puerto (`docs/conventions.md` §Infrastructure). Devolver un DTO con «rechazo» mezclaría dos
formas de señalar el mismo fallo (excepción para el fallo de red, valor para el rechazo) y obligaría a
`run_execution` a inspeccionar el DTO en la rama buena. Con el error que lleva el uso, el flujo queda
simétrico: **la rama de excepción también suma**.

### 2.2 El uso desconocido no se inventa (C4)

`_usage` devuelve `TokenUsage | None`. Devuelve `None` cuando el proveedor no reporta el bloque `usage`
**y** no se puede estimar (el cuerpo no es JSON, no trae `choices`, o el contenido no es una cadena).
`run_execution` lee el uso con `_known_usage(exc)` (`getattr(exc, "usage", None)` + `isinstance`), que
devuelve `None` si el error no lo trae (fallo de red, cuerpo ilegible): en ese caso **no se registra
nada** y el intento queda con uso cero.

### 2.3 El uso se registra antes de mirar el criterio

Se conserva el orden que ya existía: `_record_usage` va **antes** del verificador, así que las ramas
«criterio fallido» e «interfaz rota» ya sumaban y siguen sumando. La novedad es solo que la rama de
excepción (ruta ajena / JSON ilegible) ahora también suma, con lo que **las cinco salidas de una unidad**
—entregada, criterio fallido, escalada, interfaz rota y agente rechazado— contabilizan su uso conocido.

## 3. Ficheros tocados

| Fichero | Qué cambia |
|---|---|
| `src/coetus/execution/application/exceptions.py` | `AgentRunError` gana `__init__(message, usage=None)` y el atributo `usage` |
| `src/coetus/execution/application/interfaces/agent_runner.py` | Docstring del puerto: declara que un rechazo se lanza como `AgentRunError` llevando el uso conocido |
| `src/coetus/execution/infrastructure/adapters/llm_agent_runner.py` | `_call` calcula el uso tras la respuesta y envuelve los fallos posteriores; nuevo `_write`; `_usage` pasa a `TokenUsage \| None` |
| `src/coetus/execution/application/tasks/run_execution.py` | La rama `except` registra el uso conocido (`_known_usage` + `_record_usage`) y lo deja en el intento |
| `tests/execution/test_infrastructure/test_llm_agent_runner.py` | 5 tests de propiedad actualizados (ahora esperan `AgentRunError`); **+4** tests de uso en el rechazo |
| `tests/execution/test_use_cases/test_run_execution.py` | `FakeAgentRunner`/`Wiring`/`_wiring` ganan `error_usage`; **+7** tests del gasto sin pérdidas |
| `progress/current.md` | Nota del enfoque elegido (antes de tocar código) |

**Sin cambios** en `routes.py`, `schemas.py`, `openapi.yaml`, `alembic/` ni el contrato HTTP.

### Tests existentes que cambian, y por qué

Los **5** tests de propiedad del adaptador (`TestLlmAgentRunnerOwnership` ×3 y
`TestLlmAgentRunnerRetryContext` ×2) esperaban `ArtifactNotOwnedError` / `InvalidWorkspacePathError`.
Ahora el adaptador **envuelve** esos fallos en `AgentRunError` (con el uso conocido), que es el error del
puerto: los tests pasan a `pytest.raises(AgentRunError)` y comprueban además que la ruta ofensora sigue
apareciendo en el mensaje. El resto de esos ficheros (y los dobles de la feature #15) no cambian porque
`usage` sigue con su valor por defecto.

## 4. Trazabilidad `C<n>` → test

| Criterio de la feature #18 | Evidencia |
|---|---|
| **C1** «CUANDO el modelo contesta y su escritura se rechaza porque una ruta no está declarada, el uso conocido de ese turno se suma al gasto» | `test_llm_agent_runner.py::TestLlmAgentRunnerUsageOnRejection::test_a_rejected_write_reports_the_known_usage` (el error lleva `usage == TokenUsage(1200, 300)`) y `test_run_execution.py::TestRunExecutionUsageOnFailure::test_a_rejected_write_still_records_the_known_usage` (`execution.tokens_spent == usage`, `usage_updates == [usage]`) |
| **C2** «CUANDO la respuesta no se puede parsear, el uso conocido se suma al gasto» | `test_llm_agent_runner.py::TestLlmAgentRunnerUsageOnRejection::test_an_unparseable_response_reports_the_known_usage` + `test_run_execution.py::TestRunExecutionUsageOnFailure::test_an_unparseable_response_still_records_the_known_usage` |
| **C3** «El uso se contabiliza en todas las ramas de salida de una unidad» | Entregada → `TestRunExecutionUsage::test_a_roomy_execution_delivers_every_unit_and_accumulates_the_usage`; criterio fallido → `TestRunExecutionUsage::test_the_original_attempt_and_the_retry_each_record_their_usage`; escalada → `TestRunExecutionUsageOnFailure::test_an_escalated_unit_records_the_usage_of_its_attempts`; interfaz rota → `TestRunExecutionUsageOnFailure::test_an_interface_broken_unit_records_the_usage_of_its_attempt`; agente rechazado → los tests de C1/C2 |
| **C4** «SI el proveedor no reporta el uso y no se puede estimar, no se inventa ninguna cifra» | `test_llm_agent_runner.py::TestLlmAgentRunnerUsageOnRejection::test_a_response_without_readable_usage_reports_none` (`usage is None`), `test_run_execution.py::TestRunExecutionUsageOnFailure::test_an_unknown_usage_records_nothing` y el ya existente `TestRunExecutionUsage::test_a_failed_agent_records_no_usage` |
| **C5** «El gasto acumulado es siempre ≥ la suma de los usos conocidos de los turnos pagados» | `TestRunExecutionUsageOnFailure::test_the_spent_is_the_sum_of_the_known_usages_of_a_failed_run` (dos turnos pagados ⇒ `tokens_spent == 2·usage`, `result.tokens.total == 300`) + `test_a_rejected_write_still_records_the_known_usage` |
| **C6** «El techo `EXECUTION_MAX_TOKENS` se evalúa contra ese gasto completo» | `TestRunExecutionUsageOnFailure::test_the_ceiling_counts_the_usage_of_a_failed_unit`: u1 falla sumando 150 (`max_tokens=150`), u2 escala con `TOKEN_BUDGET_EXHAUSTED_REASON` **sin llamar al agente** |
| **C7** «El contrato HTTP existente no cambia» | `tests/layout/test_openapi.py::test_openapi_yaml_matches_the_app_schema` y `tests/layout/test_http_contract.py::test_the_existing_http_contract_is_frozen` verdes; `git diff --quiet openapi.yaml` ⇒ sin cambios |

## 5. Alcance que se deja fuera (decidido por el leader; NO implementado)

El gasto de la ejecución **sigue sin sumar** la llamada del **clasificador** (`LlmTaskClassifier`) ni la
del **redactor del contrato** (`LlmContractDrafter`). Esas dos llamadas ocurren **antes de que exista la
ejecución** (clasificar la tarea y redactar el borrador del contrato), así que no forman parte del techo
`EXECUTION_MAX_TOKENS`; atribuirlas exigiría guardar su uso en la tarea, lo que es otra feature. No se ha
tocado ni `llm_task_classifier.py` ni `llm_contract_drafter.py`. Queda dicho aquí para que el reviewer no
lo cuente como olvido.

## 6. Verificación

```bash
python3 -m pytest tests/execution/test_infrastructure/test_llm_agent_runner.py -q   # 44 passed (antes 40)
python3 -m pytest tests/execution/test_use_cases/test_run_execution.py -q           # 73 passed (antes 66)
ruff check src tests alembic                                                        # All checks passed!
./init.sh                                                                           # 864 passed, entorno listo (exit 0)
```

- **Tests de partida:** 853. **Tests finales:** 864 (+11: 4 en el adaptador, 7 en la tarea).
- **Sin red y sin procesos:** los tests nuevos usan `httpx.MockTransport` (adaptador) y dobles de los
  puertos (tarea); no se ha añadido ningún test que salga a la red.
- **Sin tocar la presentación** ⇒ `openapi.yaml` byte a byte igual. **Sin migraciones** ⇒ `alembic/` no se
  toca.
- No se ha marcado la feature #18 como `done` (espera al reviewer) y no se ha hecho `git commit`.

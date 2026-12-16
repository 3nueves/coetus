# Review — feature 7 `ajustes-ejecucion-real` (2.ª pasada)

**Veredicto:** APPROVED

> Segunda pasada sobre el mismo trabajo, tras la ronda de cambios del implementer
> (`progress/impl_ajustes-ejecucion-real.md` §0). El defecto bloqueante de la primera pasada
> (`InterfaceArtifactNotOwnedError` → **500** en vez de **422**) está **arreglado, medido por mí y
> fijado con tests que fallan si se quita el arreglo**. Los seis hallazgos menores están cerrados.
> Todo lo demás sigue verde y sin regresión: **527 tests**, `./init.sh` en verde, `ruff` limpio,
> `alembic check` = 0, `openapi.yaml` idempotente **con el mismo `md5` que antes del arreglo**,
> `tests/layout/**` sin cambios y 32/32 tasks en `[x]`.

## Qué cambió desde la primera pasada (verificado fichero a fichero)

| # | Hallazgo de la 1.ª pasada | Estado | Comprobación mía |
|---|---|---|---|
| 1 | **Bloqueante**: `InterfaceArtifactNotOwnedError` no estaba registrada en `UNPROCESSABLE_EXCEPTIONS` → `POST /api/v1/contracts` con artefacto ajeno devolvía **500** | **Corregido** | `exception_handlers.py` l.16 (import) y l.49 (registro). Medido por HTTP con el **caso de uso real**: **422**, no persistido. Test de sensibilidad: sin el registro, los 2 tests nuevos **fallan** |
| 2 | `design.md` §10.1 decía «las líneas de liberación de `u1` y `u2`» | **Corregido** | `design.md` l.531: «la línea de liberación de `u1` (**una**, no dos: `u1` escala y el `break` impide que `u2` llegue a reservar…)». Reproducido a mano: `handoff_log == ['u1 liberada: src/u1.py']` |
| 3 | `impl §4.2` decía «`httpx` 0.28» (la instalada es 0.27.0) | **Corregido** | `impl` l.139: «En `httpx` **0.27.0** (la instalada)». Confirmado: `python -c "import httpx; print(httpx.__version__)"` → `0.27.0` |
| 4 | Docstring obsoleto de `test_a_red_criterion_does_not_deliver_the_unit` («queda reservada») | **Corregido** | `test_run_execution.py` l.667‑673: «queda pendiente, con su log y su artefacto libre», con el porqué del `break` |
| 5 | `_contract_result` construía `InterfaceResult(produces="u1", consumes="u1")` (combinación que el dominio rechaza) | **Corregido** | `test_contracts_routes.py` l.82‑83: `produces="u1", consumes="u2"`. Además `_body()` (mismo defecto) es ahora **válido para el dominio real** (dos unidades: `u1` produce, `u2` consume) |
| 6 | `R4` en HTTP se verificaba solo con un fake que devolvía el artefacto ya resuelto | **Cerrado** | Nueva clase `TestCreateContractEndpointWithTheRealUseCase` (`test_contracts_routes.py` l.320‑359) cablea el **`CreateContract` real** y comprueba por HTTP la resolución real, el `artifact` explícito y el **422** del ajeno |

Además, y como pedía la 1.ª pasada, se corrigió el **razonamiento** de `design.md` §4.4 (l.219‑229:
«la herencia **no** basta para el mapeo HTTP», con la explicación del registro clase a clase y del MRO
de Starlette y la medición 500 → 422) y `exception_handlers.py` se añadió a la tabla de ficheros de
`design.md` §3 (l.18) y a la tabla de tests de §10 (l.516).

## Verificación del defecto bloqueante (repetida por mí, no leída del informe)

**1) Registro presente.** `src/coetus/execution/infrastructure/presentation/exception_handlers.py`:

```
l.16   InterfaceArtifactNotOwnedError,          # import
l.49   InterfaceArtifactNotOwnedError,          # dentro de UNPROCESSABLE_EXCEPTIONS
```

**2) 422 por HTTP con el caso de uso REAL** (`ASGITransport(raise_app_exceptions=False)`, dependencia
`get_create_contract` sustituida por un `CreateContract` real con lectores mínimos y un repositorio que
captura; cuerpo con `u1` → `src/a.py` y `u2` → `src/b.py`):

```
sin artifact        -> 201 | artifact respuesta: src/a.py | persistido: src/a.py
artifact propio     -> 201 | artifact respuesta: src/a.py
artifact ajeno (u2) -> 422 | persistido: None | detalle: la unidad u1 no posee el artefacto src/b.py que declara su interfaz
```

Antes del arreglo este último caso devolvía **500** (medido en la 1.ª pasada). Ahora es **422**, el
contrato **no se persiste** y el `detail` es el mensaje de dominio. Coincide con
`docs/conventions.md` (`ValidationError → 422`) y con `design.md` §4.4.

**3) El test no es vacío.** Ejecuté la suite completa con un plugin propio (fuera del repo, en
`$TMPDIR`) que **quita** `InterfaceArtifactNotOwnedError` de `UNPROCESSABLE_EXCEPTIONS` antes de que se
importe `coetus.main`:

```
FAILED tests/execution/test_presentation/test_contracts_routes.py::TestCreateContractEndpoint::test_returns_422_when_the_artifact_is_not_owned_by_the_producing_unit
FAILED tests/execution/test_presentation/test_contracts_routes.py::TestCreateContractEndpointWithTheRealUseCase::test_rejects_a_foreign_artifact_with_the_real_use_case
2 failed, 525 passed
```

Los dos fallan exactamente por el 500 (`InterfaceArtifactNotOwnedError` propagada desde
`contract.py:86`). El test detecta de verdad el defecto: uno fija el borde HTTP con el fake y el otro
recorre el camino real (ruta → `InterfaceDraft` → `CreateContract` → `Contract.__post_init__` →
`InterfaceArtifactNotOwnedError` → handler). El segundo, además, aserta `repository.saved is None`
(l.359), así que también cubre el «no persistirlo» de R3 por HTTP.

## Sin regresión (salida real)

| Comando | Resultado |
|---|---|
| `./init.sh` | `[OK] Entorno listo. Puedes empezar a trabajar.` — `527 passed, 1 warning in 2.57s` |
| `python -m pytest tests/ -q` | `527 passed in 2.59s`, **exit 0** |
| `ruff check src tests alembic` | `All checks passed!` — exit 0 |
| `DB_URL=… alembic upgrade head` + `alembic check` | `0001 → 0002 → 0003 → 0004_rectificacion`; `No new upgrade operations detected.` — **exit 0** |
| `python scripts/export_openapi.py` ×2 | `md5` = `c328b70a1834f701acede5489870c81b` en las dos → **idempotente**; **el mismo hash que en la 1.ª pasada**, así que el arreglo **no** cambió el contrato HTTP |
| Suite con `socket.connect`/`connect_ex` bloqueados | `527 passed` — **ningún test sale a la red** |
| Suite con `subprocess.Popen/run` instrumentado | `REVIEW_SUBPROCESS_CALLS=8`, **los 8** desde `tests/execution/test_infrastructure/test_shell_criterion_verifier.py` (el verificador preexistente) |
| `stat tests/layout/*.py` | `test_execution_scope.py` 01:50, `test_http_contract.py` 01:50, `test_layer_dependencies.py` 00:12 — **sin cambios** |
| `ls src/coetus/execution/application/commands/` | exactamente **cuatro** (`create_contract`, `deliver_unit`, `launch_execution`, `reserve_artifact`) — R21 |
| `grep execution alembic/env.py` | l.21: importa `coetus.execution.infrastructure.persistence.models` |
| `ls alembic/versions/*.py` | `0001`…`0004` — **ninguna migración nueva** |
| `find src tests specs … -newermt "2026-12-15 07:23"` | solo los 6 ficheros del arreglo: `exception_handlers.py` (07:24), `design.md` (07:24), `test_run_execution.py` (07:24), `test_contracts_routes.py` (07:25), `impl_*.md` (07:25) y `openapi.yaml` (07:25, regenerado con el mismo contenido). **Nada fuera de alcance** |
| Recuento | 527 = 523 de la 1.ª pasada + **4 tests nuevos** (`test_returns_422_when_the_artifact_is_not_owned_by_the_producing_unit`, `test_resolves_the_artifact_with_the_real_use_case`, `test_keeps_an_explicit_artifact_with_the_real_use_case`, `test_rejects_a_foreign_artifact_with_the_real_use_case`) |

**R8 re-verificado sobre el payload real** (contexto construido desde un `Contract` de tres unidades y
enviado por `LlmAgentRunner` con `httpx.MockTransport`), sin cambios respecto a la 1.ª pasada:

```
{"unidad": {"id": "u1", "titulo": "…", "agente": "a1", "artefactos": ["src/u1.py"], "criterio": "…"},
 "interfaces": [{"firma": "saluda(nombre)", "produce": "u3", "consume": "u1", "artefacto": "src/u3.py"}]}
```

Ausentes: título, criterio y agente de `u2`/`u3`, `src/u2.py`, `src/u2b.py` y cualquier clave de
dependencias. Única ruta ajena: el artefacto declarado en la interfaz. **R8 en pie.**

## Trazabilidad requirements ↔ tests

Asertos leídos en el fichero. Sin cambios salvo donde se indica (R3/R4 ganan cobertura por HTTP con el
caso de uso real).

| R | Test que lo verifica de verdad | Veredicto |
|---|---|---|
| R1 | `test_domain/test_interface_declaration.py::TestInterfaceDeclaration::test_keeps_the_artifact_of_the_signature` (l.22‑29), `::test_exposes_the_artifact_as_a_field` (l.54‑61); `test_domain/test_contract_creation.py::TestInterfaceArtifactResolution::test_keeps_an_explicit_artifact_of_the_producing_unit` (l.165‑178); `test_use_cases/test_create_contract.py::…::test_the_persisted_contract_carries_the_artifact` (l.229‑240) | [x] |
| R2 | `test_contract_creation.py::…::test_resolves_an_empty_artifact_to_the_first_of_the_producing_unit` (l.151‑163); `test_create_contract.py::…::test_resolves_an_empty_artifact_to_the_first_of_the_producing_unit` (l.197‑207) | [x] |
| R3 | `test_contract_creation.py::…::test_rejects_an_artifact_of_another_unit` (l.180‑195), `::test_rejects_an_unknown_producing_unit_before_the_artifact` (l.197‑206); `test_create_contract.py::…::test_rejects_an_artifact_of_another_unit_without_persisting` (l.242‑262, `saved == []`); **nuevo** `test_contracts_routes.py::TestCreateContractEndpointWithTheRealUseCase::test_rejects_a_foreign_artifact_with_the_real_use_case` (l.347‑359, **422** + `repository.saved is None` por HTTP real) | [x] |
| R4 | `test_contracts_routes.py::TestCreateContractEndpoint::test_returns_201_without_the_artifact_and_the_resolved_one` (l.271‑281), `::test_passes_an_explicit_artifact_to_the_draft` (l.283‑294), `::test_leaves_the_artifact_of_the_draft_empty_when_it_is_missing` (l.296‑305); **nuevo** `::TestCreateContractEndpointWithTheRealUseCase::test_resolves_the_artifact_with_the_real_use_case` (l.321‑331, resolución **real** observable por HTTP) y `::test_keeps_an_explicit_artifact_with_the_real_use_case` (l.333‑345); `TestGetContractEndpoint::test_returns_the_artifact_of_each_interface` (l.372‑378) | [x] |
| R5 | `test_infrastructure/test_contract_repository.py::TestSQLAlchemyContractRepositoryInterfaceArtifact::test_the_interface_artifact_survives_the_round_trip` (l.174‑185), `::test_reads_a_contract_saved_without_the_artifact_key` (l.186‑210) | [x] |
| R6 | `test_domain/test_agent_context.py::TestAgentContextInterfaceArtifact::test_carries_the_artifact_of_every_interface_it_touches` (l.190‑197), `::test_keeps_the_declared_artifact_of_each_interface` (l.214‑236) | [x] |
| R7 | `test_infrastructure/test_llm_agent_runner.py::TestLlmAgentRunnerInterfaceArtifact::test_the_request_carries_the_artifact_of_each_interface` (l.257‑274, dict entero del **cuerpo real**), `::test_an_interface_without_an_artifact_sends_an_empty_one` (l.276‑287) | [x] |
| R8 | `test_agent_context.py::TestAgentContext::test_does_not_carry_anything_from_the_other_units` (l.106‑112), `::test_has_no_field_for_the_other_units_nor_the_contract` (l.114‑126); `::TestAgentContextInterfaceArtifact::test_the_interface_artifact_is_the_only_foreign_path` (l.199‑212); `test_run_execution.py::TestRunExecutionHappyPath::test_the_agent_only_sees_its_own_unit_and_its_interfaces` (l.646‑663); **más** mi volcado del payload real | [x] |
| R9 | `test_interface_declaration.py::…::test_still_rejects_an_empty_signature` (l.35‑38), `::test_still_rejects_producing_and_consuming_the_same_unit` (l.40‑43), `::test_is_immutable` (l.45‑52); `test_contract_creation.py::TestInterfaceArtifactResolution::*`; `tests/layout/test_layer_dependencies.py::test_domain_does_not_import_frameworks_or_logging`, `::test_domain_does_not_use_print` | [x] |
| R10 | `test_llm_agent_runner.py::TestLlmAgentRunnerErrorMessages::test_a_timeout_without_a_message_reports_its_type` (l.306‑318); `test_run_execution.py::TestRunExecutionAgentFailureReason::test_the_reason_carries_the_adapter_message_and_is_never_empty` (l.1391‑1417) | [x] |
| R11 | `tests/tasks/test_infrastructure/test_llm_task_classifier.py::TestLlmTaskClassifierErrorMessages::test_a_timeout_without_a_message_reports_its_type` | [x] |
| R12 | `test_llm_agent_runner.py::…::test_a_failure_with_a_message_keeps_it` (l.320‑331); `test_llm_task_classifier.py::…::test_a_failure_with_a_message_keeps_it`, `::test_an_http_status_failure_keeps_a_non_empty_message`; `test_run_execution.py::…::test_the_reason_keeps_the_message_when_there_is_one` (l.1419‑1438) | [x] |
| R13 | `test_run_execution.py::…::test_the_reason_carries_the_adapter_message_and_is_never_empty` (l.1417), `::test_the_reason_keeps_the_message_when_there_is_one`; `TestRunExecutionFailures::test_a_failed_unit_always_carries_a_reason` (l.757‑766) | [x] |
| R14 | `test_domain/test_contract_registry.py::TestReleaseReservedArtifacts::test_releases_the_reserved_artifacts_of_a_not_delivered_unit` (l.186‑196); `test_run_execution.py::TestRunExecutionRelease::test_a_failed_unit_releases_its_reserved_artifacts` (l.1295‑1304), `::test_an_escalated_unit_releases_its_reserved_artifacts` (l.1306‑1314); `test_contract_repository.py::TestSQLAlchemyContractRepositoryRelease::test_releases_the_reserved_artifacts_and_writes_the_line` (l.213‑230) | [x] |
| R15 | `test_contract_registry.py::…::test_does_not_touch_the_artifacts_of_a_delivered_unit` (l.198‑215); `test_run_execution.py::…::test_the_artifacts_of_an_already_delivered_unit_are_untouched` (l.1352‑1363); `test_contract_repository.py::…::test_does_not_touch_a_delivered_unit` (l.231‑248) | [x] |
| R16 | `test_contract_registry.py::…::test_adds_one_line_per_unit_to_the_handoff` (l.217‑230), `::test_returns_nothing_and_writes_nothing_without_reservations` (l.232‑237); `test_contract_repository.py::…::test_releases_the_reserved_artifacts_and_writes_the_line`, `::test_returns_nothing_when_there_is_nothing_reserved` | [x] |
| R17 | `test_run_execution.py::TestRunExecutionRelease::test_a_later_execution_reserves_and_delivers_the_released_artifact` (l.1316‑1336) | [x] |
| R18 | `test_run_execution.py::…::test_the_release_is_persisted_before_the_finish_event` (l.1373‑1387), `::test_the_release_does_not_add_a_commit` (l.1365‑1371); código `run_execution.py` l.127‑131 | [x] |
| R19 | `test_contract_registry.py::…::test_keeps_the_owner_and_the_declared_structure` (l.239‑250); `test_contract_repository.py::TestSQLAlchemyContractRepositoryRelease::*`; `contract_repository.py` l.178‑202 | [x] |
| R20 | `tests/layout/test_http_contract.py::test_the_existing_http_contract_is_frozen`, `::test_the_execution_routes_do_not_collide_with_the_existing_ones` (**sin cambios**); `test_contracts_routes.py::TestContractsRouterScope::test_only_declares_get_and_post` (l.485‑492); `openapi.yaml` (`artifact` opcional en la petición, requerido en la respuesta) — y el **arreglo no cambió el contrato HTTP**: mismo `md5` de `openapi.yaml` que antes | [x] |
| R21 | `tests/layout/test_execution_scope.py::test_creation_is_the_only_writer_of_the_structure` (**sin cambios**), `::test_launching_an_execution_does_not_write_the_structure`; `ls application/commands/` → cuatro ficheros; `test_run_execution.py::TestRunExecutionScope::test_needs_both_ports_and_a_commit_function` (l.854‑872) | [x] |
| R22 | `tests/layout/test_execution_scope.py::test_execution_domain_and_application_do_not_import_network_or_processes`, `::test_execution_domain_and_application_do_not_shell_out_or_call_a_model`, `::test_only_the_adapters_use_the_network_or_launch_processes`, `::test_the_execution_adapters_are_the_two_that_do_io` (**sin cambios**); `tests/layout/test_layer_dependencies.py::*` (**sin cambios**); `test_run_execution.py::TestRunExecutionScope::test_does_not_import_network_or_processes` | [x] |
| R23 | Verificado empíricamente: `527 passed` con `socket.connect`/`connect_ex` bloqueados; los 8 `subprocess` son todos del test del verificador preexistente | [x] |
| R24 | Las cinco aserciones de `design.md` §10.1 + los dos constructores, comprobados uno a uno (abajo) | [x] |

### R24 — aserciones existentes actualizadas: intención conservada

| Test | Antes | Ahora | ¿Conserva la intención? |
|---|---|---|---|
| `test_run_execution.test_a_red_criterion_does_not_deliver_the_unit` (l.666‑689) | `artifact_statuses["src/u1.py"] == RESERVED_STATUS` | `== FREE_STATUS` (l.683) | **Sí**: sigue asertando `unit_statuses["u1"] == PENDING`, `status == "escalada"`, `reason == REPAIR_UNAVAILABLE_REASON`, `criterion_log == "1 failed"` y los dos `CriterionFailed`. Docstring ya coherente |
| `test_run_execution.test_an_agent_failure_keeps_the_execution_going` (l.719‑734) | `== RESERVED_STATUS` | `== FREE_STATUS` (l.734) | **Sí**: los tres contextos, los tres `fallida` con `"el modelo no respondió"`, `FAILED_EXECUTION_STATUS` y `delivered/failed` del evento |
| `test_run_execution.test_a_foreign_file_from_the_agent_fails_the_unit` (l.736‑746) | `handoff_log == []` | `== ["u1 liberada: src/u1.py"]` (l.745) | **Sí** y más estricto: `fallida`, `"src/u9.py"` en el motivo, `unit_statuses["u1"] == PENDING` |
| `test_run_execution.test_the_structure_survives_a_failed_run` (l.815‑824) | `handoff_log == []` | `== ["u1 liberada: src/u1.py"]` (l.824) | **Sí**: el corazón (`_snapshot(...) == before`) intacto. Reproducido a mano: `u1` escala y el `break` impide que `u2` reserve → **no puede** haber dos líneas. `design.md` §10.1 ya lo dice así |
| `test_run_execution.test_the_agent_only_sees_its_own_unit_and_its_interfaces` (l.647‑664) | `"src/u1.py" not in str(second)` | `"src/u1.py" in str(second)` **y** `interfaces[0].artifact == "src/u1.py"`, con `"unidad u1"`, `"a-u1"`, `"unidad u3"`, `"src/u3.py"` **fuera** | **Sí**: la intención (nada de las otras unidades) se mantiene y se precisa |
| `test_contracts_routes._contract_result` (l.71‑89) | `InterfaceResult(...)` sin `artifact`, con `produces == consumes` | `artifact=artifact` **y** `consumes="u2"` | Constructor del DTO, no aserción. Ahora además es coherente con el dominio |
| `test_run_execution.InMemoryContractRepository` (l.283‑293) | — | implementa `release_reserved_artifacts` | Obligatorio: el ABC no se puede instanciar sin él |

Ninguna aserción perdió su comprobación original ni se sustituyó por un `assert` trivial. En esta
pasada **no se ha tocado ninguna aserción**: los cambios en `test_run_execution.py` son **solo el
docstring** (verificado: el cuerpo del test es idéntico al de la 1.ª pasada).

## Tasks completas

`grep -c "^- \[x\] T" specs/ajustes-ejecucion-real/tasks.md` → **32**; `grep -c "^- \[ \]"` → **0**.
T31 y T32 re-verificadas por mí en esta pasada (suite completa, layout sin cambios, `alembic check`,
`openapi.yaml` idempotente).

## Checkpoints

- C1: [x] `pytest tests/ -q` → `527 passed in 2.59s`, exit 0.
- C2: [x] `./init.sh` → `[OK] Entorno listo`.
- C3: [x] `grep -rn "print(" src/` → ninguno.
- C4: [x] `grep -rn "TODO\|FIXME\|XXX" src/ tests/` → ninguno.
- C5: [x] Sin `*.db`/`*.tmp`/`*.orig`/`*.rej`; los no rastreados son los del arnés.
- C6: [x] `test_layer_dependencies.py::test_domain_does_not_import_outer_layers` en verde.
- C7: [x] Verificado con AST en esta pasada: **cero** imports de `infrastructure` desde ninguna capa `application/`. (Sin test automático: hueco **preexistente** de #1‑#6, fuera del alcance de #7 — el implementer lo deja anotado en `impl §0`.)
- C8: [x] `execution` lee tareas/equipos/agentes por puertos + adaptadores; sin imports cruzados de `application/`/`infrastructure/` de otros módulos.
- C9: [x] `Contract`, `Unit`, `Artifact` `@dataclass`; `InterfaceDeclaration`, `AgentContext`, `ArtifactStatus` `@dataclass(frozen=True)`.
- C10: [x] `InterfaceArtifactNotOwnedError(ValidationError)`, `ValidationError(DomainException)`.
- C11: [x] `InterfaceDraft`/`InterfaceResult` `@dataclass(frozen=True)` con primitivos.
- C12: [x] Los cuatro comandos siguen siendo `async def execute(...) -> ResultType`.
- C13: [x] `SQLAlchemyContractRepository` implementa los 8 métodos del puerto, incluido `release_reserved_artifacts` (l.178‑202).
- C14: [x] Nombres según `conventions.md`.
- C15: [x] No se añaden DTOs nuevos.
- C16: [x] No se añaden handlers de eventos.
- C17: [x] `get_logger(__name__)` en los adaptadores; cero `logging.getLogger`/`structlog` en `execution/`.
- C18: [x] `test_domain_does_not_import_frameworks_or_logging` en verde.
- C19: [x] Los 24 `R<n>` con test real (tabla arriba).
- C20: [x] 32/32 tasks en `[x]`, ninguna en `[ ]`.
- C21: [x] Mapa `R<n> → test` en `progress/impl_ajustes-ejecucion-real.md` §2‑§3 (y la ronda del reviewer en §0).
- C22: [x] Sin modelos ni columnas nuevas: el artefacto viaja en `contracts.interfaces` (JSON) y la línea en `contracts.handoff_log` (JSON). Sin migración nueva.
- C23: [x] `alembic upgrade head` recorre `0001 → 0004` sin errores; `alembic check` → exit 0; `alembic/env.py` l.21 sigue importando los modelos de `execution`.
- C24: [x] `openapi.yaml` regenerado e idempotente (mismo `md5` en dos exportaciones, y el mismo que antes del arreglo); `artifact` opcional en `InterfaceRequest` y requerido en `InterfaceResponse`.

## Notas finales (no bloquean)

1. **El arreglo respeta R20**: `openapi.yaml` conserva el `md5` `c328b70a1834f701acede5489870c81b` de
   la 1.ª pasada, así que registrar el handler **no** alteró el contrato HTTP (ni rutas, ni métodos, ni
   campos). El 500 → 422 solo cambia el código de estado de un error de validación, que era justo lo
   pedido.
2. **`_body()` cambió de forma** (ahora dos unidades, `u1` produce y `u2` consume): es necesario para
   que el cuerpo sea válido para el **dominio real** en los tests nuevos, y los tests existentes que lo
   usan siguen verdes. `test_returns_422_when_a_unit_has_no_artifacts` sigue vaciando
   `body["units"][0]["artifacts"]`, así que conserva su intención.
3. **C7 sin test automático**: hueco preexistente de las features #1‑#6, fuera del alcance declarado de
   la #7 (`design.md` §3). No lo exijo para cerrar esta feature, pero merece un test en `tests/layout/`
   en una feature futura.

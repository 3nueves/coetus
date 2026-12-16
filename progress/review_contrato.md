# Review — feature #4 `contrato` (segunda pasada)

**Veredicto:** APPROVED

> **Qué cambió respecto a la primera pasada.** La primera pasada terminó en
> `CHANGES_REQUESTED` por un único defecto bloqueante: `alembic check` fallaba (exit 255) porque
> `alembic/env.py` no importaba los modelos de `execution`, así que `Base.metadata` no conocía las
> tres tablas nuevas y un `alembic revision --autogenerate` futuro habría generado los
> `DROP TABLE` de `contracts`, `contract_units` y `contract_artifacts`.
>
> Los tres cambios que pedí están aplicados y **verificados por mí**, ejecutando los comandos:
>
> | Cambio pedido | Estado |
> |---|---|
> | 1. `alembic/env.py` importa los modelos de `execution` | [x] `alembic/env.py:21` (una línea, junto a los otros tres) |
> | 2. `alembic/env.py` en la tabla de ficheros de `specs/contrato/design.md` §2 | [x] `specs/contrato/design.md:73` |
> | 3. `R5`: el test asierta el **artefacto**, no solo el tipo | [x] `tests/execution/test_domain/test_contract_creation.py:92-97` → `assert exc_info.value.path == "src/a.py"` |
>
> `alembic check` → **`No new upgrade operations detected.` (exit 0)**, reproducido por mí sobre una
> DB SQLite con la migración aplicada. Sin regresión: `252 passed`, `./init.sh` verde (exit 0),
> `ruff` limpio, `openapi.yaml` idempotente.
>
> No se ha editado `src/` de la feature ni los tests más allá del aserto de `R5`. No se ha hecho
> `git commit`. No me he fiado de `progress/impl_contrato.md`: he abierto los tests, leído el SQL,
> inspeccionado el `metadata` de Alembic y ejecutado todo lo de abajo.

## Comandos ejecutados (salida real, esta pasada)

| Comando | Resultado |
|---|---|
| `DB_URL="sqlite+aiosqlite:////tmp/rev2.db" python3 -m alembic upgrade head` | exit 0; `Running upgrade 0001_arranque -> 0002_contrato` |
| **`DB_URL=… python3 -m alembic check`** | **exit 0** — `No new upgrade operations detected.` |
| `python3 -m pytest tests/ -q` | `252 passed, 1 warning in 0.81s` |
| `./init.sh` | `[OK] Tests Python pasan` → `252 passed`; `[OK] Entorno listo. Puedes empezar a trabajar.` (**exit 0**, 0 `[FAIL]`) |
| `python3 -m ruff check src tests alembic` | `All checks passed!` (exit 0) |
| `DB_URL=… python3 scripts/export_openapi.py` + `diff` contra copia previa | exit 0 y **idéntico** ⇒ idempotente; `git diff --stat openapi.yaml` = `398 insertions(+), 0 deletions(-)` |
| `git diff openapi.yaml \| grep -c "^-[^-]"` | `0` ⇒ ninguna ruta, método ni respuesta existente se ha tocado |
| `find . -newermt "2026-12-15 01:26"` (esta ronda) | solo `alembic/env.py`, `specs/contrato/design.md`, `tests/execution/test_domain/test_contract_creation.py`, `openapi.yaml` (regenerado idéntico) y `progress/impl_contrato.md` |

### El defecto bloqueante, cerrado y reproducido

`alembic/env.py:18-21` importa ahora los **cuatro** módulos (`agents`, `tasks`, `teams`,
`execution`) antes de fijar `target_metadata = Base.metadata`:

```python
from coetus.execution.infrastructure.persistence import models as execution_models  # noqa: F401, E402
```

```
$ DB_URL="sqlite+aiosqlite:////tmp/rev2.db" python3 -m alembic upgrade head && … alembic check
INFO  [alembic.runtime.migration] Running upgrade 0001_arranque -> 0002_contrato, …
INFO  [alembic.runtime.migration] Context impl SQLiteImpl.
No new upgrade operations detected.        # exit 0
```

En la primera pasada ese mismo comando devolvía exit 255 con
`New upgrade operations detected: [remove_table 'contracts', remove_table 'contract_units', remove_table 'contract_artifacts', …]`.
El `DROP TABLE` fantasma ya no es posible y `alembic/env.py` está documentado en el `design.md`,
que era el hueco por el que se coló.

## Trazabilidad requirements ↔ tests

Tests abiertos y leídos; el aserto comprueba lo que dice el `R<n>`.

- R1: [x] `tests/execution/test_presentation/test_contracts_routes.py::TestCreateContractEndpoint::test_creates_the_contract` (201, `contract_id`, `task_id`, `team_id`, `units[0].artifacts[0].path`, `criterion`, `interfaces[0].signature`) + `tests/execution/test_use_cases/test_create_contract.py::TestCreateContract::test_creates_the_contract_from_the_composed_team` (el endpoint no asierta `member_ids`/`depends_on`; este sí)
- R2: [x] `test_create_contract.py::TestCreateContract::test_creates_the_contract_from_the_composed_team` → `result.team_id == "team-1"`, `result.member_ids == ["a1", "a2"]`
- R3: [x] `tests/execution/test_domain/test_contract_creation.py::TestContractCreation::test_rejects_an_agent_outside_the_team` (`UnitAgentNotInTeamError`, subclase de `ValidationError`). **Ver hallazgo 2**: el 422 se comprueba por la vía del handler, no con este error concreto
- R4: [x] `test_contract_creation.py::…::test_builds_a_valid_contract_with_free_artifacts_and_pending_units` + `tests/execution/test_infrastructure/test_contract_repository.py::TestSQLAlchemyContractRepository::test_rejects_a_second_artifact_with_the_same_path` (`UNIQUE (contract_id, path)` → `IntegrityError`)
- R5: [x] **cerrado en esta pasada** — `test_contract_creation.py::…::test_rejects_an_artifact_with_more_than_one_owner` captura la excepción y asierta `exc_info.value.path == "src/a.py"` (el requisito dice «indicando el artefacto con más de un dueño», y ahora se comprueba)
- R6: [x] `tests/execution/test_domain/test_artifact_status.py::TestArtifactStatus::test_accepts_the_three_valid_states` + `test_contract_creation.py::…::test_builds_a_valid_contract_with_free_artifacts_and_pending_units` (`"libre"` / `"pendiente"`)
- R7: [x] `test_create_contract.py::…::test_rejects_an_unknown_task_without_persisting` (`TaskNotFoundError`, `repository.saved == []`) + `test_contracts_routes.py::TestCreateContractEndpoint::test_returns_404_when_the_task_does_not_exist` (404)
- R8: [x] `test_create_contract.py::…::test_rejects_a_task_without_a_composed_team` (`TaskNotComposedError`, `saved == []`). **Ver hallazgo 2** (409 no asertado en HTTP)
- R9: [x] `test_contract_creation.py::…::test_rejects_an_unknown_dependency` y `…::test_rejects_a_self_reference`
- R10: [x] `test_contract_creation.py::…::test_rejects_a_cycle` (`u1 → u2 → u1`) + `tests/execution/test_domain/test_contract_rules.py::TestContractRules::test_rejects_a_cycle`
- R11: [x] `test_contract_creation.py::…::test_rejects_an_interface_to_an_unknown_unit` + `…::test_rejects_an_interface_that_produces_and_consumes_the_same_unit`
- R12: [x] `test_contract_creation.py::…::test_rejects_an_empty_criterion`
- R13: [x] `tests/execution/test_domain/test_contract_registry.py::TestReserveArtifact::test_reserves_an_owned_artifact` + `tests/execution/test_use_cases/test_reserve_artifact.py::TestReserveArtifact::test_reserves_an_artifact_and_publishes_the_event` + `test_contracts_routes.py::TestReserveArtifactEndpoint::test_reserves_an_artifact` (200, `status == "reservado"`)
- R14: [x] `test_contract_registry.py::TestReserveArtifact::test_rejects_an_artifact_owned_by_another_unit` (**aserta que `u1/src/a.py` y `u2/src/b.py` siguen `libre`**) + `test_reserve_artifact.py::…::test_rejects_an_artifact_owned_by_another_unit` (`repo.reserve_artifact` **no** awaited) + endpoint 409
- R15: [x] `test_contract_registry.py::…::test_rejects_reserving_the_same_artifact_twice` + `test_reserve_artifact.py::…::test_rejects_an_artifact_already_reserved` (no escribe) + endpoint 409
- R16: [x] SQL guardado en `contract_repository.py:123-136` (`WHERE … status == FREE_STATUS`, `return result.rowcount == 1`) verificado por `test_contract_repository.py::…::test_reserves_only_while_the_artifact_is_free` (`True` la 1.ª, `False` la 2.ª, la fila queda `reservado`) + `test_reserve_artifact.py::…::test_loses_the_race_when_the_repository_refuses` (409, sin evento)
- R17: [x] `test_contract_registry.py::…::test_assert_can_write_accepts_the_owner_and_rejects_the_rest` (acepta lo propio, `ArtifactNotOwnedError` para lo ajeno, `UnitNotFoundError` para el fantasma, y el estado sigue `libre`). Pureza: `tests/layout/test_layer_dependencies.py` prohíbe `sqlalchemy/fastapi/httpx/structlog/logging/pydantic` y `.infrastructure`/`.application` en `execution/domain/` (grep directo: sin resultados)
- R18: [x] `test_contract_registry.py::TestDeliverUnit::test_delivers_a_reserved_unit` (unidad `entregada`, artefactos `entregado`) + `test_contract_repository.py::…::test_delivers_only_when_every_artifact_is_reserved` (estados tras el `UPDATE`)
- R19: [x] `test_contract_registry.py::…::test_delivers_a_reserved_unit` (`line == "u1 entregada por a1: src/a.py, tests/test_a.py"` y `handoff_log == [line]`) + `test_contract_repository.py::…::test_delivers_only_when_every_artifact_is_reserved` (`found.handoff_log == [line]`) + `test_deliver_unit.py::…::test_delivers_a_reserved_unit_and_publishes_the_event` (la línea que recibe el repo)
- R20: [x] `tests/execution/test_use_cases/test_deliver_unit.py::TestDeliverUnit::test_has_no_messaging_port_between_agents` → `set(vars(use_case)) == {"_contract_repo", "_event_bus"}`. Confirmado por mí: `execution/application/interfaces/` solo tiene `contract_repository.py`, `task_reader.py` y `team_reader.py`; `grep -rni "message|messaging|inbox|mailbox|notify" src/coetus/execution/` → sin resultados
- R21: [x] `test_contract_registry.py::…::test_rejects_delivering_a_unit_without_reserving` (unidad `pendiente`, artefacto `libre`, `handoff_log == []`) + `test_deliver_unit.py::…::test_rejects_delivering_a_unit_without_reserving` (no escribe) + endpoint 422
- R22: [x] `test_contract_registry.py::…::test_rejects_delivering_a_unit_twice` (`len(handoff_log) == 1`) + `test_deliver_unit.py::…::test_rejects_delivering_a_unit_twice` (no escribe) + endpoint 409
- R23: [x] `test_contract_registry.py::…::test_keeps_the_declared_structure_after_transitions` (fotografía ids/títulos/agentes/artefactos/dependencias/criterios/interfaces antes y después) + `tests/layout/test_execution_scope.py::test_creation_is_the_only_writer_of_the_structure` (los comandos son exactamente `create_contract.py`, `deliver_unit.py`, `reserve_artifact.py`) + `test_contracts_routes.py::TestContractsRouterScope::test_only_declares_get_and_post` (`methods <= {"GET","POST"}`). Verificado además por mí: `save()` solo se llama desde `create_contract.py:86` y el repo no tiene ninguna operación que toque unidades ni interfaces
- R24: [x] `TestContractsRouterScope::test_only_declares_get_and_post` + `test_execution_scope.py::test_creation_is_the_only_writer_of_the_structure` (no hay endpoint ni comando que reescriba la estructura; solo transiciones de estado)
- R25: [x] `tests/execution/test_use_cases/test_get_contract.py::TestGetContract` (contrato entero + `ContractNotFoundError`) + `TestGetContractEndpoint` (200 / 404) + `test_contract_repository.py::…::test_saves_and_reconstructs_the_aggregate`
- R26: [x] `tests/execution/test_use_cases/test_list_units.py::TestListUnits` (orden, `total`, `page`/`per_page`, `list_units("c1", 2, 2)`) + `TestListUnitsEndpoint` (`items`/`total`/`page`/`per_page`, 404) + `test_contract_repository.py::…::test_paginates_units` (`ORDER BY position`)
- R27: [x] `test_create_contract.py::TestCreateContract::test_has_no_classifier_dependency` (`inspect.signature` == `[self, task_reader, team_reader, contract_repository, event_bus]`) + `test_execution_scope.py::test_execution_does_not_shell_out_or_call_a_model` (ningún import con `llm`/`classifier`/`openai`/`anthropic`). **Ver hallazgo 4**: es estructural, no una aserción en tiempo de ejecución
- R28: [x] `test_execution_scope.py::test_execution_does_not_import_network_or_processes` (sin `httpx`/`requests`/`aiohttp`/`subprocess`) + `…::test_execution_does_not_shell_out_or_call_a_model` (sin `os.system`/`os.popen`). El criterio es texto en todo el camino: `Unit.criterion: str`, `UnitRequest.criterion: str`, `criterion = sa.Text()` en la migración y `String/Text` en `models.py`; ningún camino lo ejecuta
- R29: [x] `tests/layout/test_http_contract.py::test_the_existing_http_contract_is_frozen` (el conjunto de pares de `agents`/`tasks`/`teams` es exactamente el esperado) + `…::test_the_execution_routes_do_not_collide_with_the_existing_ones` (`execution` no pisa ninguna). Verificado por mí contra `coetus.main.app.routes` y `git diff --stat openapi.yaml` (398 adiciones, **0 borrados**)
- R30: [x] `tests/execution/test_domain/test_contract_rules.py::TestContractRulesPurity` (`inspect.iscoroutinefunction` es `False` y el módulo no importa `sqlalchemy`/`httpx`/`structlog`/`logging`) + `tests/layout/test_layer_dependencies.py` (`MODULES` incluye `execution`; prohíbe capas externas y frameworks/logging en `domain/`)
- R31: [x] `test_reserve_artifact.py::…::test_reserves_an_artifact_and_publishes_the_event` (`ArtifactReserved` una vez, `aggregate_id == "c1"`, `payload == {"unit_id","path"}`) + `test_deliver_unit.py::…::test_delivers_a_reserved_unit_and_publishes_the_event` (`UnitDelivered`, `payload["paths"]`, `payload["handoff_line"]`), ambos por el puerto `EventBus`
- R32: [x] `tests/conftest.py:17` fuerza `DB_URL="sqlite+aiosqlite:///:memory:"` y `db_session` usa SQLite in-memory; los casos de uso usan `AsyncMock`/fakes; los endpoints usan `httpx.ASGITransport` (en proceso). La suite completa tarda 0.81 s y los 78 tests de la feature no abren socket

**Ningún `R1`…`R32` queda sin test.**

## Tasks completas

`grep -c "^- \[x\] T" specs/contrato/tasks.md` → **39**; `grep -c "^- \[ \] T"` → **0**. Ninguna
queda pendiente y el trabajo existe fichero a fichero (T1–T11 dominio, T12–T18 aplicación,
T19–T23 infraestructura/migración/wiring, T24 presentación, T25 conftest, T26–T38 tests,
T39 verificación + mapa en `progress/impl_contrato.md`).

**T36 lleva desviación documentada** (correctamente, en `progress/impl_contrato.md`): el test
congela **6** pares `(método, ruta)` —incluye `("POST", "/api/v1/agents")`— mientras `tasks.md`
enuncia 5. Verificado por mí contra `app.routes`: `POST /api/v1/agents` **existe** (feature #1) y
`R29` pide congelar «el contrato HTTP existente»; congelar 5 de 6 no congelaría nada. La desviación
es una mejora y está justificada, no un incumplimiento silencioso.

## Checkpoints

- C1: [x] — `pytest tests/ -q` → `252 passed`, 0 fallos
- C2: [x] — `./init.sh` → `[OK] Entorno listo` (exit 0)
- C3: [x] — sin `print()` en `src/coetus/execution`, `alembic/versions/0002_contrato.py` ni los tests de la feature
- C4: [x] — sin `TODO`/`FIXME`/`XXX`
- C5: [x] — sin `.db`/`.sqlite`/`.tmp`/`.bak` en el repo; mis DB de verificación las creé en `/tmp`
- C6: [x] — `grep -rn "infrastructure|\.application" src/coetus/execution/domain/` → sin resultados
- C7: [x] — `grep -rn "infrastructure" src/coetus/execution/application/` → sin resultados (solo puertos ABC)
- C8: [x] — `execution` habla con `tasks`/`teams` por `TaskReader`/`TeamReader` + `TaskReadAdapter`/`TeamReadAdapter`; ningún import de `application/` ni `infrastructure/` ajenos
- C9: [x] — `Contract`/`Unit` `@dataclass`; `Artifact`, `ArtifactStatus`, `UnitStatus`, `InterfaceDeclaration` `frozen=True`
- C10: [x] — las 17 excepciones heredan de `EntityNotFoundError`/`ValidationError`/`InvalidStateError`/`DomainException`, todas del shared kernel (y se reutiliza `TaskNotFoundError` de `tasks`)
- C11: [x] — DTOs `frozen=True`. `created_at: datetime` no es primitivo, pero es **idéntico** a `AgentResult.created_at` / `TaskResult.created_at` (convención ya establecida). **Ver hallazgo 5** sobre el sufijo
- C12: [x] — `CreateContract`/`ReserveArtifact`/`DeliverUnit` son `async def execute(...) -> *Result`; `GetContract`/`ListUnits` son de solo lectura y **no** reciben ni publican `EventBus`
- C13: [x] — `SQLAlchemyContractRepository(ContractRepository)`
- C14: [x] — `CreateContract`/`ReserveArtifact`/`DeliverUnit` (imperativo), `GetContract`/`ListUnits` (interrogativo), `SQLAlchemyContractRepository`, `TaskReadAdapter`/`TeamReadAdapter`
- C15: [ ] — **único checkpoint no cumplido en la letra, y no bloquea.** Ver hallazgo 5
- C16: [x] — N/A: no se añade ningún handler de eventos
- C17: [x] — `exception_handlers.py:29` usa `get_logger(__name__)` de `shared.infrastructure.logger`; cero `logging.getLogger`/`structlog.get_logger` en `execution/`
- C18: [x] — `grep -rn "structlog|import logging" src/coetus/execution/` → sin resultados (ni en `domain/` ni en `application/`)
- C19: [x] — R1…R32 con al menos un test concreto (ver arriba)
- C20: [x] — 39/39 tasks en `[x]`
- C21: [x] — mapa `R<n> → test` en `progress/impl_contrato.md`; comprobados los node-ids y leídos los asertos
- C22: [x] — `alembic/versions/0002_contrato.py` existe, `down_revision = "0001_arranque"`, crea las tres tablas con índices y los dos `UNIQUE`, y `downgrade` las elimina en orden inverso. Coincide con `models.py`
- C23: [x] — `alembic upgrade head` exit 0 **y `alembic check` → `No new upgrade operations detected.` (exit 0)**, con `alembic/env.py` importando los modelos de los cuatro módulos
- C24: [x] — `openapi.yaml` actualizado: regenerarlo con `scripts/export_openapi.py` lo deja **byte a byte idéntico** y el diff contra `HEAD` son **398 adiciones y 0 borrados** (solo los 5 pares nuevos de `/api/v1/contracts*`, ninguna ruta existente tocada). **Ver hallazgo 1** sobre `git status --short openapi.yaml`

## Cambios requeridos

Ninguno. El defecto bloqueante de la primera pasada está cerrado y verificado por mí.

## Hallazgos (no bloquean)

1. **`git status --short openapi.yaml` no está vacío (` M openapi.yaml`)**, pero por la razón
   correcta: esta feature **sí** añade endpoints, así que `openapi.yaml` debe cambiar (C24). Lo
   comprobado es lo que importa: regenerar con `scripts/export_openapi.py` es idempotente
   (idéntico antes/después) y el diff son 398 adiciones **sin una sola modificación ni borrado**
   en las rutas existentes. Nota de entorno: el script necesita `DB_URL` (con el `DB_URL` por
   defecto pide `asyncpg`, que no está instalado aquí); con `DB_URL=sqlite+aiosqlite:///…` funciona.
2. **El 422/409 de los errores de creación solo se comprueba de forma indirecta.** Los tests de
   presentación asertan 422 con `UnitNotReservedError` y 422 de schema, y 409 con los errores de
   reserva/entrega, pero **ninguno** manda `UnitAgentNotInTeamError`, `DuplicateArtifactOwnerError`,
   `UnknownDependencyError`, `CyclicDependencyError`, `UnknownInterfaceUnitError`, `EmptyCriterionError`
   ni `TaskNotComposedError` por HTTP. El mapeo es correcto por construcción
   (`exception_handlers.py` registra cada subclase en su grupo y `TaskNotComposedError` está en
   `CONFLICT_EXCEPTIONS`), y el dominio sí está cubierto. Cerrarlo sería un test por grupo.
3. **`R5` cerrado.** Era el hallazgo 3 de la primera pasada y está resuelto:
   `test_rejects_an_artifact_with_more_than_one_owner` asierta ahora `exc_info.value.path == "src/a.py"`.
4. **R27 se verifica estructuralmente, no en ejecución.** `test_has_no_classifier_dependency`
   inspecciona la firma del constructor y `test_execution_does_not_shell_out_or_call_a_model`
   inspecciona imports; no hay una aserción de que «al crear/consultar no salga ninguna petición».
   Con `httpx`/`subprocess` prohibidos en el módulo entero y el dominio sin IO, el riesgo real es
   bajo, pero es un proxy, no una prueba del camino.
5. **C15: el sufijo de los DTOs nuevos no sigue `docs/conventions.md`.** `docs/conventions.md:57`
   pide `PascalCase + DTO` para los DTOs **nuevos** (y `+ ListDTO` para los de lista), y
   `CHECKPOINTS.md:29` lo repite. Los de esta feature se llaman `*Result` / `*ListResult` (patrón
   «existente») y `UnitDraft` / `InterfaceDraft`. No es arbitrario: `specs/contrato/design.md`
   §4.2 los bautiza así y `docs/conventions.md:267` documenta `TaskResult`/`TeamResult` como los
   nombres de referencia, así que el módulo es consistente con el resto del repositorio. La
   contradicción es entre `conventions.md` y el `design.md` aprobado, no un defecto de la
   implementación, y por eso **no bloquea** (las reglas duras de rechazo son tests rojos,
   `./init.sh` rojo, algún `R<n>` sin test o tasks en `[ ]`; ninguna se da). Queda para el leader:
   renombrar (`ContractDTO`, `UnitDTO`, `ArtifactDTO`, `InterfaceDTO`, `UnitListDTO`, `UnitDraftDTO`)
   o corregir la convención.
6. **`docs/architecture.md` y `docs/tech_stack.md` están modificados y no son de esta feature.**
   El diff de `docs/architecture.md` es la sección «Vocabulario de dominio compartido» de la
   feature #3 (`afinidad`). Aparece en `git status` fuera del alcance de la #4; ya lo reportaron
   las reviews de la #2/#3. Sin efecto en esta feature (el `domain/` de `execution` no importa el
   `domain/` de otro módulo: solo `shared.domain`).
7. **`ReserveArtifact` muta el agregado en memoria antes de escribir** (`contract.reserve_artifact`
   en `reserve_artifact.py:26` y luego el `UPDATE` guardado). Es el orden que fija `design.md` §4.3
   y el agregado se carga por petición y no se persiste si el `UPDATE` falla, así que no hay estado
   a medias; lo anoto solo porque el objeto `contract` queda modificado aunque la operación se
   rechace con 409.

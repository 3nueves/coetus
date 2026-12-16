# Review — feature #9 `contrato-asistido`

**Veredicto:** APPROVED

> Revisión independiente contra `specs/contrato-asistido/{requirements,design,tasks}.md`,
> `docs/*`, `CHECKPOINTS.md` y `progress/impl_contrato-asistido.md`. Todo lo de abajo se ha
> **reproducido a mano**, no copiado del informe del implementer.

## Verificación ejecutada (item 11 y 12)

| Comando | Resultado |
|---|---|
| `./init.sh` | Verde, `609 passed` (exit 0) |
| `pytest tests/ -v` (venv) | `609 passed in 2.66s` — los 536 previos + 73 nuevos |
| `ruff check src tests alembic` | `All checks passed!` |
| `alembic check` | `No new upgrade operations detected.` (exit 0) |
| `alembic upgrade head` | exit 0 (sin migración nueva) |
| `python scripts/export_openapi.py` ×2 | Idempotente: `openapi.yaml` byte a byte igual en las dos corridas y respecto al commiteado |
| `git diff openapi.yaml` | 143 inserciones / **0 borrados**; aparecen `/api/v1/contracts/draft`, `DraftContractRequest`, `DraftUnitResponse`, `ProblemResponse`, `ContractDraftResponse` |

**Ningún test sale a la red.** Los únicos `httpx.AsyncClient` de la suite son con
`ASGITransport` (in-process) o con `httpx.MockTransport` (`tests/execution/test_infrastructure/
test_llm_contract_drafter.py:104`, `test_llm_agent_runner.py`, los cuatro del clasificador,
`test_run_execution.py:1406,1431`). Ningún test lanza procesos; el único que ejecuta comandos
es el `ShellCriterionVerifier` que ya existía.

## Reproducción del corazón de la feature (items 1, 2, 3, 4, 5)

Script ad-hoc contra la app real con SQLite y datos sembrados (tarea `t1` + equipo `team-1` +
catálogo `a1`/`a2`), overrides solo del redactor:

- **Caso artefacto con dos dueños + ciclo** → `POST /api/v1/contracts/draft` devuelve **`200`**
  con `valid: false` y **dos** problemas, cada uno con la forma `{rule, unit_id, artifact, detail}`:
  `duplicate_artifact_owner` (`artifact: "src/shared.py"`, detalle «el artefacto src/shared.py tiene
  más de un dueño») y `cyclic_dependency` (`unit_id: "u2"`, detalle «las dependencias forman un ciclo
  en la unidad u2»). No hay error opaco.
- **Tres unidades malas distintas** (sin artefactos / agente ajeno / dependencia desconocida) →
  `200` con los **tres** problemas en orden (`unit_without_artifacts`, `agent_not_in_team`,
  `unknown_dependency`): **R27** confirmado (todos, no solo el primero).
- **R3/R35 (no persiste):** tras dos borradores, `SELECT count(*)` sobre `contracts` y
  `contract_units` = **0**. El caso de uso no tiene repositorio ni bus en el constructor.
- **R32 (cierre del círculo):** un borrador **válido** se postea tal cual (descontando
  `team_id`, `member_ids`, `valid`, `problems`; quedan `task_id`, `units`, `interfaces`) a
  `POST /api/v1/contracts` **con el endpoint y el `CreateContract` reales contra la BD** → **`201`**
  y aparece **1** contrato persistido.
- **R29 (delegación real):** `contract_draft.py:122,137,152` llama a
  `contract_rules.assert_unique_artifact_owners` / `assert_known_dependencies` /
  `assert_acyclic_dependencies` (importa el **módulo** `contract_rules`, no los nombres, para que
  el espía lo observe). El espía `test_the_collector_delegates_to_the_existing_contract_rules`
  (`test_contract_draft_rules.py:320`) verifica que se llaman las tres y que un borrador válido
  sigue dando cero problemas. **No hay reglas reimplementadas.**
- **R8:** una sola petición (`test_makes_exactly_one_request`) y una sola llamada al puerto
  (`test_makes_exactly_one_call_to_the_drafter`). El adaptador `llm_contract_drafter.py` es el
  **único fichero nuevo con red** (`tests/layout/test_execution_scope.py:92`).
- **R14:** `headers = {"Authorization": ...} if self._api_key else {}` (`llm_contract_drafter.py:174`);
  test `test_sends_the_header_only_when_there_is_an_api_key`.
- **R13:** `first_json_value` (importado de `coetus.shared.infrastructure.llm_json`) acepta con/sin
  vallas, con basura detrás y el `]}` real medido (`test_a_json_with_extra_closing_brackets_is_parsed`,
  `MEASURED_EXTRA_DATA_ERROR`).
- **R12:** un fallo del modelo → `502` con `detail` no vacío y **sin** el crudo del modelo
  (`test_returns_502_when_the_model_is_unavailable`, `llm_contract_drafter.py:183-185` con
  `error_message`).

## Arquitectura (item 6)

- Dominio puro: `domain/services/contract_draft.py` importa **solo** dominio; `ContractProblem`
  es `@dataclass(frozen=True)` de primitivos. `test_the_module_does_not_import_frameworks_or_logging`
  y `tests/layout/test_layer_dependencies.py` (sin cambios) lo fijan.
- Aplicación sin `httpx` ni `subprocess`; `DraftContract` no importa `infrastructure`.
- `first_json_value` / `error_message` **importados** de `coetus.shared.infrastructure.llm_json`
  (`llm_contract_drafter.py:11`); no hay ninguna redefinición (`grep` sobre `src/` solo encuentra
  las definiciones en `llm_json.py`).
- Único cambio de layout: `tests/layout/test_execution_scope.py` (T20, §10.1). `git diff` son
  exactamente el renombrado y la lista esperada `["llm_agent_runner.py", "llm_contract_drafter.py"]`.

## Sin regresión (item 7)

`git status` no marca `tests/layout/test_http_contract.py`, `tests/layout/test_layer_dependencies.py`
ni `tests/execution/test_presentation/test_contracts_routes.py`: pasan **sin cambios** (incluidos
en los 609). `openapi.yaml` no borra ni modifica ninguna entrada existente. El router sigue
declarando solo `GET`/`POST` y la ruta `/draft` va antes de las parametrizadas.

## Trazabilidad requirements ↔ tests

- R1: [x] `test_returns_200_with_the_draft`; `test_returns_the_draft_of_the_task_with_its_team`
- R2: [x] `test_the_units_have_the_shape_of_the_contract_body`; `test_the_draft_carries_the_units_and_the_interfaces_of_the_model`
- R3: [x] `test_does_not_persist_the_draft` (no depende de `get_contract_repository`); `test_does_not_receive_a_contract_repository_nor_an_event_bus`; **+ repro real: 0 contratos en BD**
- R4: [x] `test_carries_the_hints_only_when_there_are_any`; `test_passes_the_human_hints`; `test_passes_the_hints_of_the_human`
- R5: [x] `test_returns_404_when_the_task_does_not_exist`; `test_rejects_an_unknown_task_without_calling_the_model` (`drafter.contexts == []`)
- R6: [x] `test_returns_409_when_the_task_has_no_team`; `test_rejects_a_task_without_a_composed_team_without_calling_the_model`
- R7: [x] `test_returns_the_team_of_the_task`; `test_returns_the_draft_of_the_task_with_its_team`
- R8: [x] `test_makes_exactly_one_request`; `test_makes_exactly_one_call_to_the_drafter`
- R9: [x] `test_json_schema_sends_the_draft_schema`; `test_json_object_sends_the_plain_format`; `test_text_and_none_do_not_send_the_field`
- R10: [x] `test_an_unknown_format_fails_when_building_the_adapter`
- R11: [x] `test_the_request_carries_the_task_the_team_and_the_rules`; `test_the_request_does_not_carry_anything_else`; `test_passes_the_task_and_the_profiles_of_the_team`; `test_omits_a_member_that_is_not_in_the_catalogue`
- R12: [x] `test_returns_502_when_the_model_is_unavailable`; `test_a_broken_response_is_reported`; `test_a_network_error_is_reported`; `test_a_timeout_without_a_message_reports_its_type`
- R13: [x] `test_parses_the_json_with_and_without_fences` (4 modos); `test_a_json_with_extra_closing_brackets_is_parsed`
- R14: [x] `test_sends_the_header_only_when_there_is_an_api_key`
- R15: [x] `test_reports_an_empty_draft`
- R16: [x] `test_reports_a_repeated_unit_id`
- R17: [x] `test_reports_a_unit_without_a_title_or_a_criterion`
- R18: [x] `test_reports_a_unit_without_artifacts`
- R19: [x] `test_reports_an_artifact_with_two_owners` (regla + artefacto + detalle). *Nota:* `unit_id` va vacío por diseño (§4.2: `DuplicateArtifactOwnerError` solo lleva la ruta; con dos dueños no hay «una» unidad). Documentado en `progress/impl_contrato-asistido.md`.
- R20: [x] `test_reports_a_unit_assigned_to_an_agent_outside_the_team`
- R21: [x] `test_reports_an_unknown_dependency`; `test_reports_a_self_dependency`
- R22: [x] `test_reports_a_cycle`
- R23: [x] `test_reports_an_interface_to_an_unknown_unit`
- R24: [x] `test_reports_an_interface_artifact_of_another_unit`
- R25: [x] `test_reports_an_interface_the_value_object_rejects` (problema, no excepción)
- R26: [x] `test_reports_an_artifact_with_an_empty_path`
- R27: [x] `test_returns_every_broken_rule_not_only_the_first` (3 reglas → 3 problemas); `test_returns_every_broken_rule`
- R28: [x] `test_the_collector_is_not_a_coroutine`; `test_the_module_does_not_import_frameworks_or_logging`; `test_layer_dependencies.py`
- R29: [x] `test_the_collector_delegates_to_the_existing_contract_rules` (espía sobre las tres funciones)
- R30: [x] `test_returns_no_problems_for_a_valid_draft`; `test_the_draft_is_valid_when_no_rule_is_broken`; `test_returns_valid_true_without_problems`
- R31: [x] `test_marks_a_draft_with_problems`; `test_returns_200_with_the_problems_when_the_draft_is_invalid`
- R32: [x] `test_the_draft_can_be_posted_to_the_contract_endpoint` (`CreateContract` real → 201); **+ repro end-to-end con BD**
- R33: [x] `test_the_problems_are_empty_if_and_only_if_the_contract_can_be_built` (tabla de 11 borradores)
- R34: [x] `test_the_router_still_only_declares_get_and_post`; `test_http_contract.py` sin cambios; `git diff openapi.yaml` 0 borrados
- R35: [x] `test_does_not_receive_a_contract_repository_nor_an_event_bus` (vive en `queries/`); `test_creation_is_the_only_writer_of_the_structure` (4 comandos)
- R36: [x] `test_only_the_model_adapters_use_the_network`; `test_execution_domain_and_application_do_not_import_network_or_processes`
- R37: [x] `test_llm_contract_drafter.py` (18 con `MockTransport`) + `test_draft_contract.py` (14 con fakes)

Todos los `NO DEBE` están fijados por aserto: R3 (firma sin repositorio/bus + 0 filas en BD),
R5/R6 (`drafter.contexts == []`), R11 (conjuntos exactos de claves), R14 (cabecera ausente sin clave),
R34 (rutas congeladas + 0 borrados en OpenAPI), R35 (4 comandos).

## Tasks completas

- T1…T24: [x] (las 24 en `[x]`; `grep -c "\- \[ \]"` = 0). Los nombres de test que pide `tasks.md`
  existen y verifican de verdad lo que afirman.

## Checkpoints

- C1: [x] `pytest tests/` → 609 passed
- C2: [x] `./init.sh` verde
- C3: [x] sin `print()` en los ficheros nuevos
- C4: [x] sin TODOs
- C5: [x] sin ficheros temporales
- C6: [x] dominio sin `infrastructure`/`application`
- C7: [x] aplicación sin `infrastructure`
- C8: [x] puertos + adaptadores (`ContractDrafter` / `LlmContractDrafter`)
- C9: [x] `ContractProblem` `@dataclass(frozen=True)`
- C10: [x] `ContractDraftUnavailableError(UseCaseException)` (capa aplicación)
- C11: [x] DTOs `@dataclass(frozen=True)` con primitivos
- C12: [x] `execute` async; la query no publica eventos
- C13: [x] sin repositorios nuevos
- C14: [x] adaptador `LlmContractDrafter`, puerto `ContractDrafter`, query `DraftContract` (nombres del diseño aprobado)
- C15: [x] DTOs con el patrón del módulo (`ContractDraftResult`/`ProblemResult` como `Result`; `ContractDraft`/`ContractDraftContext` como los existentes `UnitDraft`/`AgentContext`)
- C16: [x] sin handlers nuevos
- C17: [x] `get_logger(__name__)` en el adaptador
- C18: [x] sin `structlog`/`logging` en `domain/` ni `application/`
- C19: [x] los 37 `R<n>` con test
- C20: [x] 24/24 tasks `[x]`
- C21: [x] mapa `R<n> → test` en `progress/impl_contrato-asistido.md`
- C22: [x] N/A — no se añaden modelos ni columnas
- C23: [x] `alembic upgrade head` exit 0; `alembic/env.py:21` sigue importando los modelos de `execution`
- C24: [x] `openapi.yaml` regenerado e idempotente, con el endpoint nuevo

## Cambios requeridos (si aplica)

Ninguno bloqueante.

Observaciones menores (no bloquean, coherentes con el diseño aprobado y el código existente):

1. R19 devuelve `unit_id` vacío en `duplicate_artifact_owner`; `requirements.md` dice «esa unidad»,
   pero con dos dueños la excepción `DuplicateArtifactOwnerError` solo lleva la ruta y `design.md`
   §4.2 fija este comportamiento (documentado en el informe del implementer).
2. `DraftContract` no es un «verbo interrogativo» como pide `conventions.md` para las queries; es el
   nombre fijado por `design.md` §5.4 y la operación (proponer) encaja mejor con un verbo.

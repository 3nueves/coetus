# Implementación — Feature #9 `contrato-asistido`

> Módulo `execution/`: se **añade** la capacidad de que el modelo proponga el borrador del
> contrato y el humano lo valide. El contrato HTTP existente **no cambia**; el endpoint del
> borrador se añade. Sin migración Alembic (el borrador no se persiste).
>
> Las 24 tasks de `specs/contrato-asistido/tasks.md` están marcadas `[x]`.
>
> Verificación: `./init.sh` en verde (**609 tests**: los 536 previos intactos + 73 nuevos),
> `ruff check src tests alembic` limpio, `alembic check` → `No new upgrade operations detected.`
> (exit 0), `openapi.yaml` regenerado (143 líneas **añadidas**, 0 borradas).

## Ficheros

| Fichero | Acción |
|---|---|
| `src/coetus/execution/domain/value_objects/contract_problem.py` | creado — `ContractProblem` + las 12 constantes `RULE_*` |
| `src/coetus/execution/domain/services/contract_draft.py` | creado — `collect_contract_problems` (pura) |
| `src/coetus/execution/application/dtos/contract_draft_context.py` | creado — `DraftProfile`, `DraftMember`, `ContractDraftContext` |
| `src/coetus/execution/application/dtos/contract_draft.py` | creado — `ContractDraft` |
| `src/coetus/execution/application/dtos/contract_draft_result.py` | creado — `ProblemResult`, `ContractDraftResult` (con `valid`) |
| `src/coetus/execution/application/interfaces/contract_drafter.py` | creado — puerto `ContractDrafter` |
| `src/coetus/execution/application/queries/draft_contract.py` | creado — query `DraftContract` |
| `src/coetus/execution/application/exceptions.py` | modificado — `ContractDraftUnavailableError` |
| `src/coetus/execution/infrastructure/adapters/llm_contract_drafter.py` | creado — adaptador `LlmContractDrafter` |
| `src/coetus/execution/infrastructure/presentation/schemas.py` | modificado — `DraftContractRequest`, `DraftUnitResponse`, `ProblemResponse`, `ContractDraftResponse` |
| `src/coetus/execution/infrastructure/presentation/routes.py` | modificado — `POST /api/v1/contracts/draft` (`200`) |
| `src/coetus/execution/infrastructure/presentation/deps.py` | modificado — `get_draft_contract` |
| `src/coetus/execution/infrastructure/presentation/exception_handlers.py` | modificado — grupo `502` |
| `src/coetus/main.py` | modificado — singleton `app.state.contract_drafter` |
| `tests/execution/test_domain/test_contract_draft_rules.py` | creado — 28 tests |
| `tests/execution/test_use_cases/test_draft_contract.py` | creado — 14 tests |
| `tests/execution/test_infrastructure/test_llm_contract_drafter.py` | creado — 18 tests |
| `tests/execution/test_presentation/test_contracts_draft_routes.py` | creado — 13 tests |
| `tests/layout/test_execution_scope.py` | modificado — **una** aserción + el nombre del test (§10.1) |
| `openapi.yaml` | regenerado |

No se toca `agents/`, `tasks/`, `teams/`, `shared/`, `config/settings.py`, `alembic/`, `docs/`,
`tests/layout/test_http_contract.py`, `tests/layout/test_layer_dependencies.py` ni
`tests/execution/test_presentation/test_contracts_routes.py`.

## Trazabilidad `R<n>` → test

Los ficheros se citan por su nombre; la ruta completa es `tests/execution/<capa>/`.

| R | Test(s) |
|---|---|
| R1 | `test_presentation/test_contracts_draft_routes.py::TestDraftContractEndpoint::test_returns_200_with_the_draft`; `test_use_cases/test_draft_contract.py::TestDraftContract::test_returns_the_draft_of_the_task_with_its_team` |
| R2 | `test_contracts_draft_routes.py::TestDraftContractEndpoint::test_the_units_have_the_shape_of_the_contract_body`; `test_draft_contract.py::TestDraftContract::test_the_draft_carries_the_units_and_the_interfaces_of_the_model` |
| R3 | `test_contracts_draft_routes.py::TestDraftContractEndpointNoPersistence::test_does_not_persist_the_draft` (la ruta del borrador no depende de `get_contract_repository`); `test_draft_contract.py::TestDraftContract::test_does_not_receive_a_contract_repository_nor_an_event_bus` (firma del constructor + la query no llama a `save`/`publish`); T21: `alembic check` exit 0 |
| R4 | `test_infrastructure/test_llm_contract_drafter.py::TestLlmContractDrafterCall::test_carries_the_hints_only_when_there_are_any`; `test_draft_contract.py::TestDraftContract::test_passes_the_human_hints`; `test_contracts_draft_routes.py::TestDraftContractEndpoint::test_passes_the_hints_of_the_human` |
| R5 | `test_contracts_draft_routes.py::TestDraftContractEndpointErrors::test_returns_404_when_the_task_does_not_exist`; `test_draft_contract.py::TestDraftContract::test_rejects_an_unknown_task_without_calling_the_model` (el fake del redactor queda sin llamadas) |
| R6 | `test_contracts_draft_routes.py::TestDraftContractEndpointErrors::test_returns_409_when_the_task_has_no_team`; `test_draft_contract.py::TestDraftContract::test_rejects_a_task_without_a_composed_team_without_calling_the_model` |
| R7 | `test_contracts_draft_routes.py::TestDraftContractEndpoint::test_returns_the_team_of_the_task`; `test_draft_contract.py::TestDraftContract::test_returns_the_draft_of_the_task_with_its_team` |
| R8 | `test_llm_contract_drafter.py::TestLlmContractDrafterCall::test_makes_exactly_one_request`; `test_draft_contract.py::TestDraftContract::test_makes_exactly_one_call_to_the_drafter`; `test_draft_contract.py::TestDraftContract::test_does_not_receive_a_contract_repository_nor_an_event_bus` (el puerto `ContractDrafter` es la única vía al modelo) |
| R9 | `test_llm_contract_drafter.py::TestLlmContractDrafterResponseFormat::test_json_schema_sends_the_draft_schema`; `...::test_json_object_sends_the_plain_format`; `...::test_text_and_none_do_not_send_the_field` |
| R10 | `test_llm_contract_drafter.py::TestLlmContractDrafterResponseFormat::test_an_unknown_format_fails_when_building_the_adapter` (el mensaje lista los admitidos) |
| R11 | `test_llm_contract_drafter.py::TestLlmContractDrafterCall::test_the_request_carries_the_task_the_team_and_the_rules`; `...::test_the_request_does_not_carry_anything_else`; `test_draft_contract.py::TestDraftContract::test_passes_the_task_and_the_profiles_of_the_team`; `...::test_omits_a_member_that_is_not_in_the_catalogue` (§2.6: al contexto solo van los perfiles del catálogo, el equipo entero va en `member_ids`) |
| R12 | `test_contracts_draft_routes.py::TestDraftContractEndpointErrors::test_returns_502_when_the_model_is_unavailable` (y el crudo del modelo no se filtra); `test_llm_contract_drafter.py::TestLlmContractDrafterParsing::test_a_broken_response_is_reported`; `...::test_a_network_error_is_reported`; `...::test_a_timeout_without_a_message_reports_its_type` |
| R13 | `test_llm_contract_drafter.py::TestLlmContractDrafterParsing::test_parses_the_json_with_and_without_fences` (los cuatro modos); `...::test_a_json_with_extra_closing_brackets_is_parsed` |
| R14 | `test_llm_contract_drafter.py::TestLlmContractDrafterAuthorization::test_sends_the_header_only_when_there_is_an_api_key` |
| R15 | `test_domain/test_contract_draft_rules.py::TestContractDraftProblems::test_reports_an_empty_draft` |
| R16 | `test_contract_draft_rules.py::TestContractDraftProblems::test_reports_a_repeated_unit_id` |
| R17 | `test_contract_draft_rules.py::TestContractDraftProblems::test_reports_a_unit_without_a_title_or_a_criterion` |
| R18 | `test_contract_draft_rules.py::TestContractDraftProblems::test_reports_a_unit_without_artifacts` |
| R19 | `test_contract_draft_rules.py::TestContractDraftProblems::test_reports_an_artifact_with_two_owners` (regla + artefacto + detalle; ver *Nota R19*) |
| R20 | `test_contract_draft_rules.py::TestContractDraftProblems::test_reports_a_unit_assigned_to_an_agent_outside_the_team` (el problema lleva la unidad y el id del agente en el detalle) |
| R21 | `test_contract_draft_rules.py::TestContractDraftProblems::test_reports_an_unknown_dependency`; `...::test_reports_a_self_dependency` |
| R22 | `test_contract_draft_rules.py::TestContractDraftProblems::test_reports_a_cycle` |
| R23 | `test_contract_draft_rules.py::TestContractDraftProblems::test_reports_an_interface_to_an_unknown_unit` |
| R24 | `test_contract_draft_rules.py::TestContractDraftProblems::test_reports_an_interface_artifact_of_another_unit` (unidad + artefacto) |
| R25 | `test_draft_contract.py::TestDraftContract::test_reports_an_interface_the_value_object_rejects` (problema `invalid_interface` con el mensaje del VO, sin excepción) |
| R26 | `test_draft_contract.py::TestDraftContract::test_reports_an_artifact_with_an_empty_path` (problema `empty_artifact` con el mensaje del VO, sin excepción) |
| R27 | `test_contract_draft_rules.py::TestContractDraftProblems::test_returns_every_broken_rule_not_only_the_first` (3 reglas rotas → 3 problemas); `test_draft_contract.py::TestDraftContract::test_returns_every_broken_rule` |
| R28 | `test_contract_draft_rules.py::TestContractDraftRulesPurity::test_the_collector_is_not_a_coroutine`; `...::test_the_module_does_not_import_frameworks_or_logging`; `tests/layout/test_layer_dependencies.py` (sin cambios: el dominio de `execution` sigue sin frameworks, logging ni capas externas) |
| R29 | `test_contract_draft_rules.py::TestContractDraftRulesPurity::test_the_collector_delegates_to_the_existing_contract_rules` (espía sobre `contract_rules.assert_unique_artifact_owners` / `assert_known_dependencies` / `assert_acyclic_dependencies`, y el borrador válido sigue dando cero problemas) |
| R30 | `test_contract_draft_rules.py::TestContractDraftProblems::test_returns_no_problems_for_a_valid_draft`; `test_draft_contract.py::TestDraftContract::test_the_draft_is_valid_when_no_rule_is_broken`; `test_contracts_draft_routes.py::TestDraftContractEndpoint::test_returns_valid_true_without_problems` |
| R31 | `test_draft_contract.py::TestDraftContract::test_marks_a_draft_with_problems`; `test_contracts_draft_routes.py::TestDraftContractEndpoint::test_returns_200_with_the_problems_when_the_draft_is_invalid` (200 con `valid: false` y la lista) |
| R32 | `test_contracts_draft_routes.py::TestTheDraftCanBeCreatedAsAContract::test_the_draft_can_be_posted_to_the_contract_endpoint` (el borrador del endpoint, descontando `team_id`, `member_ids`, `valid` y `problems`, se postea al `POST /api/v1/contracts` real con lectores y repositorio falsos → `201`) |
| R33 | `test_contract_draft_rules.py::TestContractDraftEquivalence::test_the_problems_are_empty_if_and_only_if_the_contract_can_be_built` (tabla de 11 borradores contra `Contract(...)` y «toda unidad declara al menos un artefacto») |
| R34 | `test_contracts_draft_routes.py::TestContractsDraftRouterScope::test_the_router_still_only_declares_get_and_post`; `tests/layout/test_http_contract.py` **sin cambios**; `tests/execution/test_presentation/test_contracts_routes.py` **sin cambios**; `git diff openapi.yaml` = 143 inserciones / 0 borrados |
| R35 | `test_draft_contract.py::TestDraftContract::test_does_not_receive_a_contract_repository_nor_an_event_bus` (`DraftContract` vive en `application/queries/`); `tests/layout/test_execution_scope.py::test_creation_is_the_only_writer_of_the_structure` (los comandos siguen siendo **cuatro**, sin cambios) |
| R36 | `tests/layout/test_execution_scope.py::test_only_the_model_adapters_use_the_network` (aserción actualizada, §10.1); `...::test_execution_domain_and_application_do_not_import_network_or_processes` |
| R37 | `test_infrastructure/test_llm_contract_drafter.py` (18 tests con `httpx.MockTransport`, sin red) y `test_use_cases/test_draft_contract.py` (14 tests con fakes del puerto `ContractDrafter`); la suite entera corre sin red y sin procesos |

Tests que cubren más de un requirement: `test_returns_200_with_the_draft` (R1, R2, R7),
`test_does_not_receive_a_contract_repository_nor_an_event_bus` (R3, R8, R35),
`test_the_draft_can_be_posted_to_the_contract_endpoint` (R2, R30, R32),
`test_the_request_does_not_carry_anything_else` (R11, R37),
`test_the_problems_are_empty_if_and_only_if_the_contract_can_be_built` (R27, R33) y
`test_only_the_model_adapters_use_the_network` (R35, R36).

## El cambio autorizado en `tests/layout/test_execution_scope.py` (T20, R36)

Único cambio del fichero, el de `design.md` §10.1: se renombra
`test_the_execution_adapters_are_the_two_that_do_io` a `test_only_the_model_adapters_use_the_network`
y su aserción pasa de `["llm_agent_runner.py"]` a
`["llm_agent_runner.py", "llm_contract_drafter.py"]`. Es un cambio **de lista esperada**, no de regla:
el test sigue prohibiendo que cualquier otro fichero del módulo use red, y los cuatro comandos, la
pureza de dominio y aplicación y la ausencia de procesos siguen fijados igual.
`git diff tests/layout/test_execution_scope.py` son exactamente esas dos líneas.

## Notas

- **R19 y el `unit_id` del dueño duplicado.** El problema de `duplicate_artifact_owner` se construye
  como fija `design.md` §4.2: `rule`, `detail` (`str(exc)`) y `artifact` (`exc.path`), con `unit_id`
  vacío, porque `DuplicateArtifactOwnerError` solo lleva la ruta y el diseño pide delegar en
  `assert_unique_artifact_owners` «cada una en su propio `try/except`». El test de R19 comprueba la
  regla, el artefacto y que el detalle nombra el artefacto. En las reglas donde la excepción **sí**
  dice la unidad (`unknown_dependency`, `cyclic_dependency`, `unknown_interface_unit`,
  `interface_artifact_not_owned`, `duplicate_unit`, `empty_criterion`, `agent_not_in_team`) el
  problema lleva `unit_id`.
- **Delegación a través del módulo `contract_rules`.** `contract_draft.py` importa el módulo
  (`from coetus.execution.domain.services import contract_rules`) y llama a
  `contract_rules.assert_unique_artifact_owners(...)`, etc. Es la única forma de que el espía de T4
  sobre `contract_rules.<nombre>` observe la llamada (R29); con los nombres importados en el espacio
  del colector, `monkeypatch.setattr(contract_rules, ...)` no se vería. El diseño no cambia: las tres
  reglas se delegan, no se reimplementan.
- **El chequeo de ciclos no corre si hay una dependencia desconocida.** `assert_acyclic_dependencies`
  indexa `colors[dependency_id]` y lanzaría `KeyError` con un id desconocido (el agregado nunca llega
  ahí: `assert_known_dependencies` lanza antes). El colector respeta ese mismo orden: si
  `_dependency_problems` devuelve un problema, no llama al de ciclos. Con un borrador sin
  dependencias desconocidas las tres funciones se llaman siempre (lo fija el espía).
- **`_domain_units` / `_domain_interfaces`** construyen los `Artifact` (`ArtifactStatus(FREE_STATUS)`)
  y las `InterfaceDeclaration` con `artifact=draft.artifact or ""`, igual que `CreateContract`, y
  capturan **solo** `ValidationError` alrededor de esa construcción (R25, R26). Cualquier otro error
  sube.
- **La respuesta no normaliza** (design §2.4): devuelve las unidades y las interfaces del modelo tal
  cual; la resolución del artefacto vacío se usa solo para comprobar la regla de pertenencia. El
  único ajuste de forma es `artifact=interface.artifact or ""` en el schema, porque `InterfaceResponse`
  tipa `artifact` como `str` y `InterfaceDraft.artifact` es `str | None`.
- **`alembic check`** sale 0 sin migración nueva y `alembic/env.py` sigue importando los modelos de
  `execution` (el defecto histórico era un modelo sin importar). No hay tabla ni columna nueva: el
  borrador no se persiste.
- **`openapi.yaml`** regenerado con `python scripts/export_openapi.py`: aparecen
  `/api/v1/contracts/draft`, `DraftContractRequest`, `DraftUnitResponse`, `ProblemResponse` y
  `ContractDraftResponse`, y no se borra ni se modifica ninguna entrada existente.
- El redactor se cablea como **singleton** en `main.py` con los ajustes de LLM que ya existían
  (`llm_base_url`, `llm_api_key`, `llm_model`, `llm_timeout_seconds`, `llm_response_format`). No se
  añade ninguna variable de entorno ni se toca `settings.py`.
- El adaptador **importa** `first_json_value` y `error_message` de
  `coetus.shared.infrastructure.llm_json` (no los duplica) y **no modifica** `shared/`.

# Implementación — Feature #16 `tablero`

> Pantalla 2 del diseño: `GET /tablero` y `GET /tablero/parcial` sirven HTML desde la
> API. El tablero **lee** (dos queries: ejecuciones y títulos de unidades) y **no muta**.
> Rutas fuera de `/api/v1` y con `include_in_schema=False`: `openapi.yaml` queda intacto.

## Alcance

### Ficheros nuevos
| Fichero | Qué |
|---|---|
| `src/coetus/execution/application/dtos/unit_title_dto.py` | `UnitTitleDTO` (`contract_id`, `unit_id`, `title`) |
| `src/coetus/execution/application/queries/list_executions.py` | `ListExecutions` + `DEFAULT_LIMIT`/`MIN_LIMIT`/`MAX_LIMIT` + `_bounded_limit` |
| `src/coetus/execution/application/queries/list_unit_titles.py` | `ListUnitTitles` (una llamada, ids deduplicados y ordenados) |
| `src/coetus/execution/infrastructure/presentation/tablero_view.py` | Render puro: `parse_limit`, `index_titles`, `render_board`, `render_page` |
| `src/coetus/execution/infrastructure/presentation/routes_tablero.py` | `GET /tablero` y `GET /tablero/parcial` |
| `tests/execution/test_use_cases/test_list_executions.py` | Query con fake |
| `tests/execution/test_use_cases/test_list_unit_titles.py` | Query de títulos con fake |
| `tests/execution/test_presentation/test_tablero_view.py` | Render puro, sin HTTP |
| `tests/execution/test_presentation/test_tablero_routes.py` | Las dos rutas con fakes |
| `tests/layout/test_tablero_scope.py` | Fuera de la API, solo GET, sin infraestructura, sin red |

### Ficheros modificados
| Fichero | Cambio |
|---|---|
| `src/coetus/execution/application/interfaces/execution_repository.py` | `find_recent` (nuevo, al final) |
| `src/coetus/execution/infrastructure/repositories/execution_repository.py` | Implementa `find_recent` reutilizando `_load_outcomes` + `_model_to_entity` |
| `src/coetus/execution/application/interfaces/contract_repository.py` | `list_unit_titles` (nuevo, al final) |
| `src/coetus/execution/infrastructure/repositories/contract_repository.py` | Implementa `list_unit_titles` (una sola consulta) |
| `src/coetus/execution/infrastructure/presentation/deps.py` | Factories `get_list_executions` y `get_list_unit_titles` |
| `src/coetus/main.py` | `include_router(tablero_router)` |
| `tests/execution/test_infrastructure/test_execution_repository.py` | `find_recent` en SQLite |
| `tests/execution/test_infrastructure/test_contract_repository.py` | `list_unit_titles` en SQLite |
| `tests/execution/test_use_cases/test_run_execution.py` | `InMemory*Repository`: obligaciones de los puertos (sin aserciones nuevas) |

### Ficheros que **no** cambian (declarados intocados)
`openapi.yaml`, `requirements.txt`, `.env.example`, `alembic/`, `src/coetus/**/domain/**`,
`.../application/commands/**`, `.../presentation/{routes.py,routes_executions.py,schemas.py}`,
`.../persistence/models.py`, `tests/layout/test_http_contract.py`, `tests/layout/test_openapi.py`.

## Trazabilidad `R<n>` → test

| R | Test |
|---|---|
| R1 | `test_tablero_routes.py::TestTableroPage::test_serves_the_page_with_the_executions_their_units_and_titles` (200 + `text/html`) |
| R2 | `test_tablero_scope.py::test_the_tablero_routes_are_outside_the_api_prefix_and_the_schema` |
| R3 | `test_tablero_scope.py::test_the_tablero_routes_are_outside_the_api_prefix_and_the_schema` |
| R4 | `test_http_contract.py` (sin cambios, verde) |
| R5 | `test_openapi.py` (sin cambios, verde); `test_tablero_scope.py::test_the_tablero_routes_are_outside_the_api_prefix_and_the_schema` |
| R6 | `test_tablero_scope.py::test_the_page_references_no_external_resource` |
| R7 | `test_tablero_scope.py::test_the_new_files_import_no_third_party_but_fastapi`; `requirements.txt` sin cambios |
| R8 | `test_tablero_scope.py::test_the_new_files_do_not_call_a_model` |
| R9 | `test_list_executions.py::test_returns_one_dto_per_execution_with_its_units`; `test_execution_repository.py::test_returns_the_newest_first` |
| R10 | `test_list_executions.py::test_the_default_limit_is_twenty` |
| R11 | `test_list_executions.py::test_the_limit_is_bounded_to_the_listing_range`; `test_tablero_routes.py::test_the_limit_arrives_bounded_to_the_use_case` |
| R12 | `test_tablero_view.py::TestParseLimit`; `test_tablero_routes.py::test_a_bad_limit_is_never_a_validation_error` |
| R13 | `test_tablero_routes.py::test_an_empty_board_answers_200_with_a_notice`; `test_tablero_view.py::test_an_empty_board_announces_it` |
| R14 | `test_tablero_view.py::test_the_execution_header_shows_its_data`; `test_tablero_routes.py::test_serves_the_page...` |
| R15 | `test_execution_repository.py::test_reconstructs_the_whole_aggregate`; `test_tablero_view.py::test_the_whole_plan_is_painted_not_only_the_outcomes` |
| R16 | `test_tablero_view.py::test_a_unit_without_outcome_is_pending_and_has_no_evidence` |
| R17 | `test_execution_repository.py::test_reconstructs_the_whole_aggregate`; `test_tablero_view.py::test_the_status_is_not_translated` |
| R18 | `test_execution_repository.py::test_reconstructs_the_whole_aggregate`; `test_tablero_view.py::test_a_failed_unit_shows_its_reason_attempts_and_logs` |
| R19 | `test_tablero_view.py::test_no_literal_none_is_written`; `test_a_unit_without_outcome_is_pending_and_has_no_evidence` |
| R20 | `test_tablero_view.py::test_a_failed_unit_shows_its_reason_attempts_and_logs`; `test_execution_repository.py::test_reconstructs_the_whole_aggregate` |
| R21 | `test_tablero_view.py::test_a_failed_unit_shows_its_reason_attempts_and_logs`; `test_a_passing_attempt_says_pasa` |
| R22 | `test_tablero_view.py::test_a_failed_unit_shows_its_reason_attempts_and_logs` |
| R23 | `test_list_executions.py::test_returns_one_dto_per_execution_with_its_units`; `test_tablero_view.py::test_the_execution_and_the_unit_show_their_tokens_and_cost` |
| R24 | `test_list_executions.py::test_returns_one_dto_per_execution_with_its_units`; `test_tablero_view.py::test_the_execution_and_the_unit_show_their_tokens_and_cost` |
| R25 | `test_tablero_view.py::test_without_a_cost_no_cost_figure_is_shown` |
| R26 | `test_tablero_view.py::test_the_execution_header_shows_its_data`; `test_the_execution_and_the_unit_show_their_tokens_and_cost`; `test_tablero_routes.py::test_serves_the_page...` |
| R27 | `test_tablero_view.py::test_the_whole_plan_is_painted_not_only_the_outcomes`; `test_a_failed_unit_shows_its_reason_attempts_and_logs`; `test_the_execution_and_the_unit_show_their_tokens_and_cost`; `test_tablero_routes.py::test_serves_the_page...` |
| R28 | `test_tablero_view.py::test_a_failed_unit_shows_its_reason_attempts_and_logs` |
| R29 | `test_tablero_view.py::test_the_reason_the_log_and_the_title_are_escaped` |
| R30 | `test_tablero_routes.py::test_the_page_brings_the_polling_and_the_fallback`; `test_tablero_view.py::test_the_page_brings_the_polling_and_the_no_script_fallback` |
| R31 | `test_tablero_routes.py::test_the_page_brings_the_polling_and_the_fallback`; `test_tablero_view.py::test_the_page_brings_the_polling_and_the_no_script_fallback` |
| R32 | `test_tablero_view.py::test_the_fragment_is_contained_in_the_page`; `test_tablero_routes.py::test_the_partial_returns_the_board_without_the_full_page` |
| R33 | `test_tablero_routes.py::test_both_answers_forbid_the_cache` |
| R34 | `test_tablero_routes.py::test_a_changed_status_shows_in_the_next_answer` |
| R35 | `test_tablero_scope.py::test_the_tablero_routes_are_outside_the_api_prefix_and_the_schema` (solo pares GET) |
| R36 | `test_list_executions.py::test_the_query_only_reads`; `test_tablero_routes.py::test_serves_the_page...` (sin escrituras) |
| R37 | `test_tablero_routes.py` (el router depende de los casos de uso, no de repositorios) |
| R38 | `test_tablero_scope.py::test_the_tablero_router_does_not_import_repositories_adapters_or_commands` |
| R39 | `test_list_executions.py`; `test_execution_repository.py::TestSQLAlchemyExecutionRepositoryRecent`; `test_run_execution.py` (`InMemoryExecutionRepository.find_recent`) |
| R40 | `test_list_unit_titles.py`; `test_contract_repository.py::TestSQLAlchemyContractRepositoryUnitTitles`; `test_tablero_view.py::test_the_unit_shows_the_title_of_its_contract`; `test_tablero_routes.py::test_serves_the_page...` |
| R41 | `test_tablero_view.py::test_a_missing_contract_falls_back_to_the_unit_id`; `test_a_missing_unit_falls_back_to_the_unit_id`; `test_no_invented_placeholder_is_shown` |
| R42 | `test_tablero_view.py::test_the_unit_shows_the_title_of_its_contract`; `test_tablero_routes.py::test_serves_the_page...` |
| R43 | `test_list_unit_titles.py::test_deduplicates_and_sorts_before_a_single_call`; `test_contract_repository.py::TestSQLAlchemyContractRepositoryUnitTitles`; `test_tablero_routes.py::test_the_titles_are_read_once_for_every_contract` |

## Verificación

- `./init.sh` → **exit 0**.
- Tests: **864 al empezar** → **917 al terminar** (+53).
- `ruff check src tests alembic` → limpio.
- `git status --short alembic/` → vacío; `models.py` sin cambios.
- `alembic check` → `No new upgrade operations detected`, exit 0 (ejecutado contra SQLite
  in-memory porque el entorno no tiene PostgreSQL/`asyncpg`; la feature no añade columnas).
- `git diff openapi.yaml` → vacío; `tests/layout/test_openapi.py` y `test_http_contract.py`
  verdes **sin tocarlos**.

## Desvíos

- **Ninguno funcional.** Se implementaron las 37 tasks tal cual.
- Nota de entorno: `docs/diagramas.md` ya estaba modificado antes de empezar esta sesión
  (no lo toca esta feature). `alembic check` se validó contra SQLite por falta de PostgreSQL
  en la máquina; el resultado (`0`) es el esperado y no hay migración nueva.
- El `limit` viaja como texto (`str | None`) y su acotado vive en `ListExecutions`; la prueba
  de la ruta usa el caso de uso real con un repositorio fake para observar el acotado (R11).

# Review — feature 16 `tablero`

**Veredicto:** APPROVED

Feature única en `in_progress` en `feature_list.json` (`id: 16`, `sdd: true`). Spec en
`specs/tablero/` (`requirements.md` R1–R43, `design.md`, `tasks.md` 37 tasks). Informe del
implementer en `progress/impl_tablero.md`.

## Trazabilidad requirements ↔ tests

Todos los `R<n>` tienen al menos un test concreto. Verificado que los tests no son decorativos
por mutación en una copia en `$TMPDIR/coetus_review` (nunca en el repo): quitar el escapado,
pintar solo los `outcomes`, quitar `include_in_schema=False`, hacer `N+1` en los títulos y poner
un relleno inventado **ponen cada uno su test en rojo**. Detalle de mutaciones en *Observaciones*.

- R1: [x] `test_tablero_routes.py::TestTableroPage::test_serves_the_page_with_the_executions_their_units_and_titles` (200 + `text/html`)
- R2: [x] `tests/layout/test_tablero_scope.py::test_the_tablero_routes_are_outside_the_api_prefix_and_the_schema` (`/tablero` fuera de `/api/v1`)
- R3: [x] mismo test (`"/tablero" not in app.openapi()["paths"]`)
- R4: [x] `tests/layout/test_http_contract.py` (sin cambios, verde; `/tablero` no cae en ningún prefijo congelado)
- R5: [x] `tests/layout/test_openapi.py::test_openapi_yaml_matches_the_app_schema` (sin cambios, verde) + `test_tablero_scope.py`
- R6: [x] `test_tablero_scope.py::test_the_page_references_no_external_resource` (sin `http://`, `https://` ni `<link rel="stylesheet">`)
- R7: [x] `test_tablero_scope.py::test_the_new_files_import_no_third_party_but_fastapi` + `requirements.txt` sin cambios
- R8: [x] `test_tablero_scope.py::test_the_new_files_do_not_call_a_model` (sin imports `llm`/`classifier`/`openai`/`anthropic`)
- R9: [x] `test_list_executions.py::test_returns_one_dto_per_execution_with_its_units`; `test_execution_repository.py::test_returns_the_newest_first`
- R10: [x] `test_list_executions.py::test_the_default_limit_is_twenty`
- R11: [x] `test_list_executions.py::test_the_limit_is_bounded_to_the_listing_range`; `test_tablero_routes.py::test_the_limit_arrives_bounded_to_the_use_case`
- R12: [x] `test_tablero_view.py::TestParseLimit`; `test_tablero_routes.py::test_a_bad_limit_is_never_a_validation_error`
- R13: [x] `test_tablero_routes.py::test_an_empty_board_answers_200_with_a_notice`; `test_tablero_view.py::test_an_empty_board_announces_it`
- R14: [x] `test_tablero_view.py::test_the_execution_header_shows_its_data`; `test_tablero_view.py::test_the_header_shows_a_dash_without_a_finish_date`
- R15: [x] `test_tablero_view.py::test_the_whole_plan_is_painted_not_only_the_outcomes`; `test_execution_repository.py::test_reconstructs_the_whole_aggregate`
- R16: [x] `test_tablero_view.py::test_a_unit_without_outcome_is_pending_and_has_no_evidence`
- R17: [x] `test_tablero_view.py::test_the_status_is_not_translated`; `test_execution_repository.py::test_reconstructs_the_whole_aggregate`
- R18: [x] `test_tablero_view.py::test_a_failed_unit_shows_its_reason_attempts_and_logs`
- R19: [x] `test_tablero_view.py::test_no_literal_none_is_written`
- R20: [x] `test_tablero_view.py::test_a_failed_unit_shows_its_reason_attempts_and_logs` (`data-unit-attempts="2"`)
- R21: [x] `test_tablero_view.py::test_a_failed_unit_shows_its_reason_attempts_and_logs`; `test_a_passing_attempt_says_pasa`
- R22: [x] `test_tablero_view.py::test_a_failed_unit_shows_its_reason_attempts_and_logs` (log de unidad + uno por intento)
- R23: [x] `test_tablero_view.py::test_the_execution_and_the_unit_show_their_tokens_and_cost`; `test_list_executions.py::test_returns_one_dto_per_execution_with_its_units`
- R24: [x] `test_tablero_view.py::test_the_execution_and_the_unit_show_their_tokens_and_cost` (`data-*-cost`)
- R25: [x] `test_tablero_view.py::test_without_a_cost_no_cost_figure_is_shown`
- R26: [x] `test_tablero_view.py::test_the_execution_and_the_unit_show_their_tokens_and_cost`; `test_the_execution_header_shows_its_data`; `test_tablero_routes.py::test_serves_...`
- R27: [x] `test_tablero_view.py::test_the_whole_plan_is_painted_not_only_the_outcomes`; `test_a_failed_unit_shows_its_reason_attempts_and_logs`; `test_the_execution_and_the_unit_show_their_tokens_and_cost`
- R28: [x] `test_tablero_view.py::test_a_failed_unit_shows_its_reason_attempts_and_logs` (`data-level`)
- R29: [x] `test_tablero_view.py::test_the_reason_the_log_and_the_title_are_escaped` (motivo, log **y título** con `<script>`)
- R30: [x] `test_tablero_view.py::test_the_page_brings_the_polling_and_the_no_script_fallback`; `test_tablero_routes.py::test_the_page_brings_the_polling_and_the_fallback`
- R31: [x] los dos tests anteriores (`<noscript>` + `meta http-equiv="refresh"`)
- R32: [x] `test_tablero_view.py::test_the_fragment_is_contained_in_the_page`; `test_tablero_routes.py::test_the_partial_returns_the_board_without_the_full_page`
- R33: [x] `test_tablero_routes.py::test_both_answers_forbid_the_cache`
- R34: [x] `test_tablero_routes.py::test_a_changed_status_shows_in_the_next_answer`
- R35: [x] `test_tablero_scope.py::test_the_tablero_routes_are_outside_the_api_prefix_and_the_schema` (pares == solo los dos `GET`)
- R36: [x] `test_list_executions.py::test_the_query_only_reads`; `test_tablero_routes.py::test_serves_...` (`executions.writes == []` y `contracts.writes == []`)
- R37: [x] `test_tablero_routes.py` (el router se resuelve por `Depends(get_list_executions)`/`get_list_unit_titles`, overrides de caso de uso) + `test_tablero_scope.py` (el módulo de rutas no importa repos)
- R38: [x] `test_tablero_scope.py::test_the_tablero_router_does_not_import_repositories_adapters_or_commands`
- R39: [x] `test_execution_repository.py::TestSQLAlchemyExecutionRepositoryRecent`; `test_list_executions.py`; `test_run_execution.py` (`InMemoryExecutionRepository.find_recent`)
- R40: [x] `test_list_unit_titles.py`; `test_contract_repository.py::TestSQLAlchemyContractRepositoryUnitTitles`; `test_tablero_view.py::test_the_unit_shows_the_title_of_its_contract`; `test_tablero_routes.py::test_serves_...`
- R41: [x] `test_tablero_view.py::test_a_missing_contract_falls_back_to_the_unit_id`; `test_a_missing_unit_falls_back_to_the_unit_id`; `test_no_invented_placeholder_is_shown`
- R42: [x] `test_tablero_view.py::test_the_unit_shows_the_title_of_its_contract` (`data-unit-title`); `test_tablero_routes.py::test_serves_...`
- R43: [x] `test_list_unit_titles.py::test_deduplicates_and_sorts_before_a_single_call`; `test_contract_repository.py::TestSQLAlchemyContractRepositoryUnitTitles`; `test_tablero_routes.py::TestTableroTitlesReadOnce::test_the_titles_are_read_once_for_every_contract`

## Tasks completas

`specs/tablero/tasks.md`: 37/37 en `[x]`, 0 en `[ ]` (`grep -c "^- \[x\]"` = 37). No hace falta
justificación alguna.

- T1–T7: [x] (aplicación: `find_recent`, `list_unit_titles`, `UnitTitleDTO`, `ListExecutions`, `ListUnitTitles`)
- T8–T12: [x] (render puro y `routes_tablero.py`)
- T13–T14: [x] (factories en `deps.py` y `include_router` en `main.py`)
- T15–T32: [x] (tests de casos de uso, infraestructura, render y rutas)
- T33–T34: [x] (`tests/layout/test_tablero_scope.py`; obligaciones de puerto en los `InMemory*Repository`)
- T35–T37: [x] (contratos congelados verdes sin tocarlos; `openapi.yaml`/`requirements.txt`/`alembic/` intactos; suite y `./init.sh` verdes + mapa en `progress/impl_tablero.md`)

## Checkpoints

- C1: [x] `pytest tests/ -v` → **917 passed** (4.90 s), 0 fallos.
- C2: [x] `./init.sh` → «Entorno listo», exit 0.
- C3: [x] sin `print()` en los ficheros nuevos (grep vacío).
- C4: [x] sin `TODO`/`FIXME`/`XXX` en el código nuevo.
- C5: [x] sin temporales; los únicos ficheros nuevos son los declarados en `progress/impl_tablero.md`.
- C6: [x] sin cambios en `domain/` (la feature no tiene una línea de dominio).
- C7: [x] `list_executions.py`/`list_unit_titles.py` importan solo su puerto y su DTO; ningún import de `infrastructure/`.
- C8: [x] N/A (tablero es presentación de `execution`; no hay comunicación cross-module nueva).
- C9: [x] N/A (sin entidades nuevas).
- C10: [x] N/A (sin excepciones nuevas; el tablero no añade manejo de errores).
- C11: [x] `UnitTitleDTO` es `@dataclass(frozen=True)` con solo `str` (`unit_title_dto.py:5-11`).
- C12: [x] `ListExecutions`/`ListUnitTitles` son queries: `async def execute(...)`, no mutan ni publican eventos.
- C13: [x] `SQLAlchemyExecutionRepository.find_recent` (`execution_repository.py:106`) y `SQLAlchemyContractRepository.list_unit_titles` (`contract_repository.py:232`) implementan sus ABC (`execution_repository.py:37`, `contract_repository.py:38`).
- C14: [x] nombres: `ListExecutions`/`ListUnitTitles` (verbo interrogativo), `SQLAlchemy*`, `UnitTitleDTO`.
- C15: [x] DTO nuevo con sufijo `DTO` (`UnitTitleDTO`).
- C16: [x] N/A (sin handlers nuevos).
- C17: [x] sin logging nuevo en la feature.
- C18: [x] `list_executions.py`/`list_unit_titles.py` no importan `logging` ni `structlog`.
- C19: [x] los 43 `R<n>` con test (tabla anterior).
- C20: [x] 37/37 tasks en `[x]`.
- C21: [x] mapa `R<n> → test` documentado en `progress/impl_tablero.md` (§«Trazabilidad R<n> → test»).
- C22: [x] la feature no añade modelos ni columnas; no procede migración.
- C23: [x] `alembic upgrade head --sql` resuelve y sale 0 contra `0005_presupuesto`; `git status --short alembic/` vacío.
- C24: [x] el contrato queda intacto **por diseño**: las dos rutas llevan `include_in_schema=False`, así que `openapi.yaml` es byte a byte igual y `test_openapi.py`/`test_http_contract.py` siguen verdes sin tocarlos.

## Cambios requeridos (si aplica)

Ninguno.

## Evidencia de las comprobaciones duras de la revisión

1. **Contrato HTTP intacto.** `git status --short openapi.yaml` vacío; `git diff HEAD --quiet openapi.yaml` → 0. `tests/layout/test_http_contract.py` y `tests/layout/test_openapi.py` sin cambios (`git status --short tests/layout/` solo lista `test_tablero_scope.py` como nuevo) y verdes en la suite. Las dos rutas están fuera de `/api/v1` (`routes_tablero.py:21`, `APIRouter(tags=["tablero"])` sin prefijo) y fuera del esquema (`routes_tablero.py:37` y `:48`, `include_in_schema=False`). Mutación M3 (quitar `include_in_schema=False`) rompe `test_tablero_scope.py` y `test_openapi.py`.
2. **Sin dependencias nuevas.** `requirements.txt` y `.env.example` sin cambios; los dos ficheros nuevos solo importan stdlib + `coetus` + `fastapi` (`test_tablero_scope.py:70-79`); sin `node`/`package.json`.
3. **Solo lectura y capas.** `routes_tablero.py` declara únicamente dos `@router.get` (`:37`, `:48`); no importa repositorios/adaptadores/comandos (`test_tablero_scope.py:59-67`, mutación no necesaria: `FORBIDDEN_ROUTE_IMPORTS` los detecta). Los repos solo se nombran en `deps.py` (`get_list_executions`/`get_list_unit_titles`).
4. **Escapado real.** `tablero_view.py:225` `html.escape(str(value), quote=True)`, aplicado a motivo, logs, título y `data-*`. `test_tablero_view.py:322-338` mete `<script>alert(1)</script>` en motivo, log y **título** y exige `&lt;script&gt;` y la ausencia de la etiqueta cruda. `test_no_literal_none_is_written` (`:340-357`) exige `"None" not in html`. Mutación M1 (devolver `str(value)`) rompe el test de escapado.
5. **Todas las unidades del plan.** `tablero_view.py:117-120` itera `execution.unit_ids` (no `outcomes`); la unidad sin resultado sale `pendiente`, `data-unit-attempts="0"`, `data-unit-tokens="0"`, sin motivo ni `<pre>` (`:142-150`). Mutación M2 (iterar `outcomes`) rompe 6 tests del render.
6. **Sin migración.** `git status --short alembic/` vacío; `persistence/` sin cambios.
7. **Títulos en UNA consulta (R43).** `contract_repository.py:232-252` es un único `SELECT ... WHERE contract_id IN (...)`, y `ListUnitTitles` (`list_unit_titles.py:16-19`) deduplica con `sorted(set(...))` y no llama al repositorio sin contratos. `test_tablero_routes.py:284-298` exige `contracts.calls == [["c1", "c2"]]`. Mutación M4 (una llamada por contrato) rompe ese test.

## Observaciones (no bloquean)

1. **Árbol de trabajo mezclado con la feature #18.** El `git status` trae, además del tablero, cambios ya *staged* de `gasto-sin-perdidas` (`application/exceptions.py`, `interfaces/agent_runner.py`, `tasks/run_execution.py`, `adapters/llm_agent_runner.py`, `tests/.../test_llm_agent_runner.py` y el bloque `error_usage` de `test_run_execution.py`) y un cambio preexistente en `docs/diagramas.md` (sin ninguna mención a `tablero`). Comprobado que **no** forman parte del diff del tablero; `progress/impl_tablero.md` los declara fuera de alcance.
2. **R8, cláusula «ni lanzar ningún proceso».** El test `test_the_new_files_do_not_call_a_model` cubre la cláusula «no llamar a un modelo» por lista de imports, pero no veta `subprocess` explícitamente (`subprocess` es stdlib y pasaría el whitelist `ALLOWED_TOP_LEVEL`). El código no lanza ningún proceso, así que el requisito se cumple; solo la aserción es algo más laxa de lo que sugiere `tasks.md` T33.
3. **Tipado menor.** `tablero_view._render_unit` y `_unit_spend` reciben `outcome` sin anotación (`tablero_view.py:138`, `:198`). Es estilo, no rompe convenciones duras; `ruff check src tests alembic` pasa limpio.

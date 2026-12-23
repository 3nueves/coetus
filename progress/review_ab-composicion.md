# Review — feature #15 `ab-composicion` (cuarta pasada)

**Veredicto:** APPROVED

La feature está completa y verde. Los 39 `R<n>` tienen test concreto, las 26 tasks están `[x]`,
`./init.sh` termina verde (853 tests) y los **cuatro arreglos** que pedí en la segunda pasada
siguen en pie (los he vuelto a comprobar leyendo el código, no el informe). El producto sigue sin
tocarse. Queda una **inconsistencia de documentación** (los números que cita `progress/impl_ab-composicion.md`
no son los del informe vigente) que **no bloquea** el veredicto pero dejo dicha en «Observaciones».

## Qué he comprobado en esta pasada

| Comprobación | Resultado |
|---|---|
| `./init.sh` | **verde**, exit 0, «Entorno listo» |
| `pytest tests/scripts -q` | **65 passed** |
| `ruff check src tests alembic scripts/ab_composicion` | **All checks passed!** |
| `git diff openapi.yaml` | **vacío** (el contrato HTTP no cambia) |
| `git status --short alembic/` | **vacío** (ninguna migración nueva) |
| Ficheros de producto tocados | **ninguno** (`scripts/ab_composicion/` y `tests/scripts/` son lo único nuevo) |

### Los cuatro arreglos de la segunda pasada → siguen en pie

1. **El informe explica cada fallo.** `report.py:311-321` (`_reason_cell`) sigue con la columna
   «Motivo del fallo» (`report.py:193`, se pinta en `:206`) y la sección «Detalle por tarea y modo»
   (`report.py:380-395`, `_detail_lines`). En el informe vigente se ve en `progress/ab_composicion.md:38`
   (fila de `iban`/equipo con el motivo) y `:117-123` (detalle con el log del criterio).
2. **La celda «Criterios pasados».** `_criteria_cell(arm, total)` (`report.py:297-308`) recibe el
   modo de su fila (`report.py:203`) y devuelve `sin ejecutar` cuando la ejecución no se juzgó.
3. **Aviso de `0` tokens.** `ZERO_TOKENS_WARNING` (`report.py:38-43`) se escribe como nota
   (`report.py:213`) y como «Aviso» por ejecución (`report.py:390-391`).
4. **Constante duplicada.** `MARKDOWN_NAME` / `JSON_NAME` (`report.py:25-26`) aparecen una sola vez
   (`grep -c "^MARKDOWN_NAME\|^JSON_NAME"` → 2).

## Trazabilidad requirements ↔ tests

Los 39 `R<n>` tienen al menos un test concreto. Alias: `fixtures` / `single` / `team` / `report` /
`cli` / `scope` = los seis ficheros de `tests/scripts/`.

- R1: [x] `cli::test_the_command_runs_every_task_of_the_fixture_in_the_two_modes`, `cli::test_the_command_writes_the_report_where_it_is_told` (`cli.DEFAULT_REPORT_DIR == Path("progress")`)
- R2: [x] `cli::test_the_command_limits_the_run_to_the_requested_tasks`, `cli::test_the_command_rejects_an_unknown_task_id`
- R3: [x] `cli::test_the_command_repeats_every_task_the_requested_times`
- R4: [x] `cli::test_the_command_writes_the_report_where_it_is_told`
- R5: [x] `cli::test_the_default_database_is_sqlite_in_memory`, `team::test_stores_the_contract_and_the_execution_in_the_in_memory_database`, `scope::test_the_experiment_does_not_wire_the_api`
- R6: [x] `team::test_the_two_modes_use_different_workspaces`, `single::test_the_agent_writes_in_its_own_workspace`, `cli::test_the_command_repeats_every_task_the_requested_times`
- R7: [x] `single::test_gives_the_agent_the_whole_task_and_every_file_of_the_task`, `single::test_the_single_agent_has_no_declared_interfaces`
- R8: [x] `single::test_the_single_agent_is_the_one_the_composition_assigns_to_hard`
- R9: [x] `single::test_retries_with_the_criterion_log_in_the_context`
- R10: [x] `single::test_stops_with_its_reason_when_the_policy_would_change_the_agent`
- R11: [x] `single::test_stops_with_the_budget_reason_when_the_budget_is_exhausted`
- R12: [x] `single::test_a_failed_agent_call_is_recorded_and_not_retried`
- R13: [x] `team::test_composes_the_team_with_the_pure_composition`, `scope::test_the_experiment_reuses_the_product_pieces`
- R14: [x] `team::test_builds_the_contract_of_the_fixture`
- R15: [x] `team::test_assigns_every_unit_to_the_member_that_covers_its_level`, `fixtures::test_every_task_composes_a_team_that_covers_its_units`
- R16: [x] `fixtures::test_a_task_whose_level_is_not_covered_stops_with_its_name_and_level`
- R17: [x] `team::test_runs_the_contract_with_the_product_execution_task`, `team::test_the_global_repair_ceiling_does_not_cut_a_task_with_many_units`
- R18: [x] `single::test_judges_the_task_with_the_criteria_of_the_task`, `team::test_judges_the_task_with_the_criteria_of_the_task`
- R19: [x] `cli::test_the_default_wiring_uses_the_real_adapters` (`isinstance(_, ShellCriterionVerifier)`), `team::test_judges_the_task_with_the_criteria_of_the_task`
- R20: [x] `cli::test_the_default_wiring_uses_the_real_adapters` (`isinstance(_, LlmAgentRunner)`); los dos modos reciben el mismo `self._runner` en `experiment.py:89` y `:102`
- R21: [x] `scope::test_the_experiment_does_not_call_the_classifier`
- R22: [x] `single::test_records_the_attempts_the_retries_the_tokens_the_cost_and_the_time`, `team::test_records_each_unit_status_attempts_and_reason`, `report::test_the_json_has_the_numbers_of_every_run_and_unit`
- R23: [x] `single::test_records_the_attempts_the_retries_the_tokens_the_cost_and_the_time`, `team::test_records_the_tokens_the_cost_and_the_time`
- R24: [x] `single::test_records_the_attempts_the_retries_the_tokens_the_cost_and_the_time` (timer inyectado), `team::test_records_the_tokens_the_cost_and_the_time`
- R25: [x] `single::test_records_the_result_of_every_criterion`
- R26: [x] `team::test_records_each_unit_status_attempts_and_reason`, `team::test_runs_the_contract_with_the_product_execution_task`
- R27: [x] `report::test_writes_the_markdown_and_the_json_in_the_given_directory`, `report::test_the_report_has_the_detail_per_task_and_the_aggregate`, `report::test_the_report_explains_the_reason_of_a_failed_run`, `report::test_the_report_shows_the_state_attempts_and_reason_of_every_unit`
- R28: [x] `report::test_the_report_declares_the_model_the_format_the_fixtures_version_the_price_the_budget_the_time_the_workspaces_and_the_criteria`, `cli::test_the_default_wiring_takes_the_model_from_the_settings`
- R29: [x] `report::test_the_verdict_says_the_team_wins_when_it_passes_more_tasks`, `report::test_the_verdict_is_derived_from_the_numbers_and_not_written_by_hand`
- R30: [x] `report::test_the_verdict_says_they_tie_when_both_pass_the_same_tasks`
- R31: [x] `report::test_the_verdict_says_the_single_agent_wins_when_it_passes_more_tasks`
- R32: [x] `report::test_a_task_counts_as_passed_only_if_every_repetition_passes`
- R33: [x] `report::test_the_report_has_the_detail_per_task_and_the_aggregate`, `report::test_the_report_separates_the_result_by_size`
- R34: [x] `report::test_the_report_declares_what_the_experiment_cannot_conclude` (10 límites)
- R35: [x] `fixtures::test_the_sample_has_six_tasks_of_varied_difficulty`, `fixtures::test_the_sample_adds_one_big_task_of_interdependent_units`
- R36: [x] `fixtures::test_every_criterion_starts_with_an_allowed_interpreter`
- R37: [x] `scope::test_the_experiment_does_not_wire_the_api` + `tests/layout/` (16 verdes sin tocarlos) + `git diff openapi.yaml` vacío + `git status alembic/` vacío
- R38: [x] `scope::test_the_tests_of_the_experiment_do_not_use_the_network_or_processes`
- R39: [x] `scope::test_the_experiment_reuses_the_product_pieces`, `scope::test_the_experiment_does_not_reimplement_the_affinity`

## Tasks completas

- T1–T26: [x] (las 26 en `specs/ab-composicion/tasks.md`; `grep "\[ \]"` solo encuentra la mención del encabezado, línea 3)
- En particular **T21: [x]** — hay un informe real en `progress/ab_composicion.md` / `.json`, generado por el comando (cabecera con modelo, precio, marca de tiempo y workspaces; «Resultado por tamaño de tarea»; veredicto derivado).

## Checkpoints

- C1: [x] `pytest tests/` → 853 passed, 0 fallos
- C2: [x] `./init.sh` → exit 0, «Entorno listo»
- C3: [x] sin `print()` de debug; el único `print()` es `scripts/ab_composicion/__main__.py:140` (mensaje final de la CLI)
- C4: [x] sin `TODO`/`FIXME`/`XXX` en `scripts/ab_composicion/`
- C5: [x] sin temporales en el repo; los workspaces por defecto van a un directorio temporal que el comando borra (`__main__.py:131-135`)
- C6: [x] N/A — el producto no se toca; `scripts/` es un composition root (design §14)
- C7: [x] N/A — idem
- C8: [x] N/A — el experimento usa los adaptadores reales del producto por diseño (como `main.py` o un test)
- C9: [x] N/A — sin entidades de dominio nuevas; los DTOs del experimento son `@dataclass(frozen=True)`
- C10: [x] N/A — sin excepciones de dominio nuevas; `UnknownTaskError`/`MissingLevelError` heredan de `Exception` (son errores de las fixtures, design §4)
- C11: [x] N/A — sin DTOs del producto nuevos
- C12: [x] N/A — sin commands/queries del producto nuevos
- C13: [x] N/A — sin repositorios nuevos
- C14: [x] nombres según `conventions.md` (constantes `UPPER_SNAKE`, clases `PascalCase`, funciones `snake_case`, privadas con `_`)
- C15: [x] sin DTOs nuevos en el producto
- C16: [x] sin handlers nuevos
- C17: [x] el experimento no usa logging
- C18: [x] sin `structlog` ni `import logging` en `scripts/ab_composicion/`
- C19: [x] los 39 `R<n>` con test (arriba)
- C20: [x] las 26 tasks en `[x]`
- C21: [x] mapa `R<n> → test` en `progress/impl_ab-composicion.md:243-296`
- C22: [x] sin modelos ni columnas nuevas; `git status --short alembic/` vacío
- C23: [x] N/A — ninguna migración nueva; `alembic check` no se puede ejecutar en este entorno (`ModuleNotFoundError: asyncpg`, igual que en la revisión anterior)
- C24: [x] la feature no añade endpoints; `git diff openapi.yaml` vacío y `tests/layout/test_openapi.py` verde

## Observaciones (no bloquean el veredicto)

1. **El mapa de T21 está desincronizado con el informe vigente.** `progress/impl_ab-composicion.md:31-37`
   documenta la ejecución del **2026-12-15 21:37 UTC** con `openai/gpt-4o-mini`, 42 827 tokens,
   0.006425 USD y «gana el agente solo 6 de 7 frente a 4 de 7». El informe que hay hoy en
   `progress/ab_composicion.md` es de otra ejecución: `:11-17` declaran `deepseek/deepseek-v4.1-flash`,
   precio 0.13 y marca de tiempo `2026-12-21T12:12:49`; `:249` dice «gana el agente solo 7 de 7 frente
   a 6 de 7». La dirección del resultado no cambia (gana el agente solo) y el informe es real y
   derivado, pero la anotación de T21 (`tasks.md:242`) apunta a una pasada que ya no es la que está en
   `progress/`. Conviene regenerar/actualizar esa anotación cuando se dé por buena la última pasada.
2. **`docs/diagramas.md` está modificado (sin commitear)** y **no es de esta feature**: su `git diff`
   añade los apartados §7.1–§7.2 (secuencia del producto: clasificar → componer → contrato → ejecutar)
   y **no menciona** el experimento (`grep` sobre el diff → 0 coincidencias). El diseño §4 prohíbe tocar
   `docs/**`; lo dejo anotado como cambio ajeno, no atribuible a `ab-composicion`.
3. **`hard_agent` lanza `MissingLevelError("", HARD_LEVEL)`** (`single_agent.py:133`) con el id de tarea
   vacío. Es una rama defensiva inalcanzable (`compose_team` ya lanza si nadie cubre el nivel `hard`) y
   R16 se verifica por el camino real, `team_contract.assign_units` (`team_contract.py:76-78`), que sí
   lleva el `task.id`. Menor.
4. **`workspace_root` no se usa** en el cuerpo de `run_single_agent` (`single_agent.py:52`); el modo (a)
   no necesita el root porque escribe a través del `runner`. Menor.
5. **T20 frente a la desviación documentada nº 6**: `scope::test_the_tests_of_the_experiment_do_not_use_the_network_or_processes`
   solo prohíbe *construir* los adaptadores reales (`f"{name}(" not in text`, `scope.py:85-86`), pero el
   test de la CLI **sí los importa** (`cli.py:13-16`, para el `isinstance`). Está declarado en
   `progress/impl_ab-composicion.md:331-335` y R38 (que es el requirement) se cumple. Menor.

No he encontrado ningún `R<n>` sin cobertura, ninguna task en `[ ]`, ni `./init.sh` en rojo. No he
editado código ni tests: solo este fichero.

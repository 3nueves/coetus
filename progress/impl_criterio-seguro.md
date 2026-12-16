# Implementación — Feature #11 `criterio-seguro`

> Mapa `R<n>` → test. Spec: `specs/criterio-seguro/{requirements,design,tasks}.md` (R1–R37, T1–T18).
> Suite: **757 tests verdes** (714 de partida + 43 nuevos) y `./init.sh` en verde.
> `ruff check src tests alembic` limpio. `openapi.yaml` **sin cambios** (sha256 idéntico al de partida:
> `e0f8696185b26aa4376e555b3a65261fc99ab89831d26ca9aeb240a20f476808`). `alembic check` (**exit 0**,
> «No new upgrade operations detected») y `alembic heads` sigue en `0005_presupuesto (head)`: **ninguna
> migración nueva**.

## 1. Ficheros

**Nuevo (dominio puro):**

| Fichero | Qué aporta |
|---|---|
| `src/coetus/execution/domain/services/criterion_policy.py` | `DEFAULT_ALLOWED_COMMANDS`, `CRITERION_NOT_ALLOWED_REASON`, `EMPTY_CRITERION_REASON`, `CriterionDecision` (`allow()`/`reject()`), `parse_allowed_commands`, `check_criterion` |

**Nuevo (test):** `tests/execution/test_domain/test_criterion_policy.py`.

**Modificados:**

| Fichero | Cambio |
|---|---|
| `src/coetus/execution/application/tasks/run_execution.py` | `Sequence` en los imports; `allowed_commands: Sequence[str] = DEFAULT_ALLOWED_COMMANDS` **al final** del constructor (`self._allowed_commands`); en `_run_unit`, la comprobación `check_criterion` **después** de la unidad ya entregada y **antes** de dependencias, reserva, agente y verificador |
| `src/coetus/execution/infrastructure/adapters/shell_criterion_verifier.py` | `DEFAULT_CRITERION_MAX_LOG_CHARS`, `TRUNCATION_MARK`, `_truncated` y `max_log_chars` **al final** del constructor; el truncado se aplica al log **ya compuesto** en `_result` |
| `src/coetus/config/settings.py` | `criterion_allowed_commands: str` (bloque `llm_*`) y `execution_criterion_max_log_chars: int` (bloque `execution_*`) |
| `.env.example` | bloque nuevo en la sección de ejecución con las dos variables documentadas |
| `src/coetus/main.py` | `allowed_commands=parse_allowed_commands(settings.criterion_allowed_commands)` en `RunExecution` y `max_log_chars=settings.execution_criterion_max_log_chars` en `ShellCriterionVerifier` |
| `tests/execution/test_use_cases/test_run_execution.py` | helper `_criterion(unit_id)`, `_unit(..., criterion=None)`, las ~40 referencias al criterio y el conjunto exacto de parámetros de `test_needs_both_ports_and_a_commit_function` (`allowed_commands`); 5 casos nuevos |
| `tests/execution/test_infrastructure/test_shell_criterion_verifier.py` | `_verifier(..., max_log_chars=...)` y 4 casos de truncado |
| `tests/config/test_settings.py` | `TestCriterionAllowedCommands` y `TestExecutionCriterionMaxLogChars` |

**Sin tocar** (la spec lo prohíbe): `presentation/` (rutas, schemas, deps y handlers),
`application/interfaces/criterion_verifier.py`, `application/dtos/criterion_result_dto.py`,
`domain/entities/unit_outcome.py`, `alembic/`, `openapi.yaml`, `tests/layout/test_execution_scope.py`
y `tests/layout/test_http_contract.py` (los dos **verdes sin cambios**, T15).

## 2. Mapa `R<n>` → test

| R | Qué exige | Test |
|---|---|---|
| R1 | Leer `CRITERION_ALLOWED_COMMANDS` del entorno | `tests/config/test_settings.py::TestCriterionAllowedCommands::test_reads_the_white_list_from_the_environment`; `main.py` pasa `allowed_commands=parse_allowed_commands(settings.criterion_allowed_commands)` a `RunExecution` |
| R2 | Interpretarla como lista separada por comas, recortando y descartando vacías | `test_criterion_policy.py::TestParseAllowedCommands::test_splits_by_commas_and_trims_each_entry`, `::test_discards_empty_entries`, `::test_an_empty_setting_is_an_empty_list`, `::test_keeps_a_multiword_entry` |
| R3 | El valor por defecto permite `python` y `python3` | `TestCheckCriterionAllowed::test_a_command_that_starts_with_an_allowed_interpreter_is_allowed`, `::test_every_default_interpreter_is_allowed`; `TestCriterionAllowedCommands::test_defaults_to_the_sensible_list`; `test_run_execution.py::TestRunExecutionCriterionDefaultWhiteList::test_the_default_white_list_lets_the_existing_contracts_through` |
| R4 | El valor por defecto contiene `python`, `python3`, `pytest`, `node`, `npm test` y `make` | `TestCriterionAllowedCommands::test_defaults_to_the_sensible_list`; `TestParseAllowedCommands::test_the_default_setting_is_the_default_white_list`; `TestCheckCriterionAllowed::test_every_default_interpreter_is_allowed` |
| R5 | Documentar `CRITERION_ALLOWED_COMMANDS` en `.env.example` | `TestCriterionAllowedCommands::test_env_example_declares_the_white_list` |
| R6 | Decidir con una función pura que recibe el comando y los prefijos | `TestCheckCriterionAllowed` y `TestCheckCriterionRejected` (los dos entran por `check_criterion`); `TestCriterionPolicyIsPure::test_the_two_functions_are_synchronous` |
| R7 | Permitido si empieza por un intérprete permitido | `TestCheckCriterionAllowed::test_a_command_that_starts_with_an_allowed_interpreter_is_allowed` |
| R8 | Rechazado con motivo si no empieza por ninguno | `TestCheckCriterionRejected::test_a_dangerous_command_is_not_allowed`, `::test_a_piped_download_is_not_allowed`, `::test_an_absolute_path_interpreter_is_not_allowed`; `test_run_execution.py::TestRunExecutionCriterionNotAllowed::test_a_criterion_outside_the_white_list_fails_the_unit_without_verifying` |
| R9 | El motivo nombra el comando rechazado | `TestCheckCriterionRejected::test_the_reason_names_the_rejected_command` (aserto exacto `f"{CRITERION_NOT_ALLOWED_REASON}: rm -rf /"`); `TestRunExecutionCriterionNotAllowed::test_a_criterion_outside_the_white_list_fails_the_unit_without_verifying` (`UNSAFE_CRITERION in first.reason`) |
| R10 | Criterio vacío → motivo del criterio vacío | `TestCheckCriterionRejected::test_an_empty_criterion_is_not_allowed_with_the_empty_reason`, `::test_a_blank_criterion_is_not_allowed_with_the_empty_reason` |
| R11 | Lista vacía → nada permitido | `TestCheckCriterionRejected::test_an_empty_white_list_allows_nothing` |
| R12 | Coincidencia a medias (`python3` vs `python`) → rechazado | `TestCheckCriterionHalfMatch::test_python3_is_not_allowed_by_python`, `::test_python_is_not_allowed_by_python3` |
| R13 | Prefijo de varias palabras: solo o con más argumentos | `TestCheckCriterionHalfMatch::test_a_multiword_prefix_allows_itself_and_more_arguments`, `::test_a_multiword_prefix_does_not_allow_another_subcommand` |
| R14 | Una entrada vacía no permite nada | `TestCheckCriterionEmptyEntries::test_an_empty_entry_allows_nothing`, `::test_a_trailing_comma_in_the_setting_allows_nothing` |
| R15 | La función no hace IO, ni procesos, ni logger, ni BD | `TestCriterionPolicyIsPure::test_the_module_imports_no_frameworks_and_no_processes` (pureza por `ast`: `sqlalchemy`, `httpx`, `structlog`, `logging`, `subprocess`); `tests/layout/test_execution_scope.py::test_execution_domain_and_application_do_not_import_network_or_processes` |
| R16 | Decisión inmutable con motivo no vacío cuando se rechaza | `TestCriterionDecision::test_the_decision_is_immutable` (`FrozenInstanceError`), `::test_a_rejected_decision_without_a_reason_raises` y `::test_a_rejected_decision_with_a_blank_reason_raises` (`ValidationError`), `::test_allow_carries_no_reason`, `::test_reject_carries_its_reason` |
| R17 | El caso de uso comprueba la lista blanca antes de ejecutar el criterio | `TestRunExecutionCriterionNotAllowed::test_a_criterion_outside_the_white_list_fails_the_unit_without_verifying` |
| R18 | Rechazado → **no** se llama al verificador | `TestRunExecutionCriterionNotAllowed::test_a_criterion_outside_the_white_list_fails_the_unit_without_verifying` (`wiring.verifier.calls == []`); `TestRunExecutionCriterionDefaultWhiteList::test_the_default_white_list_rejects_a_naked_command` |
| R19 | Rechazado → **no** se le pide nada al agente | `TestRunExecutionCriterionNotAllowed::test_a_rejected_criterion_costs_nothing_and_publishes_nothing` (`wiring.runner.contexts == []`) |
| R20 | Rechazado → **no** se reservan los artefactos | `TestRunExecutionCriterionNotAllowed::test_a_rejected_criterion_costs_nothing_and_publishes_nothing` (`artifact_statuses["src/u1.py"] == FREE_STATUS`) |
| R21 | Rechazado → unidad `fallida` con el motivo | `TestRunExecutionCriterionNotAllowed::test_a_criterion_outside_the_white_list_fails_the_unit_without_verifying` (`status == "fallida"` y motivo no vacío) |
| R22 | Rechazado → no se reintenta ni se escala | `TestRunExecutionCriterionNotAllowed::test_a_rejected_criterion_costs_nothing_and_publishes_nothing` (`UnitRepaired == []`, `UnitEscalated == []`, `status == "fallida"`, no `"escalada"`); el mismo caso comprueba `first.attempts == []` |
| R23 | La ejecución sigue con las unidades siguientes | `TestRunExecutionCriterionNotAllowed::test_the_plan_keeps_going_after_a_rejected_criterion` (u2/u3 se piden, se verifican y se entregan; cierra `fallida`) |
| R24 | Con la lista por defecto los criterios existentes (`python …`) se ejecutan | `TestRunExecutionCriterionDefaultWhiteList::test_the_default_white_list_lets_the_existing_contracts_through`; los **~30 tests que ya existían** en `test_run_execution.py` (siguen verdes **sin** pasar `allowed_commands`); `TestRunExecutionScope::test_needs_both_ports_and_a_commit_function` |
| R25 | Leer `EXECUTION_CRITERION_MAX_LOG_CHARS` del entorno | `TestExecutionCriterionMaxLogChars::test_reads_the_log_limit_from_the_environment`; `main.py` pasa `max_log_chars=settings.execution_criterion_max_log_chars` a `ShellCriterionVerifier` |
| R26 | Documentarla en `.env.example` | `TestExecutionCriterionMaxLogChars::test_env_example_declares_the_log_limit` |
| R27 | Por encima del límite se registran solo los primeros caracteres | `test_shell_criterion_verifier.py::TestShellCriterionVerifierLogLimit::test_an_output_above_the_limit_is_truncated_with_its_mark` (empieza por `"x" * 100` y la longitud queda acotada) |
| R28 | El log dice que se truncó y cuántos de cuántos | `TestShellCriterionVerifierLogLimit::test_an_output_above_the_limit_is_truncated_with_its_mark` (`TRUNCATION_MARK`, `"50000"` y `"100"` en el log); `::test_the_truncation_also_applies_to_the_synthetic_log` |
| R29 | Por debajo del límite, salida entera y sin marca | `TestShellCriterionVerifierLogLimit::test_an_output_below_the_limit_is_logged_whole_and_without_the_mark`; los tests existentes de salida 0, salida ≠ 0, `stderr` y comando mudo |
| R30 | Límite 0 → sin truncar | `TestShellCriterionVerifierLogLimit::test_a_limit_of_zero_does_not_truncate` |
| R31 | El tiempo límite sigue aplicándose | `TestShellCriterionVerifier::test_a_command_that_exceeds_the_time_limit_fails` (**sin cambios**) |
| R32 | El verificador no lanza: comando inexistente o workspace ausente → resultado con su log | `TestShellCriterionVerifier::test_an_unknown_command_does_not_raise`, `::test_a_missing_workspace_does_not_raise` (**sin cambios**) |
| R33 | Dominio puro y aplicación sin `httpx` ni `subprocess` | `tests/layout/test_execution_scope.py::test_execution_domain_and_application_do_not_import_network_or_processes`, `::test_execution_domain_and_application_do_not_shell_out_or_call_a_model`, `::test_only_the_adapters_use_the_network_or_launch_processes`; `test_run_execution.py::TestRunExecutionScope::test_does_not_import_network_or_processes` |
| R34 | Sin cambios en rutas, métodos ni campos; `openapi.yaml` no cambia | `tests/layout/test_http_contract.py` (**13 tests de layout verdes sin cambios**); `git diff --exit-code openapi.yaml` (sha256 idéntico al de partida) |
| R35 | Ninguna migración nueva y `alembic check` = 0 | `alembic check` → exit 0, «No new upgrade operations detected»; `alembic heads` → `0005_presupuesto (head)` (T16) |
| R36 | La comprobación previa se verifica con un verificador falso, sin red ni procesos; el único test que lanza procesos es el del adaptador | `TestRunExecutionCriterionNotAllowed` y `TestRunExecutionCriterionDefaultWhiteList` (con `FakeCriterionVerifier`); `tests/layout/test_execution_scope.py::test_only_the_model_adapters_use_the_network` (los adaptadores que importan `subprocess` son `[]`) y `::test_only_the_adapters_use_the_network_or_launch_processes` |
| R37 | La regla pura, verificada con sus casos | `tests/execution/test_domain/test_criterion_policy.py` (**28 tests**: permitido, no permitido, lista vacía, criterio vacío, coincidencia a medias, entradas vacías, prefijo de varias palabras, inmutable y pureza) |

## 3. Notas

1. **El único test existente que cambia** es `tests/execution/test_use_cases/test_run_execution.py`, y
   cambia **porque sus criterios eran marcadores** (`"criterio de uX"`) y ahora son comandos de verdad
   (`python -c "criterio de uX"`, helper `_criterion`). Sin eso, con la lista blanca activa la suite
   entera del fichero se pondría roja por un motivo que no es el suyo.
2. **El valor por defecto no rompe los contratos existentes** (R24): los ~30 tests previos del fichero
   siguen verdes **sin pasar `allowed_commands`**, que es la prueba de que el defecto del constructor
   (y el del ajuste) permiten los criterios `python -c "..."`.
3. **`openapi.yaml` no se regeneró**: no se ejecutó `scripts/export_openapi.py` como parte del trabajo.
   El fichero está en el mismo estado que al empezar la feature (el `M` que muestra `git status` es de
   las features #9/#10, no de esta).
4. **El truncado se aplica al log ya compuesto**, incluido el sintético de un comando mudo; el tiempo
   límite (`asyncio.wait_for`) y los caminos de `OSError` no se tocan.
5. **Precondición cumplida**: la #10 (`presupuesto`) estaba `done` y verde al empezar (714 tests),
   así que `run_execution.py` y `test_run_execution.py` se ampliaron sobre su versión mergeada.
6. Los dos tests de layout que la spec congela (`test_execution_scope.py`, `test_http_contract.py`)
   **no se han tocado** (mtime anterior al inicio de esta sesión) y siguen verdes.

# Review — feature #11 `criterio-seguro`

**Veredicto:** APPROVED

> Revisión independiente contra `specs/criterio-seguro/{requirements,design,tasks}.md` (R1–R37,
> T1–T18), `docs/{architecture,conventions,tech_stack,specs}.md`, `CHECKPOINTS.md` y
> `progress/impl_criterio-seguro.md`. Todo lo de abajo se ha **reproducido a mano** (comandos
> ejecutados, tests leídos y sondas propias con los fakes del repositorio), no copiado del informe
> del implementer. No se ha editado ni una línea de código ni se ha hecho `git commit`.

## Verificación ejecutada (items 11 y 12 del encargo)

| Comando | Resultado |
|---|---|
| `./init.sh` | Verde: `757 passed, 1 warning`, `[OK] Entorno listo` |
| `pytest tests/ -q` | `757 passed in 3.04s` (714 de partida + 43 nuevos) |
| `pytest tests/execution/... tests/config/... tests/layout -v` | `133 passed` (incluye los 28 de la regla pura, 12 del verificador, 66 del caso de uso, 14 de ajustes, 13 de layout) |
| `ruff check src tests alembic` | `All checks passed!` |
| `alembic check` | `No new upgrade operations detected.` (**exit 0**) |
| `alembic heads` | `0005_presupuesto (head)` — **ninguna migración nueva** |
| `alembic upgrade head` | exit 0 |
| `openapi.yaml` sha256 | `e0f8696185b26aa4376e555b3a65261fc99ab89831d26ca9aeb240a20f476808` — **idéntico** al de partida documentado en `progress/current.md` |
| `openapi.yaml` vs `app.openapi()` en memoria | **byte a byte idénticos** (`yaml.dump` con los mismos parámetros que `scripts/export_openapi.py`); `grep -i "allowed_commands\|white_list\|lista blanca"` en `openapi.yaml` → **vacío** |
| Red en la suite | Ningún test sale a la red: los 8 `httpx.AsyncClient` de `tests/` usan `httpx.MockTransport` (verificado uno a uno) |
| Procesos en la suite | `grep -rn "create_subprocess" tests/ src/` → **solo** `shell_criterion_verifier.py:35`; `ShellCriterionVerifier` solo se importa en `tests/execution/test_infrastructure/test_shell_criterion_verifier.py` |

### Sondas propias (script fuera del repo, borrado después)

1. **R12 (caso fino).** `check_criterion('python3 -c "print(1)"', ["python"])` → `allowed=False`,
   motivo `el criterio no empieza por un intérprete permitido: python3 -c "print(1)"`. El simétrico
   (`python` con `["python3"]`) también rechaza. **Reproducido.**
2. **R3/R4/R24.** `parse_allowed_commands(Settings(_env_file=None).criterion_allowed_commands) ==
   list(DEFAULT_ALLOWED_COMMANDS) == ['python','python3','pytest','node','npm test','make']`; y
   `python -c "criterio de u1"` con la lista por defecto → `allowed=True`.
3. **R17–R22 con fakes que registran llamadas.** Contrato `u1=rm -rf /`, `u2→u1`, `u3→u2`:
   `verifier.calls == []`, `runner.contexts == []`, `artifact_statuses['src/u1.py'] == 'libre'`,
   `attempts == []`, `UnitRepaired/UnitEscalated/CriterionFailed == []`, `status == 'fallida'`,
   motivo con el comando. Contrato **sin dependencias** (aísla el rechazo): el agente recibe `u2` y
   `u3` y **no** `u1`, el verificador solo ve `u2`/`u3`, el artefacto de `u1` sigue `libre`, `u2`/`u3`
   `entregado`, y no se publica ningún `CriterionFailed`.
4. **R27–R30.** Con `max_log_chars=100`: log de 157 caracteres que empieza por `"x"*100`, contiene
   `TRUNCATION_MARK`, `50000` y `100`. Salida corta → `"corto"` sin marca. `max_log_chars=0` →
   `"x"*50000` sin marca. Log sintético con límite 5 → `'el cr\n...[salida truncada: 30 caracteres,
   se registran 5]'`.
5. **R15.** AST de `criterion_policy.py`: importa **solo** `collections.abc`, `dataclasses` y
   `coetus.shared.domain.exceptions`; sin `print(`.

## Trazabilidad requirements ↔ tests

- R1: [x] `tests/config/test_settings.py::TestCriterionAllowedCommands::test_reads_the_white_list_from_the_environment`; wiring en `src/coetus/main.py:95` (`allowed_commands=parse_allowed_commands(settings.criterion_allowed_commands)`)
- R2: [x] `test_criterion_policy.py::TestParseAllowedCommands::{test_splits_by_commas_and_trims_each_entry, test_discards_empty_entries, test_an_empty_setting_is_an_empty_list, test_keeps_a_multiword_entry}`
- R3: [x] `TestCheckCriterionAllowed::test_every_default_interpreter_is_allowed`; `TestCriterionAllowedCommands::test_defaults_to_the_sensible_list`; `test_run_execution.py::TestRunExecutionCriterionDefaultWhiteList::test_the_default_white_list_lets_the_existing_contracts_through`
- R4: [x] `TestCriterionAllowedCommands::test_defaults_to_the_sensible_list` (aserto literal de los seis); `TestParseAllowedCommands::test_the_default_setting_is_the_default_white_list` (`== list(DEFAULT_ALLOWED_COMMANDS)`); `TestCheckCriterionAllowed::test_every_default_interpreter_is_allowed`
- R5: [x] `TestCriterionAllowedCommands::test_env_example_declares_the_white_list` + bloque de `.env.example:63-72` con valor por defecto y el porqué (lo leí: explica el criterio lo escribe un modelo, el prefijo de varias palabras y que los contratos existentes son `python -c "..."`)
- R6: [x] `TestCheckCriterionAllowed` y `TestCheckCriterionRejected` entran por `check_criterion`; `TestCriterionPolicyIsPure::test_the_two_functions_are_synchronous`
- R7: [x] `TestCheckCriterionAllowed::test_a_command_that_starts_with_an_allowed_interpreter_is_allowed` (`allowed is True` y `reason == ""`); `::test_extra_spaces_and_tabs_do_not_change_the_decision`
- R8: [x] `TestCheckCriterionRejected::{test_a_dangerous_command_is_not_allowed, test_a_piped_download_is_not_allowed, test_an_absolute_path_interpreter_is_not_allowed}`; `TestRunExecutionCriterionNotAllowed::test_a_criterion_outside_the_white_list_fails_the_unit_without_verifying`
- R9: [x] `TestCheckCriterionRejected::test_the_reason_names_the_rejected_command` (aserto **exacto** `f"{CRITERION_NOT_ALLOWED_REASON}: rm -rf /"`); `TestRunExecutionCriterionNotAllowed::test_a_criterion_outside_the_white_list_fails_the_unit_without_verifying` (`UNSAFE_CRITERION in first.reason`)
- R10: [x] `TestCheckCriterionRejected::{test_an_empty_criterion_is_not_allowed_with_the_empty_reason, test_a_blank_criterion_is_not_allowed_with_the_empty_reason}` (`reason == EMPTY_CRITERION_REASON`)
- R11: [x] `TestCheckCriterionRejected::test_an_empty_white_list_allows_nothing` (`[]` → `allowed is False` y motivo de rechazo)
- R12: [x] `TestCheckCriterionHalfMatch::{test_python3_is_not_allowed_by_python, test_python_is_not_allowed_by_python3}` (+ sonda propia)
- R13: [x] `TestCheckCriterionHalfMatch::{test_a_multiword_prefix_allows_itself_and_more_arguments, test_a_multiword_prefix_does_not_allow_another_subcommand}` (`npm test`, `npm test --silent` sí; `npm install` no)
- R14: [x] `TestCheckCriterionEmptyEntries::{test_an_empty_entry_allows_nothing, test_a_trailing_comma_in_the_setting_allows_nothing}` (`""`, `"   "`, `["python", ""]`, `parse_allowed_commands("python,")`)
- R15: [x] `TestCriterionPolicyIsPure::test_the_module_imports_no_frameworks_and_no_processes` (pureza por `ast`: `sqlalchemy`, `httpx`, `structlog`, `logging`, `subprocess`); `tests/layout/test_execution_scope.py::test_execution_domain_and_application_do_not_import_network_or_processes`; sonda propia sobre el AST (solo `collections.abc`, `dataclasses`, kernel)
- R16: [x] `TestCriterionDecision::{test_the_decision_is_immutable (FrozenInstanceError), test_a_rejected_decision_without_a_reason_raises, test_a_rejected_decision_with_a_blank_reason_raises (ValidationError), test_allow_carries_no_reason, test_reject_carries_its_reason}`
- R17: [x] `TestRunExecutionCriterionNotAllowed::test_a_criterion_outside_the_white_list_fails_the_unit_without_verifying`; código en `run_execution.py:156-158`, **después** de la unidad ya entregada (154) y **antes** de dependencias (159), reserva (170) y agente/verificador
- R18: [x] (NO DEBE) el mismo test (`wiring.verifier.calls == []`); `TestRunExecutionCriterionDefaultWhiteList::test_the_default_white_list_rejects_a_naked_command` (`verifier.calls == []` sin pasar lista blanca)
- R19: [x] (NO DEBE) `test_a_rejected_criterion_costs_nothing_and_publishes_nothing` (`runner.contexts == []`); aislado en `test_the_plan_keeps_going_after_a_rejected_criterion` (`contexts == ["u2","u3"]`, **sin u1**), reproducido por mí
- R20: [x] (NO DEBE) `test_a_rejected_criterion_costs_nothing_and_publishes_nothing` (`artifact_statuses["src/u1.py"] == FREE_STATUS`); reproducido con el contrato sin dependencias (`u1` libre, `u2`/`u3` entregados)
- R21: [x] `test_a_criterion_outside_the_white_list_fails_the_unit_without_verifying` (`status == "fallida"`, motivo no vacío y con el comando)
- R22: [x] (NO DEBE) `test_a_rejected_criterion_costs_nothing_and_publishes_nothing` (`UnitRepaired == []`, `UnitEscalated == []`, `status == "fallida"` — no `"escalada"`); el otro test añade `attempts == []`
- R23: [x] `TestRunExecutionCriterionNotAllowed::test_the_plan_keeps_going_after_a_rejected_criterion` (`u2`/`u3` se piden, se verifican y se entregan; cierra `fallida`; 3 resultados)
- R24: [x] `TestRunExecutionCriterionDefaultWhiteList::test_the_default_white_list_lets_the_existing_contracts_through`; los **~30 tests previos** de `test_run_execution.py` siguen verdes **sin** pasar `allowed_commands`; `TestRunExecutionScope::test_needs_both_ports_and_a_commit_function` incluye `allowed_commands` en el conjunto exacto
- R25: [x] `TestExecutionCriterionMaxLogChars::test_reads_the_log_limit_from_the_environment`; wiring en `main.py:86`
- R26: [x] `TestExecutionCriterionMaxLogChars::test_env_example_declares_the_log_limit` (+ bloque `.env.example:74-77` con el `0` = sin límite y el 8000 por defecto)
- R27: [x] `test_shell_criterion_verifier.py::TestShellCriterionVerifierLogLimit::test_an_output_above_the_limit_is_truncated_with_its_mark` (`startswith("x"*100)`, `len(log) < 200`)
- R28: [x] el mismo (`TRUNCATION_MARK`, `"50000"` y `"100"` en el log); `::test_the_truncation_also_applies_to_the_synthetic_log` (`'el cr\n...[salida truncada: 30 caracteres, se registran 5]'`, sonda propia)
- R29: [x] `TestShellCriterionVerifierLogLimit::test_an_output_below_the_limit_is_logged_whole_and_without_the_mark` (`log == "corto"`, sin marca); los tests existentes de salida 0, salida ≠ 0, `stderr`, comando mudo y workspace siguen verdes sin cambios
- R30: [x] `TestShellCriterionVerifierLogLimit::test_a_limit_of_zero_does_not_truncate` (`log == "x"*50000`, sin marca)
- R31: [x] `TestShellCriterionVerifier::test_a_command_that_exceeds_the_time_limit_fails` (`log == CRITERION_TIMEOUT_LOG`); `asyncio.wait_for` intacto en `shell_criterion_verifier.py:44-47`
- R32: [x] (NO DEBE) `TestShellCriterionVerifier::{test_an_unknown_command_does_not_raise, test_a_missing_workspace_does_not_raise}` (`passed is False`, `log != ""`); los caminos de `OSError` (`_failed_to_run`) siguen ahí
- R33: [x] `tests/layout/test_execution_scope.py::{test_execution_domain_and_application_do_not_import_network_or_processes, test_execution_domain_and_application_do_not_shell_out_or_call_a_model, test_only_the_adapters_use_the_network_or_launch_processes}`; `test_run_execution.py::TestRunExecutionScope::test_does_not_import_network_or_processes`; `tests/layout/test_layer_dependencies.py` verdes
- R34: [x] (NO DEBE) `tests/layout/test_http_contract.py::{test_the_existing_http_contract_is_frozen, test_the_execution_routes_do_not_collide_with_the_existing_ones}` (13 tests de layout verdes, fichero **sin tocar**: mtime 01:50, anterior a la feature); `openapi.yaml` con el **mismo sha256** que al empezar e idéntico a `app.openapi()`; `grep` de la lista blanca en `presentation/` → vacío
- R35: [x] (NO DEBE) verificación por comando (precedente del review de la #10): `alembic check` → exit 0, `alembic heads` → `0005_presupuesto (head)`, `alembic upgrade head` → exit 0; `ls alembic/versions/` → las mismas cinco revisiones; sin modelos ni columnas nuevas
- R36: [x] `TestRunExecutionCriterionNotAllowed` y `TestRunExecutionCriterionDefaultWhiteList` con `FakeCriterionVerifier` (sin red, sin procesos); `test_only_the_adapters_use_the_network_or_launch_processes` (adaptadores con `subprocess` → `[]`) y `test_only_the_model_adapters_use_the_network`; `create_subprocess` solo en el adaptador y `ShellCriterionVerifier` solo en su test
- R37: [x] `tests/execution/test_domain/test_criterion_policy.py` — **28 tests** (verificado con `--collect-only`): permitido, no permitido, lista vacía, criterio vacío, coincidencia a medias, entradas vacías, prefijo de varias palabras, inmutable y pureza

**Los nueve `NO DEBE`** (R7 invertido no; los estrictos: R8, R14, R18, R19, R20, R22, R29, R30, R32)
quedan con test que los verifica de verdad: ninguno se apoya en un aserto de presencia; los de «no
llama / no reserva / no publica / no escala» son igualdades con colecciones vacías sobre fakes que
**sí** registrarían la llamada (`FakeCriterionVerifier.calls`, `FakeAgentRunner.contexts`,
`artifact_statuses`, `RecordingEventBus.of_type`).

## Tasks completas

T1–T18: [x] (leídas una a una en `specs/criterio-seguro/tasks.md`; ninguna en `[ ]`). Los nombres de
test que pide la spec existen: comprobé con `grep -rl "def <nombre>"` los **47** nombres citados en
`tasks.md`/`impl_criterio-seguro.md` (permitidos, rechazos, coincidencia a medias, entradas vacías,
truncado, ajustes, layout y caso de uso) → **ninguno falta**.

## Checkpoints

- C1: [x] `pytest tests/ -q` → `757 passed`, 0 fallos
- C2: [x] `./init.sh` → `[OK] Entorno listo`
- C3: [x] `grep -rn "print(" src/ --include=*.py` → sin resultados (y el test de pureza lo fija para el módulo nuevo)
- C4: [x] `grep -rn "TODO\|FIXME" src/ tests/` → sin resultados
- C5: [x] Sin temporales: `git status --short` solo muestra ficheros de features; `find` de `*.orig/*.bak/*.tmp/*.rej` → vacío; mi script de sondas vivió fuera del repo
- C6: [x] El dominio no importa `infrastructure/` ni `application/`: `test_layer_dependencies.py::test_domain_does_not_import_outer_layers` verde y AST del módulo nuevo (solo stdlib + kernel)
- C7: [x] `test_application_does_not_import_infrastructure` verde; `run_execution.py` sigue usando los puertos
- C8: [x] La regla nueva es un servicio de dominio del propio módulo; ningún import cruzado `tasks`↔`execution` (solo el `shared` kernel, que es su sitio)
- C9: [x] `CriterionDecision` es `@dataclass(frozen=True)` (VO), como pide el diseño
- C10: [x] No se añade ninguna excepción: se reutiliza `ValidationError` del kernel (`shared/domain/exceptions.py:9`), que hereda de `DomainException`
- C11: [x] No hay DTOs nuevos (el diseño lo prohíbe: el rechazo no fabrica un `CriterionResultDTO`)
- C12: [x] No hay commands ni queries nuevos
- C13: [x] No hay repositorios nuevos
- C14: [x] `snake_case` (`criterion_policy.py`, `check_criterion`, `parse_allowed_commands`), constantes en mayúsculas con prefijo del tema; sin adaptadores ni repos nuevos
- C15: [x] Sin DTOs nuevos
- C16: [x] Sin handlers nuevos
- C17: [x] El módulo nuevo no tiene logger; el adaptador sigue con `get_logger(__name__)` (sin logging nuevo)
- C18: [x] `criterion_policy.py` no importa `structlog` ni `logging` (AST + test de pureza); `tests/layout/test_layer_dependencies.py::test_domain_does_not_import_frameworks_or_logging` verde
- C19: [x] R1–R37 con al menos un test concreto (tabla de arriba; los que son «NO DEBE» de comando/migración se apoyan en los tests de layout + la verificación por comando, igual que en la #10)
- C20: [x] Todas las tasks `[x]`
- C21: [x] Mapa `R<n>` → test en `progress/impl_criterio-seguro.md` §2, contrastado línea a línea; **sin discrepancias** con lo que hay en `tests/`
- C22: [x] No aplica: la feature no añade modelos ni columnas (el motivo viaja en el `reason` y el log en el `criterion_log` que ya existían); `alembic check` = 0 lo confirma
- C23: [x] `alembic upgrade head` exit 0; `alembic check` exit 0
- C24: [x] No aplica: no se toca `routes.py` ni `schemas.py`, así que `openapi.yaml` no cambia — y lo comprobé: sha256 idéntico al de partida, idéntico a `app.openapi()`, y sin rastro de la lista blanca

## Comprobación de los puntos finos pedidos

1. **El caso fino de la lista blanca (R12).** La comparación es por **tokens completos**
   (`run_execution`/`criterion_policy.py:51-54`: `tokens[: len(prefix)] == prefix`, con `if prefix`),
   no por `startswith`. `python3` con `["python"]` → rechazado; `python` con `["python3"]` →
   rechazado. Reproducido a mano además del test.
2. **El valor por defecto no rompe lo existente (R3, R24).** El defecto del **ajuste**
   (`settings.py:23`) y el del **constructor** (`run_execution.py:95`) son la misma lista, y un test
   fija que `parse_allowed_commands(ajuste) == list(DEFAULT_ALLOWED_COMMANDS)`; los criterios
   `python -c "..."` siguen permitidos y llegan al verificador sin pasar `allowed_commands`. Contiene
   los seis de R4.
3. **La comprobación es antes de todo (R17–R20).** En `run_execution.py:156-158`, **antes** de
   dependencias, reserva, agente y verificador. Con fakes que registran llamadas: verificador `[]`,
   agente `[]` (o solo `u2`/`u3` cuando el contrato no encadena dependencias), artefacto `libre`,
   `attempts == []`. Un rechazo **no gasta token ni reserva nada**.
4. **No reintenta ni escala (R22) y el plan sigue (R23).** Sin `UnitRepaired` ni `UnitEscalated`, la
   unidad queda `fallida` (no `escalada`) y el bucle de `execute` no corta (solo corta en escalada);
   con `u1` rechazada, `u2`/`u3` se piden, se verifican y se entregan. El motivo **nombra el comando**
   (R9).
5. **Truncado (R27–R30).** `_truncated` se aplica al log **ya compuesto** en `_result`
   (`shell_criterion_verifier.py:76-92`), así que también acota el log sintético del comando mudo;
   con límite recorta a los primeros N caracteres y añade `...[salida truncada: <total> caracteres,
   se registran <N>]`; con `0` no trunca.
6. **El verificador sigue sin lanzar (R32) y con tiempo límite (R31).** `asyncio.wait_for` y los dos
   caminos de `OSError` (`_failed_to_run`) intactos; los tres tests del tiempo límite, comando
   inexistente y workspace ausente pasan sin cambios.
7. **La regla es pura (R15) y vive donde debe.** `criterion_policy.py` está en
   `execution/domain/services/` e importa solo `collections.abc`, `dataclasses` y el kernel (sin IO,
   sin procesos, sin logger, sin BD); la **comprobación** se llama desde
   `execution/application/tasks/run_execution.py`, no desde el dominio ni desde el adaptador, y
   `presentation/` no se toca.
8. **Contrato y esquema.** `openapi.yaml` no cambia (sha256 idéntico y contenido idéntico al que
   genera la app hoy) y no hay migración (`alembic check` = 0, `heads` = `0005_presupuesto`).
9. **Trazabilidad dura.** R1–R37 con test existente y asertos leídos (arriba); los «NO DEBE» con
   asertos de ausencia reales.
10. **Tasks y nombres.** T1–T18 en `[x]`; los 47 nombres de test citados existen.
11. **Ejecutado por mí:** `./init.sh`, `pytest tests/ -v`, `ruff check src tests alembic`,
    `alembic check` (+ `upgrade head` y `heads`).
12. **Sin red y sin procesos de más.** Ningún test sale a la red (los 8 clientes `httpx` usan
    `MockTransport`); el único test que lanza procesos es el del adaptador del verificador
    (`create_subprocess` solo en `shell_criterion_verifier.py:35`).

## Hallazgos (no bloquean)

1. **`tests/layout/test_execution_scope.py` sale como modificado en `git status`**, pero el cambio
   (`assert network == ["llm_agent_runner.py", "llm_contract_drafter.py"]`) es de la **#9** y su
   mtime (21:22) es **anterior** al inicio de esta feature (spec 21:29, código 21:39). Respecto a la
   #11 el fichero está **sin tocar**: T15 se cumple.
2. **`openapi.yaml` tiene mtime 21:42:14, posterior al informe del implementer** (21:41:51), lo que
   sugeriría una regeneración. No hay daño: su contenido es **byte a byte** el que produce
   `app.openapi()` hoy, no contiene nada de la #11 (`grep` de la lista blanca → vacío) y su sha256
   coincide con el valor de partida registrado en `progress/current.md`. El diff contra `HEAD`
   (`+182`, **0 eliminaciones**) es de la #9 (ruta `/api/v1/contracts/draft`) y de la #10 (campos de
   tokens). R34 se cumple; lo dejo anotado por si el implementer tocó el script sin necesidad
   (T17 pedía no ejecutarlo).
3. **Dos de los tests del rechazo encadenan dependencias** (`u2→u1`, `u3→u2`), así que sus asertos
   `runner.contexts == []` y `artifact_statuses[...] == FREE_STATUS` también se satisfarían por el
   bloqueo de dependencia. No es un defecto: `test_the_plan_keeps_going_after_a_rejected_criterion`
   usa un contrato **sin** dependencias y ahí se ve aislado que el agente recibe `u2`/`u3` y **no**
   `u1` (lo reproduje). R19/R20/R22 quedan cubiertos de verdad.
4. **El motivo del rechazo normaliza los espacios** (`' '.join(tokens)` en
   `criterion_policy.py:55`), así que no reproduce la separación original del comando. Ningún
   requirement pide lo contrario y el aserto exacto del test usa un comando sin espacios de más.
5. **Entorno, no defecto:** como en la #10, `alembic` y `scripts/export_openapi.py` necesitan
   `.venv/bin/python` (el intérprete global no tiene `asyncpg`); `./init.sh` y la suite corren con
   SQLite y salen verdes.

## Cambios requeridos

Ninguno.

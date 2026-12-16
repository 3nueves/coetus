# Implementación — Feature #15 `ab-composicion`

## Estado

Implementada y verificada, **pendiente de reviewer**. La feature **no toca el producto**: todo lo
nuevo vive en `scripts/ab_composicion/` y `tests/scripts/`.

**Segunda vuelta:** el reviewer pidió cambios (veredicto en `progress/review_ab-composicion.md`) y
los cuatro puntos de *Cambios requeridos* están aplicados y probados (ver «Cambios pedidos por el
reviewer (aplicados)»).

**Cuarta vuelta:** el leader leyó el informe y el veredicto se había dado la vuelta (ganaba el
agente solo en todo). Su hipótesis: las seis tareas son demasiado pequeñas. Se ha añadido una
**tarea grande** (8 unidades interdependientes + criterio de extremo a extremo), se ha
relanzado el experimento y el informe ahora **separa el resultado por tamaño**. La hipótesis
**no se confirma**: en la tarea grande empatan (los dos fallan la barra). Ver «Cuarta vuelta».

**Tercera vuelta:** el leader ejecutó T21 (el experimento completo) y el resultado salió
**contaminado**: 4 de los 6 fallos del modo de un solo agente —y 2 del de equipo— no eran de
composición, sino de **rutas** (el agente se inventaba una carpeta `src/`). Se ha quitado esa
ambigüedad en el contexto de **los dos** modos, se ha relanzado el experimento completo
(`--repeats 2`) y **T21 queda `[x]`** con el informe real en `progress/`.

## T21: el experimento completo, relanzado (muestra con la tarea grande)

T21 pedía **el experimento entero** dejando su resultado real en `progress/ab_composicion.{md,json}`.
Está hecha y cerrada; el informe vigente es el de la **cuarta vuelta** (con la tarea grande):

| Qué | Valor |
|---|---|
| Comando | `python -m scripts.ab_composicion --repeats 2` |
| Fecha | 2026-12-15, 21:37 UTC |
| Modelo | `openai/gpt-4o-mini` vía OpenRouter (`json_schema`, `temperature: 0`) |
| Ejecuciones | 7 tareas × 2 repeticiones × 2 modos = **28** |
| Gasto | 42 827 tokens → **0.006425 USD** |
| Tiempo de reloj | 3:01 |
| Resultado real (sin retocar) | **Gana el agente solo: 6 de 7 tareas, frente a 4 de 7 del equipo** |

Agregado por modo (medias por ejecución):

| Modo | Tareas pasadas | Ejecuciones pasadas | Intentos | Reintentos | Tokens | Coste | Tiempo (s) |
|---|---|---|---|---|---|---|---|
| `single_agent` | **6/7** | 12/14 | 1.214 | 0.214 | 1203.6 | 0.000181 | 6.73 |
| `team_contract` | **4/7** | 8/14 | 3.143 | 0.643 | 1855.4 | 0.000278 | 6.238 |

**Por tamaño** (lo que pide el encargo): las seis tareas pequeñas dan **agente solo 6/6 frente a
equipo 4/6**; la tarea grande (**`gestor`**, 8 unidades) **empatan: 0 de 1 cada uno**, los dos
modos fallan la barra de extremo a extremo. **La hipótesis del leader no se confirma en esta
muestra**: con las rutas inequívocas y el techo de reintentos escalado, el equipo no gana la tarea
grande.

Cómo falla cada modo en la tarea grande (esto es resultado, no avería):

- **Modo (a)**, con el enunciado completo de los ocho ficheros en una sola llamada: escribió los 8
  ficheros en las dos repeticiones (4760 tokens cada una) y **la barra de extremo a extremo falló
  por dos bugs propios distintos**: en la repetición 1, `servicio.py` llamaba a `resumen` sin
  importarlo (`NameError: name 'resumen' is not defined`); en la repetición 2, `informe.py` comparaba
  `None < 'hoy'` (`TypeError`). Los dos modos gastan más en esta tarea que en todas las pequeñas
  juntas.
- **Modo (b)**, repetición 1: **entregó las ocho unidades** (u1–u8, con `u5` y `u7` necesitando
  reintentos) y aun así **la barra de extremo a extremo falló**, en la última comprobación
  (`'vencidas' in s.resumen().lower()`): el flujo completo funcionaba salvo la línea de vencidas del
  resumen de la fachada. Es exactamente el fenómeno que el experimento quiere medir: **cada unidad
  pasa su criterio y el sistema no cumple la barra**.
- **Modo (b)**, repetición 2: `u5` (`informe.py`) escaló tras agotar sus dos reintentos y la cadena
  se paró ahí (`servicio.py` y `cli.py` nunca se escribieron), así que la barra falló por
  `ModuleNotFoundError: No module named 'servicio'`.
- **Ningún fallo por rutas** en las 28 ejecuciones: los ficheros son exactamente los que declaraba
  el contrato.

Histórico (tercera vuelta, muestra de seis tareas pequeñas, 21:22 UTC): 24 ejecuciones, 19 020
tokens, 0.002852 USD, **gana el agente solo 6/6 frente a 4/6**. Incidencias de aquella pasada:

- **`iban` (equipo):** la unidad entregó su criterio (`normalizar_iban`) y **la barra común falló**
  igual en las dos repeticiones, en el segundo criterio (`iban_valido`, el módulo 97). Es la
  asimetría declarada en el diseño §2: las unidades solo ven **su** criterio, no la barra común, así
  que una unidad puede entregarse con la tarea fallando.
- **`csv` (equipo):** la unidad `u3` escaló tras agotar sus reintentos (3 intentos: original
  → N1 → N2 con otro agente) y la barra común falló. El agente solo la pasó a la primera.
- **Ningún fallo por rutas**: los 24 workspaces tienen los ficheros exactos que declaraba el
  contrato. La contaminación de rutas desapareció.

## La ejecución real (histórico: la validación de una tarea y la primera pasada contaminada)

| Qué | Valor |
|---|---|
| Fecha | 2026-12-15, 21:08 UTC (validación de una tarea), 22:15 UTC (tras los cambios del reviewer) y 21:18 UTC (la pasada contaminada del leader) |
| Modelo | `openai/gpt-4o-mini` vía OpenRouter (`json_schema`, `temperature: 0`) |
| Precio del millón de tokens | 0.15 |
| Presupuesto de reintentos | 2 (por unidad y global, como fija el diseño) |
| Comando | `python -m scripts.ab_composicion --tasks calculadora --workspaces-dir <tmp>` |
| Coste del modo de equipo | 1188 tokens → 0.000178 USD |
| Coste del modo de un solo agente | 0 tokens → 0 USD (la llamada falló: ver el aviso del informe) |
| Tiempo de pared | 2.237 s (a) y 5.921 s (b) |

Resultado de aquella validación de una tarea: **gana el equipo con contrato**, 1 de 1 frente a 0 de 1.
Su incidencia fue la que destapó el problema de fondo:

- **Modo (a) falló por la ruta que eligió el modelo**: para `calculadora` escribió
  `src/sumar_restar.py`, y el runner del producto rechaza un artefacto que la unidad no posee
  (`la unidad calculadora-completa no posee el artefacto src/sumar_restar.py`). El modo registró
  el intento fallido con su motivo y **no reintentó** (R12, la política del producto). La llamada
  al modelo **sí se hizo** y su uso se calculó antes de perderse en la comprobación de propiedad:
  de ahí los 0 tokens. El informe ahora lo dice en la fila (aviso de 0 tokens con intentos) y en
  el detalle.

## Tercera vuelta: la ambigüedad de rutas (y cómo se quitó)

**El problema, medido.** En la pasada contaminada (6 tareas × 2 repeticiones), de los **6 fallos del
modo de un solo agente, 4** eran el mismo: el agente escribía `src/sumar_restar.py`, `src/estadisticas.py`,
`src/auth.py` o `src/parser.py` en vez de los ficheros en la raíz que declaraba el contrato. El modo
de equipo pisó lo mismo dos veces (`notas` y `csv`). La variable dominante pasaba a ser **la
convención de rutas**, no la composición: el titular «el equipo gana 3 a 1» era real pero **no
demostraba** lo que el experimento quiere medir.

**Lo que se hizo** (solo en el experimento, **sin tocar el producto** —ni el adaptador, ni el
contrato, ni `AgentContext.assert_can_write`, que sigue rechazando lo que no es de la unidad):

- `fixtures.py` gana la constante `WORKSPACE_PATH_RULE` y el helper
  `with_path_rule(title, artifacts)`: «Escribe EXACTAMENTE los ficheros de la lista, con esas rutas
  tal cual: son relativas a la raíz del workspace y no llevan ninguna carpeta delante (nada de
  `src/`, ni de subcarpetas). Cualquier otra ruta se rechaza y la ejecución falla.»
- El **título** de la unidad es el único campo de texto libre que el agente ve en su contexto (el
  criterio es un comando y no se puede tocar; el producto no se toca), así que la regla va ahí: el
  modo de un solo agente la pone en el contexto de la tarea entera (`_whole_task_context`) y el de
  equipo en el título de **cada** unidad del contrato (`_unit_drafts`). **El mismo helper para los
  dos**, así que la regla es literalmente la misma.
- **Por qué no es hacer trampa**: la ambigüedad no tiene nada que ver con la composición. Los dos
  modos reciben exactamente la misma regla y el mismo tipo de lista (en (a) todos los ficheros de la
  tarea, en (b) los suyos), y la restricción sigue siendo **más laxa** para (a), como dice el diseño
  §2. Lo único que cambia es que el agente ya no puede fallar por una convención que nadie le dijo.
- La regla se declara en el informe («La ruta de los ficheros es la misma regla para los dos modos»)
  y se añade un **décimo límite** a `NOT_CONCLUDED` que dice qué se estaba midiendo de más y qué se
  hizo para quitarlo.

Tests que lo fijan (3 nuevos + 1 actualizado): `single::test_the_context_says_the_exact_paths_of_the_task`,
`team::test_the_contract_says_the_exact_paths_of_every_unit`,
`team::test_the_two_modes_receive_the_same_path_rule` (la simetría: la misma regla en los dos modos) y
`report::test_the_report_declares_the_path_rule_of_the_two_modes`.

## Cuarta vuelta: la tarea grande (y qué se tocó para que la comparación valga)

El leader leyó el informe de la tercera vuelta y **el veredicto se había dado la vuelta**: con las
rutas inequívocas, ganaba el agente solo en todo. Su hipótesis: **las seis tareas son demasiado
pequeñas** (1–3 unidades), así que un solo agente cabe entero y no necesita coordinación; el
problema que el producto dice atacar es el del contexto **demasiado grande**. Encargo: añadir una
tarea grande de verdad, relanzar y separar el resultado por tamaño.

**1. La tarea grande (`gestor`, `size="grande"`).** Un gestor de tareas en memoria de **8 unidades
interdependientes** en árbol (`u1 modelos.py` → `u2 validacion.py` → `u3 almacen.py` →
`{u4 filtros.py, u5 informe.py, u6 exportador.py}` → `u7 servicio.py` → `u8 cli.py`), cada una con
**su** criterio (nivel, artefactos, dependencias) y **11 interfaces** declaradas, más **un criterio
de extremo a extremo** que recorre el flujo completo desde la fachada (`servicio` + `filtros` +
`exportador`): alta, listado, filtro por prioridad, exportación a JSON, completar y resumen. Es
donde un solo agente tendría que producir ocho ficheros coherentes **en una sola llamada**. Las seis
tareas pequeñas **se mantienen** para poder comparar.

**2. Los criterios son satisfacibles (comprobado antes de gastar).** Escribí una implementación de
referencia de los ocho ficheros **fuera del repositorio**
(`…/T/opencode/ab-gestor-referencia/`) y pasé los **9 criterios** (8 de unidad + el de extremo a
extremo) contra ella con el verificador real: **los 9 pasan**. Así la barra mide al modelo, no un
error mío en los comandos.

**3. Las interfaces de la tarea grande se completaron.** La primera pasada mostró que el modo (b)
fallaba en la fachada porque las firmas que yo había declarado eran demasiado finas
(`"Servicio.agregar/completar/pendientes/resumen/exportar"` no dice los parámetros ni los tipos de
vuelta). Como el **contrato es el único canal** que la unidad tiene sobre sus vecinas, una firma
vacía no mide composición: mide adivinación. Ahora cada firma declara parámetros, tipos de vuelta y
los valores del dominio (`Tarea(id, titulo, prioridad en alta|media|baja, estado en
pendiente|hecha, vencimiento ISO o None)`), al mismo nivel de detalle que las interfaces de las
tareas pequeñas (`media(notas) -> float`). No se le da a la unidad nada que el producto no le dé:
sigue viendo **solo su unidad, sus artefactos, sus interfaces y su criterio**.

**4. El techo global de reintentos escala con la tarea.** El diseño fijaba
`repair_global_budget = repair_budget` razonando «con tres unidades como mucho, el presupuesto por
unidad es el que manda». Con ocho unidades ese techo fijo de 2 **corta la política del propio
producto a mitad** y decide el resultado por una variable que no es la composición (la primera
pasada con la tarea grande escaló por eso). Ahora es `max(6, 2 × unidades)`: un seguro, con el valor
por defecto del producto (6) como suelo. El presupuesto **por unidad sigue siendo 2** y es el que
manda (la escalada de la tarea grande ya sale con `la unidad agotó sus reintentos`, no con el techo
global). El modo de un solo agente no tiene techo global y su política no cambia.

**5. El informe separa por tamaño.** La cabecera dice que la muestra tiene tareas pequeñas y una
grande; hay una sección **«Resultado por tamaño de tarea»** con el agregado de cada tamaño y la
frase que sale de aplicar **la misma regla declarada** a ese subconjunto, y el JSON lleva
`tasks[].size` y `by_size` (tareas, unidades, veredicto y agregado por modo). La sección dice en
voz alta cuál es la comparación que importa (la grande). El veredicto principal sigue siendo el de
todas las tareas juntas (R29).

**6. Tests nuevos** (3): `fixtures::test_the_sample_adds_one_big_task_of_interdependent_units`
(8–10 unidades, un solo nodo raíz, criterio de extremo a extremo que no es el de ninguna unidad),
`report::test_the_report_separates_the_result_by_size` y
`team::test_the_global_repair_ceiling_does_not_cut_a_task_with_many_units` (una tarea cuyas tres
unidades necesitan un reintento cada una se entrega entera; con el techo fijo de 2 habría escalado).

**Lo que sigue sin tocarse:** el producto (ni el adaptador, ni el contrato, ni la comprobación de
propiedad), los criterios de las seis tareas pequeñas, la barra común para los dos modos, el
veredicto derivado y la honestidad del resultado. **La hipótesis no se confirma**: en la tarea
grande empatan (0 de 1 cada uno).

**Nota para el reviewer (hueco conocido, no silencioso):** el informe muestra, de cada unidad, su
agente, su estado, sus intentos y su motivo, y el log de la **barra** cuando falla; **no** muestra el
log del criterio **de la unidad** (por qué `u5` falló sus tres intentos). Exponerlo es un cambio
pequeño (`UnitMeasurement.log`, que ya existe en el producto dentro de `UnitAttemptDTO`) pero
obligaría a otro relanzamiento para que `progress/ab_composicion.md` lo muestre; no se ha hecho para
no gastar otra pasada sin que lo pidan.

## Cambios pedidos por el reviewer (aplicados)

Los cinco puntos de *Cambios requeridos* de `progress/review_ab-composicion.md`:

1. **El informe legible explica cada fallo (R27, R33).** `render_markdown` tiene ahora una columna
   **Motivo del fallo** en la tabla (el motivo de las ejecuciones y, si no lo hay, el de las
   unidades; con un aviso cuando la tarea falló y no hay motivo que lo explique) y una sección
   **Detalle por tarea y modo** con, por ejecución: resultado, intentos, reintentos, tokens, coste,
   tiempo y ficheros escritos; el motivo; el resultado de **cada criterio con el log del que
   falló** (acotado a 400 caracteres); y —en el modo de equipo— el **estado, el agente, los
   intentos y el motivo de cada unidad**. El dato ya existía en la medida: solo se había dejado de
   pintar.
2. **Celda «Criterios pasados» arreglada.** Ahora es una sola cifra **del modo de esa fila**
   (`_criteria_cell(arm, total)`) y dice **`sin ejecutar`** cuando la ejecución no llegó a juzgarse
   (el caso del modo (a) que aborta antes del juicio), en vez de un `0.0/1` que parecía un fallo.
   Con repeticiones mixtas lo aclara: `1.0/1 (sin ejecutar en 1 de 2)`.
3. **Aviso de que un `0.0` de tokens puede ser una llamada pagada.** Hay una **nota** bajo la tabla
   y un **`Aviso`** en cada ejecución con intentos y 0 tokens, que dice que la llamada se hizo, que
   el adaptador calcula su uso y lo pierde si la respuesta trae un artefacto no declarado, y que
   ese gasto no está en la medida. **No** se ha tocado el adaptador del producto (medir ese uso es
   una decisión de diseño de otra feature). El límite nº 8 se deja **palabra por palabra** como
   manda el diseño §13; la advertencia va en la fila, que es donde el número engañaba.
4. **Constante duplicada borrada.** `MARKDOWN_NAME` / `JSON_NAME` quedan definidas una sola vez.
5. **T21 cerrada** en la tercera vuelta: el experimento completo se ha relanzado (`--repeats 2`) y
   su informe real está en `progress/ab_composicion.{md,json}` (ver «T21: el experimento completo,
   relanzado y sin contaminar»).

Tests nuevos que fijan los arreglos (6, en `report`):
`test_the_report_explains_the_reason_of_a_failed_run`,
`test_the_report_shows_the_state_attempts_and_reason_of_every_unit`,
`test_the_report_says_a_criterion_was_not_executed_when_the_run_did_not_judge`,
`test_the_criteria_cell_shows_the_numbers_of_its_own_mode`,
`test_the_report_warns_when_a_run_spent_no_tokens_with_an_attempt`,
`test_the_criteria_cell_marks_the_repetitions_that_did_not_judge`.

## Mapa de trazabilidad `R<n>` → test

Ficheros de test nuevos (todos bajo `tests/scripts/`):

| Alias | Fichero |
|---|---|
| `fixtures` | `test_ab_composicion_fixtures.py` |
| `single` | `test_ab_composicion_single_agent.py` |
| `team` | `test_ab_composicion_team_contract.py` |
| `report` | `test_ab_composicion_report.py` |
| `cli` | `test_ab_composicion_cli.py` |
| `scope` | `test_ab_composicion_scope.py` |

| R | Test que lo fija |
|---|---|
| R1 | `cli::test_the_command_runs_every_task_of_the_fixture_in_the_two_modes`, `cli::test_the_command_writes_the_report_where_it_is_told` (`DEFAULT_REPORT_DIR == progress`) |
| R2 | `cli::test_the_command_limits_the_run_to_the_requested_tasks`, `cli::test_the_command_rejects_an_unknown_task_id` |
| R3 | `cli::test_the_command_repeats_every_task_the_requested_times` |
| R4 | `cli::test_the_command_writes_the_report_where_it_is_told` |
| R5 | `cli::test_the_default_database_is_sqlite_in_memory`, `team::test_stores_the_contract_and_the_execution_in_the_in_memory_database`, `scope::test_the_experiment_does_not_wire_the_api` |
| R6 | `team::test_the_two_modes_use_different_workspaces`, `single::test_the_agent_writes_in_its_own_workspace`, `cli::test_the_command_repeats_every_task_the_requested_times` |
| R7 | `single::test_gives_the_agent_the_whole_task_and_every_file_of_the_task`, `single::test_the_context_says_the_exact_paths_of_the_task`, `single::test_the_single_agent_has_no_declared_interfaces` |
| R8 | `single::test_the_single_agent_is_the_one_the_composition_assigns_to_hard`, `team::test_a_task_without_units_outside_the_hard_level_works` |
| R9 | `single::test_retries_with_the_criterion_log_in_the_context` |
| R10 | `single::test_stops_with_its_reason_when_the_policy_would_change_the_agent` |
| R11 | `single::test_stops_with_the_budget_reason_when_the_budget_is_exhausted` |
| R12 | `single::test_a_failed_agent_call_is_recorded_and_not_retried` |
| R13 | `team::test_composes_the_team_with_the_pure_composition`, `scope::test_the_experiment_reuses_the_product_pieces` |
| R14 | `team::test_builds_the_contract_of_the_fixture`, `team::test_the_contract_says_the_exact_paths_of_every_unit`, `fixtures::test_every_task_builds_a_valid_contract` (incluye la tarea grande con sus 11 interfaces) |
| R15 | `team::test_assigns_every_unit_to_the_member_that_covers_its_level`, `fixtures::test_every_task_composes_a_team_that_covers_its_units` |
| R16 | `fixtures::test_a_task_whose_level_is_not_covered_stops_with_its_name_and_level` |
| R17 | `team::test_runs_the_contract_with_the_product_execution_task`, `team::test_stores_the_contract_and_the_execution_in_the_in_memory_database`, `team::test_the_global_repair_ceiling_does_not_cut_a_task_with_many_units` |
| R18 | `single::test_judges_the_task_with_the_criteria_of_the_task`, `team::test_judges_the_task_with_the_criteria_of_the_task` |
| R19 | `team::test_judges_the_task_with_the_criteria_of_the_task`, `cli::test_the_default_wiring_uses_the_real_adapters` |
| R20 | `cli::test_the_default_wiring_uses_the_real_adapters` (los dos modos reciben el mismo `runner` en `Experiment.run`) |
| R21 | `scope::test_the_experiment_does_not_call_the_classifier` |
| R22 | `single::test_records_the_attempts_the_retries_the_tokens_the_cost_and_the_time`, `team::test_records_each_unit_status_attempts_and_reason`, `report::test_the_json_has_the_numbers_of_every_run_and_unit` |
| R23 | `single::test_records_the_attempts_the_retries_the_tokens_the_cost_and_the_time`, `team::test_records_the_tokens_the_cost_and_the_time`, `report::test_the_json_has_the_numbers_of_every_run_and_unit` |
| R24 | `single::test_records_the_attempts_the_retries_the_tokens_the_cost_and_the_time` (reloj inyectado), `team::test_records_the_tokens_the_cost_and_the_time` |
| R25 | `single::test_records_the_result_of_every_criterion`, `report::test_the_json_has_the_numbers_of_every_run_and_unit` |
| R26 | `team::test_records_each_unit_status_attempts_and_reason`, `team::test_runs_the_contract_with_the_product_execution_task` |
| R27 | `report::test_writes_the_markdown_and_the_json_in_the_given_directory`, `report::test_the_report_has_the_detail_per_task_and_the_aggregate`, `report::test_the_json_has_the_numbers_of_every_run_and_unit`, `report::test_the_report_explains_the_reason_of_a_failed_run`, `report::test_the_report_shows_the_state_attempts_and_reason_of_every_unit`, `report::test_the_report_says_a_criterion_was_not_executed_when_the_run_did_not_judge`, `report::test_the_criteria_cell_marks_the_repetitions_that_did_not_judge`, `report::test_the_report_declares_the_path_rule_of_the_two_modes`, `report::test_the_report_separates_the_result_by_size` |
| R28 | `report::test_the_report_declares_the_model_the_format_the_fixtures_version_the_price_the_budget_the_time_the_workspaces_and_the_criteria`, `cli::test_the_default_wiring_takes_the_model_from_the_settings` |
| R29 | `report::test_the_verdict_says_the_team_wins_when_it_passes_more_tasks`, `report::test_the_verdict_is_derived_from_the_numbers_and_not_written_by_hand` |
| R30 | `report::test_the_verdict_says_they_tie_when_both_pass_the_same_tasks` |
| R31 | `report::test_the_verdict_says_the_single_agent_wins_when_it_passes_more_tasks` |
| R32 | `report::test_a_task_counts_as_passed_only_if_every_repetition_passes` |
| R33 | `report::test_the_report_has_the_detail_per_task_and_the_aggregate`, `report::test_the_criteria_cell_shows_the_numbers_of_its_own_mode`, `report::test_the_report_warns_when_a_run_spent_no_tokens_with_an_attempt`, `team::test_the_two_modes_receive_the_same_path_rule`, `report::test_the_report_separates_the_result_by_size` |
| R34 | `report::test_the_report_declares_what_the_experiment_cannot_conclude` (10 límites), `report::test_the_report_declares_the_path_rule_of_the_two_modes` |
| R35 | `fixtures::test_the_sample_has_six_tasks_of_varied_difficulty` (las seis pequeñas), `fixtures::test_the_sample_adds_one_big_task_of_interdependent_units` (la grande, con su criterio de extremo a extremo), `fixtures::test_every_task_declares_units_with_artifacts_dependencies_and_a_criterion`, `fixtures::test_the_files_of_a_task_are_the_union_of_its_units` |
| R36 | `fixtures::test_every_criterion_starts_with_an_allowed_interpreter` |
| R37 | `scope::test_the_experiment_does_not_wire_the_api` + verificación de T22/T24/T25 (suite completa, `alembic check`, layout del contrato HTTP) |
| R38 | `scope::test_the_tests_of_the_experiment_do_not_use_the_network_or_processes` |
| R39 | `scope::test_the_experiment_reuses_the_product_pieces`, `scope::test_the_experiment_does_not_reimplement_the_affinity` |

## Verificación (T22–T25)

| Comprobación | Resultado |
|---|---|
| `./init.sh` | **verde**: 853 tests pasan, entorno listo |
| Suite de partida → final | 788 → **853** tests (65 nuevos en `tests/scripts/`), **ningún** test existente tocado |
| `ruff check src tests alembic scripts/ab_composicion` | limpio |
| `ruff check scripts` | 2 avisos `E402` **preexistentes** en `scripts/export_openapi.py` (no se ha tocado: es de otra feature) |
| `alembic check` | `No new upgrade operations detected` (0) |
| `git status --short alembic/versions/` | solo `?? 0005_presupuesto.py`, **ajeno a esta feature** (mtime 21:30, anterior a la primera escritura de esta sesión, 22:04; es de la feature del presupuesto) |
| `git diff openapi.yaml` | **no** vacío, pero **ajeno**: el diff es la ruta `/api/v1/contracts/draft` (feature del contrato asistido). Su md5 (`13e108bb6a965b1f3962eec842da0e69`) es **el mismo** que el reviewer dejó antes y después de su verificación: el fichero no ha cambiado |
| `tests/layout/` | 16 tests verdes sin tocarlos |
| Nada del producto tocado | `find src tests alembic -newermt 22:11` (sin `tests/scripts/`) → vacío |

## Decisiones que se desvían del diseño (y por qué)

1. **`build_experiment` es `async`** (el diseño lo dibuja `def`). T4 exige que
   `create_in_memory_database()` sea `async` y T13 pide que el cableado la use, así que el cableado
   tiene que poder esperarla. Todo lo demás del cableado es igual que en el diseño (§11).
2. **`run_single_agent` recibe `price_per_million_tokens` y `timer` como parámetros opcionales**
   (T6 no los lista). Sin el precio, R23 no se puede cumplir en el modo (a): el coste es una medida
   de ese modo. El reloj inyectable es lo que permite fijar el tiempo en los tests; T10 dice que el
   experimento mide el tiempo con su `timer`, y así lo pasa a los dos modos.
3. **`run_team_contract` recibe `timer` como parámetro opcional** (T9 no lo lista), por el mismo
   motivo: el tiempo de pared del modo lo mide el modo, con el reloj que le pasa el experimento.
4. **`_RecordingRunner` en `team_contract.py`**: el diseño (§9) pide que `files` en el modo (b) sean
   los `written_paths` de los intentos, pero el DTO del producto (`UnitAttemptDTO`) no los expone.
   Se resuelve con un observador transparente que delega en el `runner` recibido y anota lo que
   escribió; el producto ejecuta exactamente igual (mismo adaptador, R20) y el informe puede decir
   qué ficheros escribió cada unidad.
5. **`create_in_memory_database()` crea también el esquema** (además de motor y factoría), como dice
   la docstring del diseño §6; `create_schema(engine)` queda pública y es idempotente para los tests
   y para el cableado.
6. **T20 frente a T19 (contradicción del spec)**: T20 pide que ningún fichero de `tests/scripts/`
   importe `LlmAgentRunner` ni `ShellCriterionVerifier`, pero T19 pide un test con `isinstance` de
   esos dos adaptadores. Se resuelve a favor de R38 (que es el requirement): el test de alcance
   prohíbe importar `httpx` y `subprocess` y prohíbe **construir o ejecutar** los adaptadores reales
   en cualquier test; el único contacto es el `isinstance` del cableado, que no los ejecuta.
7. **El motivo de la escalada del modo (b) es el techo global**, no el de la unidad: el diseño fija
   `repair_global_budget = repair_budget`, así que con el presupuesto agotado salta antes la regla
   global (`la ejecución agotó su techo de reintentos`). El experimento registra el motivo del
   producto tal cual (R26) y no lo reinterpreta.
8. **`ruff check scripts`** sigue con los 2 `E402` preexistentes de `scripts/export_openapi.py`
   (mismo patrón de `sys.path` que el `__main__.py` del experimento, que sí lleva su `# noqa: E402`).
   No se ha tocado ese fichero: es de otra feature.
9. **La regla de rutas va en el título de la unidad** (tercera vuelta, por indicación del leader).
   El contexto del agente no tiene otro campo de texto libre: el criterio es un comando que ejecuta
   el verificador y los artefactos son las rutas del contrato (no se pueden reescribir sin cambiar
   el contrato y los criterios). Consecuencia concreta: el **título** de las unidades del contrato ya
   no es literalmente el de la fixture, sino el de la fixture **más** la regla de rutas
   (`with_path_rule`); sus ids, artefactos, dependencias, agentes y criterios siguen siendo los de
   la fixture tal cual. Es lo que pide R14 en lo que importa y lo que quita la ambigüedad que
   dominaba el resultado.
10. **`NOT_CONCLUDED` tiene diez límites, no los nueve del diseño §13.** El décimo es el que pide el
    leader: que el experimento mide también si el agente respeta la lista de ficheros y qué se hizo
    para quitarlo. El resto de los nueve sigue palabra por palabra como manda el diseño.
11. **La muestra tiene siete tareas, no las seis del diseño** (T2 habla de «las seis tareas del
    diseño»): se mantienen las seis y se añade `gestor` (`size="grande"`), con el campo `size` en
    `TaskFixture` y en `TaskMeasurement` (el diseño no los lista) para poder separar el resultado por
    tamaño, que es lo que pidió el leader. Las seis pequeñas no cambian.
12. **El techo global de reintentos escala con el tamaño de la tarea** (`max(6, 2 × unidades)`) en
    vez de ser igual al presupuesto por unidad, como fijaba el diseño §7. El razonamiento del diseño
    («con tres unidades como mucho, el presupuesto por unidad es el que manda») deja de valer con
    ocho unidades, y un techo fijo de 2 decidía el resultado por una variable que no es la
    composición. El presupuesto por unidad sigue siendo 2 y es el que manda.
13. **Las interfaces de la tarea grande declaran parámetros, tipos de vuelta y valores del
    dominio.** El contrato es el único canal que una unidad tiene sobre sus vecinas; con firmas
    vacías (`"Servicio.agregar/completar/pendientes/resumen/exportar"`) el modo de equipo no medía
    composición, medía adivinación. El detalle es el mismo que el de las interfaces de las tareas
    pequeñas; la unidad sigue viendo solo su unidad, sus artefactos, sus interfaces y su criterio.

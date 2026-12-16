# Review — feature #15 `ab-composicion` (segunda pasada)

**Veredicto:** APPROVED

Los cuatro cambios que pedí en la primera pasada están aplicados y **comprobados por mí** en el
informe regenerado y en los tests. El quinto (cerrar **T21** con el experimento completo) sigue
**pendiente**: lo lanza el leader, así que **la feature todavía no se puede marcar `done`** (C20
sigue `[ ]`).

## Qué cambió en esta pasada (verificado, no fiado del informe)

Solo se han tocado dos ficheros del experimento, más los artefactos del informe:

| Fichero | mtime | Estado |
|---|---|---|
| `scripts/ab_composicion/report.py` | 22:14 | modificado (399 → 507 líneas) |
| `tests/scripts/test_ab_composicion_report.py` | 22:16 | modificado (10 → 16 tests) |
| `progress/ab_composicion.md` / `.json` | 22:15 | regenerados con una ejecución real nueva |

Los otros ocho ficheros del experimento siguen con su mtime de la primera pasada (22:04–22:10) y
**ningún** fichero de `src/`, `tests/` (sin `tests/scripts/`) ni `alembic/` tiene mtime posterior a
22:12 (`find src tests alembic -name '*.py' -newermt "2026-12-15 22:12"`, sin `tests/scripts/` →
vacío). El arreglo está confinado al informe.

## Los cinco puntos, uno por uno

### 1. El informe legible explica cada fallo → **ARREGLADO**

- Tabla: nueva columna **«Motivo del fallo»** (`report.py:170`, `:183`) con `_reason_cell`
  (`report.py:285-295`), que usa el motivo de las ejecuciones y, si no lo hay, el de las unidades, y
  avisa cuando una tarea falló sin motivo (`CRITERION_FAILED_HINT`, `report.py:37`).
- Sección nueva **«Detalle por tarea y modo»** (`report.py:192-198`, `_detail_lines:354-369`) con, por
  ejecución: resultado, intentos, reintentos, tokens, coste, tiempo y ficheros; el **motivo**; el
  resultado de **cada criterio con el log del que falla** (`_criteria_lines:328-337`, recortado a 400
  caracteres) y —en el modo de equipo— **el estado, el agente, los intentos y el motivo de cada
  unidad** (`_unit_lines:340-351`).
- **Comprobado en el informe real regenerado** (`progress/ab_composicion.md`), que es lo que pedía el
  leader: línea 29, la fila del modo (a) lleva el motivo exacto
  (`el agente no completó la unidad: la unidad calculadora-completa no posee el artefacto src/sumar_restar.py`);
  líneas 40-45, el detalle de esa ejecución con su motivo, su aviso y «Criterios: sin ejecutar»; y
  líneas 47-55, el detalle del equipo con `u1 · ag-1 · entregada · 1 intento · sin motivo` (y las tres
  unidades). Ya no hay que adivinar por qué falla un modo.
- Los dos tests nuevos que lo fijan leen **la tabla real** celda a celda (`_row`, `report.py` de los
  tests, líneas 183-191) y no solo buscan una cadena: `report::test_the_report_explains_the_reason_of_a_failed_run`
  (motivo + columna) y `report::test_the_report_shows_the_state_attempts_and_reason_of_every_unit`
  (el caso en que el motivo **solo** está en las unidades, `with_reason=False`, y aparece en la celda
  11 de la fila).

### 2. La celda «Criterios pasados» → **ARREGLADO**

`_criteria_cell(arm, total)` (`report.py:271-282`) recibe ahora **el modo de esa fila** (se llama con
`arm`, `report.py:180`) y devuelve:

- `sin ejecutar` cuando ninguna ejecución llegó a juzgarse (`run.criteria` vacío);
- `1.0/1 (sin ejecutar en 1 de 2)` cuando hay repeticiones mixtas.

En el informe real: línea 29 `sin ejecutar` para el modo (a) (antes `0.0/1`, que parecía un fallo) y
línea 30 `1.0/1` para el equipo. Fijado por
`report::test_the_report_says_a_criterion_was_not_executed_when_the_run_did_not_judge` (afirma
`_row(...)[5] == "sin ejecutar"` y `== "1.0/1"` en la otra fila),
`report::test_the_criteria_cell_shows_the_numbers_of_its_own_mode` (1.0/1 frente a 0.0/1) y
`report::test_the_criteria_cell_marks_the_repetitions_that_did_not_judge`.

### 3. Aviso de que un `0.0` de tokens puede ser una llamada pagada → **ARREGLADO**

`ZERO_TOKENS_WARNING` (`report.py:38-42`) se escribe como **nota** bajo la tabla (`report.py:190`) y
como **«Aviso»** en cada ejecución con intentos y 0 tokens (`report.py:364-365`). El aviso dice lo que
verifiqué en la primera pasada: la llamada se hizo, el adaptador calcula su uso y lo pierde si la
respuesta trae un artefacto no declarado. Fijado por
`report::test_the_report_warns_when_a_run_spent_no_tokens_with_an_attempt` (el aviso está y aparece
**una** sola vez). En el informe real: línea 34 (nota) y línea 44 (aviso de la ejecución fallida).

Correcto también lo que **no** se ha hecho: **no** se ha tocado `LlmAgentRunner` (medir ese uso es
decisión de diseño de otra feature, y R37 prohíbe tocar el producto) y `NOT_CONCLUDED` sigue
**palabra por palabra** como manda el diseño §13 (incluido su límite nº 8, que he comparado con el de
la primera pasada: idéntico).

### 4. La constante duplicada → **ARREGLADO**

`MARKDOWN_NAME` y `JSON_NAME` aparecen **una sola vez** cada una (`report.py:25-26`; antes también en
`244-245`). `grep -n "^MARKDOWN_NAME\|^JSON_NAME"` → 2 líneas.

### 5. T21 → **SIGUE PENDIENTE (lo lanza el leader)**

`specs/ab-composicion/tasks.md:239` sigue en `[ ]`, con la justificación documentada
(`progress/impl_ab-composicion.md:12-20`): el leader prohibió lanzar el experimento completo y el
informe de `progress/` es el de **una** tarea (`calculadora`), no el de las seis. La justificación es
legítima (el protocolo la admite y el leader lo ejecutará), pero **C20 no se cumple** y la feature
**no puede pasar a `done`** hasta que el informe de `progress/` sea el de las seis tareas. Lo dejo
dicho en voz alta para que no se cierre por descuido.

## Nada más se ha tocado (punto 5 del encargo)

- **El producto, intacto:** ningún fichero de `src/`, `tests/` (sin `tests/scripts/`) ni `alembic/`
  posterior a 22:12. La lista de `git status` de `src/` es la misma de la primera pasada (trabajo de
  otras features, mtimes 21:4x).
- **`openapi.yaml` no cambia:** md5 `13e108bb6a965b1f3962eec842da0e69`, **el mismo** que dejé en la
  primera pasada (no lo he vuelto a tocar; su mtime 22:11:35 es de mi verificación anterior). El
  `diff` sigue siendo solo la ruta `/api/v1/contracts/draft` (feature #9).
- **Migraciones:** `git status --short alembic/versions/` → solo `?? 0005_presupuesto.py`, ajeno.
- **`./init.sh`:** verde, **exit 0**, «Entorno listo».
- **`ruff`:** `ruff check src tests alembic` → limpio; `ruff check scripts/ab_composicion` → limpio.
  (`ruff check scripts` sigue con los 2 `E402` **preexistentes** de `scripts/export_openapi.py`, que
  no se ha tocado y es de otra feature.)
- **`alembic check` y `scripts/export_openapi.py` no se pueden ejecutar en este entorno**
  (`ModuleNotFoundError: asyncpg` al importar `coetus.main` con el `.env` real); no es un problema de
  esta feature. La comprobación válida del contrato HTTP es `tests/layout/test_openapi.py`, que
  **pasa** (compara `app.openapi()` con el fichero), más `tests/layout/test_http_contract.py` (2
  verdes).

## Que los arreglos no han roto nada (punto 6)

- **Suite completa:** `846 passed` (788 → 846 = **58** nuevos, todos en `tests/scripts/`), 0 fallos.
- **Tests del experimento:** `pytest tests/scripts -q` → **58 passed** (52 + los 6 nuevos del informe).
- **Ningún test existente tocado:** el único fichero de test modificado es
  `tests/scripts/test_ab_composicion_report.py` (22:16); los otros cinco de `tests/scripts/` siguen en
  22:06-22:08, y los del producto en 21:4x. Los **10** tests originales del informe siguen ahí
  (comprobado con `grep`), más los 6 nuevos: 16 en total.
- **Sigue hermético (R38):** ningún fichero de `tests/scripts/` importa `httpx` ni `subprocess` y
  ninguno construye `LlmAgentRunner(` ni `ShellCriterionVerifier(` (solo dos `isinstance`).
- **Nada del comportamiento medido ha cambiado:** `measurement.py`, `single_agent.py`,
  `team_contract.py`, `experiment.py`, `fixtures.py`, `database.py` y `__main__.py` están intactos
  desde la primera pasada, así que R18/R20 (mismos criterios y mismo adaptador) y R39 siguen igual.

## Trazabilidad requirements ↔ tests

Los 39 requirements siguen cubiertos: los tests de la primera pasada no se han tocado y los 6 nuevos
son aditivos (R27 y R33 en el mapa de `progress/impl_ab-composicion.md:129` y `:135`). Los he leído y
verifican de verdad lo que dicen:

- R1-R26, R28-R32, R34-R39: [x] igual que en la primera pasada (mismos tests, mismos asertos, todos
  verdes en la suite de 846).
- R27: [x] `report::test_writes_the_markdown_and_the_json_in_the_given_directory`,
  `report::test_the_report_has_the_detail_per_task_and_the_aggregate`,
  `report::test_the_json_has_the_numbers_of_every_run_and_unit`, **+ nuevos**
  `report::test_the_report_explains_the_reason_of_a_failed_run`,
  `report::test_the_report_shows_the_state_attempts_and_reason_of_every_unit`,
  `report::test_the_report_says_a_criterion_was_not_executed_when_the_run_did_not_judge`,
  `report::test_the_criteria_cell_marks_the_repetitions_that_did_not_judge`
- R33: [x] `report::test_the_report_has_the_detail_per_task_and_the_aggregate`, **+ nuevos**
  `report::test_the_criteria_cell_shows_the_numbers_of_its_own_mode`,
  `report::test_the_report_warns_when_a_run_spent_no_tokens_with_an_attempt`

Con esto queda cerrado el hueco que motivó el `CHANGES_REQUESTED` de la primera pasada: el informe
legible ya explica cada fallo y ya no afirma un criterio no ejecutado.

## Tasks completas

- T1-T20: [x]
- T21: [ ]  ← **pendiente** (justificada; lo lanza el leader). Bloquea `done`, no este veredicto.
- T22-T26: [x]

## Checkpoints

- C1: [x] `pytest tests/ -v` → **846 passed**, 0 fallos
- C2: [x] `./init.sh` → exit 0
- C3: [x] sin `print()` de debug (solo el mensaje final de la CLI)
- C4: [x] sin TODOs/FIXME
- C5: [x] sin temporales en el repo
- C6-C13: [x] no aplica: el producto no se toca (código nuevo solo en `scripts/`)
- C14: [x] nombres según `conventions.md`
- C15: [x] sin DTOs nuevos en el producto
- C16: [x] sin handlers nuevos
- C17: [x] el experimento no usa logging
- C18: [x] sin `structlog` ni `logging` en `scripts/ab_composicion/`
- C19: [x] los 39 `R<n>` con test (ver arriba)
- C20: [ ] **T21 sigue en `[ ]`** (justificada; el informe de `progress/` es de una tarea, no de seis)
- C21: [x] mapa `R<n> → test` en `progress/impl_ab-composicion.md:101-141`
- C22: [x] sin modelos ni columnas nuevas; ninguna migración tocada
- C23: [x] no verificable en este entorno (falta `asyncpg`); ninguna migración del producto cambia
- C24: [x] la feature no añade endpoints; `tests/layout/test_openapi.py` verde

## Observaciones menores (no bloquean)

1. `_reason_cell` (`report.py:285-295`) incluye el motivo de las unidades **también** cuando la
   ejecución pasa, así que una fila con `1/1` podría mostrar un motivo en la columna «Motivo del
   fallo». Lo he reproducido con una medida sintética (unidad escalada + criterio de tarea que pasa).
   Con las fixtures actuales no puede darse —una unidad escalada bloquea a sus dependientes y la barra
   común falla— y en el informe real las filas que pasan muestran `—`; si en el experimento completo
   apareciera, sería una celda confusa, no un número falso.
2. El gasto de una llamada que llegó al modelo y murió en la comprobación de propiedad sigue **sin
   medirse** (es limitación declarada y el adaptador del producto no se toca, que es lo correcto). El
   informe ya lo avisa en la fila; medirlo de verdad sería otra feature.

No he arreglado nada ni he lanzado el experimento completo. `openapi.yaml` está como lo dejé en la
primera pasada (md5 `13e108bb6a965b1f3962eec842da0e69`).

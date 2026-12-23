# Review — feature 20 `motivo-reparto-parcial`

**Veredicto:** APPROVED

> Bugfix **`sdd: false`**: **no hay `specs/motivo-reparto-parcial/`**, así que **no hay `R<n>`**. La
> trazabilidad se hace contra los **7 `acceptance` de la feature 20** en `feature_list.json`
> (líneas 358–366), que el implementer cita como **C1..C7** (mismo patrón que
> `progress/review_gasto-sin-perdidas.md`). Cada `C<n>` tiene al menos un test concreto y **verifiqué
> que los tests no son decorativos** revirtiendo el arreglo en una copia fuera del árbol
> (§Pruebas independientes).
>
> Recorrido: `docs/architecture.md`, `docs/conventions.md`, `docs/tech_stack.md`, `docs/specs.md`,
> `CHECKPOINTS.md`, `feature_list.json`, el informe `progress/impl_motivo-reparto-parcial.md` y el
> contenido de los 3 ficheros que toca la feature. `./init.sh` → **exit 0, 964 passed**.

## Trazabilidad criterios ↔ tests (sustituye a `R<n>`)

- **C1** [x] «CUANDO una tarea no se pueda colocar porque todos los agentes del catálogo que cubren
  su nivel hard ya están asignados en el mismo reparto, el motivo DEBE decir que están ocupados, no
  que el catálogo no los tenga»
  → `tests/teams/test_use_cases/test_assign_teams.py:382`
  `TestUnplacedReason::test_a_task_whose_covering_agents_are_all_taken_says_they_are_busy` (fija el
  texto **exacto** `"todos los agentes del catálogo que cubren el arquetipo hard: astronaut están
  ocupados"`, líneas 410–412) y `:294`
  `TestPlanAssignments::test_a_non_must_task_without_a_free_agent_is_not_placed_with_its_reason`
  (mismo texto exacto, líneas 314–316). **Leído en el código**: `assign_teams.py:162-167` elige
  `str(CoveringAgentsBusyError(required.hard.value))` cuando `candidate_count(required, original) > 0`;
  el texto lo produce `team.py:13-21`. Los dos tests **fallan** al revertir el arreglo (§Pruebas
  independientes).
- **C2** [x] «CUANDO una tarea no se pueda colocar porque el catálogo no tiene ningún agente que
  cubra su nivel hard, el motivo DEBE seguir diciendo que el catálogo no lo cubre»
  → `test_assign_teams.py:415`
  `TestUnplacedReason::test_a_task_whose_hard_is_uncovered_by_the_catalog_says_the_catalog_does_not_cover_it`
  (texto **exacto** `"ningún agente del catálogo cubre el arquetipo hard: astronaut"`, línea 425),
  más `:318` `TestPlanAssignments::test_a_task_whose_hard_is_uncovered_is_returned_with_its_reason` y
  `:328` `test_a_must_task_whose_hard_is_uncovered_does_not_clone` (ambos comprueban `"astronaut" in
  reason`). **Leído**: la rama `else` de `assign_teams.py:166` conserva `str(error)`, que es el texto
  de `UncoveredHardArchetypeError` (`team.py:5-10`). Estos tests **siguen verdes** al revertir el
  arreglo, como debe ser (no dependen de él).
- **C3** [x] «El motivo de cada caso DEBE nombrar el arquetipo hard requerido»
  → los dos tests de `TestUnplacedReason` comprueban además `assert "astronaut" in plans[1].reason`
  (`:413`) y `assert "astronaut" in plans[0].reason` (`:426`). **Leído**: ambas excepciones interpolan
  `{archetype}` en su mensaje (`team.py:9` y `:18`), y `assign_teams.py:164` le pasa
  `required.hard.value`.
- **C4** [x] «Hay un test con MÁS tareas que agentes (el agotamiento), que hoy no existe: el reparto
  coloca las que puede y las demás vuelven con el motivo de ocupación»
  → `test_assign_teams.py:428`
  `TestUnplacedReason::test_more_tasks_than_agents_places_what_it_can_and_reports_the_rest_as_busy`
  (**3 tareas, 2 agentes**: `plans[0]` colocado, `plans[1]` y `plans[2]` con el motivo de ocupación,
  líneas 466–473) y `:554`
  `TestAssignTeams::test_more_tasks_than_agents_returns_every_task_and_keeps_the_operation_alive`
  (una entrada por tarea, 1 colocada y 2 no, `all("ocupados" in reason)`, líneas 595–600). **Es el
  test que faltaba** y la razón por la que el defecto pasó los 960 tests: **falla al revertir el
  arreglo** (§Pruebas independientes).
- **C5** [x] «El reparto parcial sigue sin tumbar la operación: la respuesta sigue siendo 200 con el
  resultado por tarea»
  → `test_assign_teams.py:554` (una entrada por tarea, sin excepción) y `:534`
  `test_returns_the_unplaced_tasks_with_their_reason_and_keeps_assigning_the_rest`; en HTTP,
  `tests/teams/test_presentation/test_teams_assign_routes.py:119`
  `TestAssignTeamsEndpoint::test_returns_the_unplaced_task_with_its_reason` comprueba
  `response.status_code == 200` con la tarea no colocada (`team_id is None`) y la colocada en la misma
  respuesta (líneas 126–132). **Leído**: `assign_teams.py:241-255` construye el `TaskAssignmentDTO`
  con `reason` y `continue`, sin lanzar.
- **C6** [x] «El contrato HTTP existente no cambia: los campos de la respuesta son los mismos y
  `openapi.yaml` queda byte a byte igual»
  → **La feature 20 no toca el contrato.** Los 3 únicos ficheros de `src/`/`tests/` con fecha del
  2026-12-23 (día de la feature) son `assign_teams.py`, `domain/exceptions/team.py` y
  `test_assign_teams.py`; **no** aparecen `routes.py`, `schemas.py`, `deps.py` ni `openapi.yaml`
  (verificado con `find … -newermt`). `openapi.yaml` sigue con **sha256
  `c9878cf114669c6fb75084cf989afa1e20c0df3f50fac2a70ef575fc1ad8d08b`**, **idéntico** al que dejó el
  reviewer de la #13 (`progress/review_modo-global.md:16`, `c9878cf…ad08b`) y con mtime
  **2026-12-22 21:08:57**, anterior a la feature. El `git diff` de `openapi.yaml` (112 líneas
  añadidas) es **íntegramente** la operación `/api/v1/teams/assign` y sus schemas de la **#13**
  (`AssignmentResponse`, `TaskAssignmentResponse`, `CloneResponse`), no de esta feature: el `reason`
  es `type: string` y el texto del motivo no está en el esquema. **Ver Observación 1** (el
  `git diff --quiet openapi.yaml` del encargo **no** está limpio, pero por la #13, no por la #20).
  `tests/layout/test_openapi.py` y `tests/layout/test_http_contract.py` **no fueron tocados por la
  #20** (mtime 2026-12-22 21:10, de la #13) y están **verdes** (`tests/layout/` → 26 passed).
- **C7** [x] «El modo local (POST /api/v1/teams/compose) no cambia»
  → `git diff --name-only HEAD -- tests/teams/test_domain/ tests/teams/test_use_cases/test_compose_team.py`
  → **vacío** (byte-idénticos) y **verdes** (`test_compose_team.py` → 6 passed en `./init.sh`).
  `git diff --name-only HEAD -- src/coetus/teams/domain/services/ src/coetus/teams/domain/entities/
  src/coetus/teams/domain/value_objects/` → **vacío**: `compose_team` y las funciones puras de
  afinidad/cobertura **no se modifican**, solo se **usan** (`assign_teams.py:27-32` importa
  `compose_team`, `coverage`, `best_level_coverage`, `NO_MATCH_SCORE`; `:45` y `:161` los invoca).
  `tests/teams/test_presentation/test_teams_routes.py:144`
  `test_the_local_composition_endpoint_keeps_its_response` **verde** (fija los 6 campos de la
  respuesta local).

## Tasks completas

- **No aplica**: la feature es `sdd: false` y **no existe `specs/motivo-reparto-parcial/tasks.md`**,
  así que el paso «tasks completas» del protocolo (CHECKPOINT C20) es **N/A**, no un `[ ]`
  pendiente. El leader dejó el plan en `progress/current.md` («Plan») y el implementer lo siguió.

## Checkpoints

- C1: [x] `pytest tests/` → **964 passed, 0 fallos** (reproducido con `./init.sh`).
- C2: [x] `./init.sh` → **exit 0**, `[OK] Entorno listo. Puedes empezar a trabajar.`
- C3: [x] Sin `print()` de debug: `grep -rn "print(" src/ --include=*.py` → **nada**.
- C4: [x] Sin TODOs sin issue: `grep -rn "TODO\|FIXME\|XXX" src/ --include=*.py` → **nada**.
- C5: [x] Sin temporales en el repo: `git status --short` no muestra ficheros nuevos de la #20 fuera
  de sus 3 ficheros y el informe. Mi copia de mutación se hizo en `$TMPDIR` y **se borró**.
- C6: [x] El dominio no importa `infrastructure/` ni `application/`: la excepción nueva
  (`domain/exceptions/team.py:13-21`) solo importa `coetus.shared.domain.exceptions` (kernel);
  `tests/layout/test_layer_dependencies.py` verde.
- C7: [x] La aplicación no importa `infrastructure/`: `grep -n infrastructure
  src/coetus/teams/application/commands/assign_teams.py` → **vacío**; solo importa dominio, DTOs y
  puertos locales (`application/interfaces/`).
- C8: [x] Comunicación cross-module por puertos + adaptadores: `AssignTeams` recibe `TaskBacklog`,
  `AgentCatalog`, `AgentCloner` y `TeamRepository` (ABCs); no importa `application/` ni
  `infrastructure/` de otro módulo.
- C9–C13: [x] N/A: no se tocan entidades, VOs, DTOs, commands nuevos ni repositorios. `AssignTeams.execute`
  sigue siendo `async def` (`assign_teams.py:212`).
- C14: [x] Nombres coherentes: `CoveringAgentsBusyError` sigue `PascalCase` + `Error`
  (`conventions.md`), junto a `UncoveredHardArchetypeError`. Sin clases nuevas más.
- C15–C16: [x] N/A (ni DTOs ni handlers nuevos).
- C17: [x] No se añade logging (N/A); `get_logger` intacto.
- C18: [x] `teams/domain` y `teams/application` siguen sin `structlog`/`logging` (grep vacío).
- C19: [x] Cada `C1`–`C7` con al menos un test concreto (§Trazabilidad).
- C20: [x] N/A sin spec (§Tasks completas).
- C21: [x] El mapa `C<n> → test` está documentado en `progress/impl_motivo-reparto-parcial.md` §Trazabilidad.
- C22–C23: [x] N/A: sin modelos ni columnas nuevas ⇒ sin migración. `git status --short alembic/`
  → **vacío**; `.venv/bin/python -m alembic check` → «No new upgrade operations detected».
- C24: [x] N/A: la feature **no añade ni modifica endpoints** (`routes.py`/`schemas.py` sin tocar por
  la #20) ⇒ no hay que re-exportar `openapi.yaml`. `tests/layout/` verde.

## Pruebas independientes (que los tests no son decorativos)

No me fié del informe para la parte crítica. Copié el repositorio a `$TMPDIR` (fuera del árbol, sin
tocar el repo) y **revertí el arreglo** en su punto exacto —`assign_teams.py:162-167`, dejando solo
`reason = str(error)`— para comprobar que los tests nuevos lo detectan:

- `tests/teams/test_use_cases/test_assign_teams.py` con el arreglo revertido → **4 failed, 27 passed**.
  Fallan exactamente los cuatro tests que fijan el defecto:
  - `TestPlanAssignments::test_a_non_must_task_without_a_free_agent_is_not_placed_with_its_reason` (C1, el actualizado),
  - `TestUnplacedReason::test_a_task_whose_covering_agents_are_all_taken_says_they_are_busy` (C1),
  - `TestUnplacedReason::test_more_tasks_than_agents_places_what_it_can_and_reports_the_rest_as_busy` (C4),
  - `TestAssignTeams::test_more_tasks_than_agents_returns_every_task_and_keeps_the_operation_alive` (C4/C5).
- Suite completa con el arreglo revertido → **4 failed, 960 passed** (los 960 de partida, sin ningún
  otro test afectado). Con el código del implementer → **964 passed**. Los tests fijan el defecto real,
  no una réplica; y los de C2 (`…hard_is_uncovered…`) siguen verdes sin el arreglo, que es la
  confirmación de que el agujero era solo el motivo de la causa «ocupado».

## Cambios requeridos

Ninguno.

## Observaciones (ninguna bloqueante)

1. **`git diff --quiet openapi.yaml` NO está limpio, pero el cambio es de la #13, no de la #20.** El
   encargo pedía `openapi.yaml` byte a byte igual; contra `HEAD` hay **112 líneas añadidas**, y esas
   112 líneas son **íntegramente** la operación `/api/v1/teams/assign` y sus schemas, que introdujo la
   **feature 13 `modo-global`** (aprobada el 2026-12-22 21:13, `progress/review_modo-global.md:17` y
   `:88`). Tres pruebas independientes de que la **#20** no lo tocó: (a) el **sha256** actual
   `c9878cf…ad08b` es **idéntico** al que dejó el reviewer de la #13; (b) su **mtime**
   (2026-12-22 21:08:57) es **anterior** al inicio de la #20 (2026-12-23); (c) el `find` por fecha
   del 2026-12-23 no lista `openapi.yaml` ni ningún fichero de presentación. La #13 se implementó
   **después** del review de la #18 (20:48), que aún veía `openapi.yaml` limpio — de ahí el ruido. El
   criterio C6 («los campos son los mismos, solo cambia el texto del motivo») se cumple: el `reason`
   es `type: string` y el texto del motivo no vive en el esquema. No hay nada que la #20 pueda
   revertir aquí sin romper la #13.
2. **`CoveringAgentsBusyError` se usa como portadora de texto, nunca se lanza.** En
   `assign_teams.py:164` se hace `str(CoveringAgentsBusyError(required.hard.value))`. Es coherente con
   la rama del catálogo (`str(error)`) y mantiene el texto en el dominio, pero una excepción de dominio
   que nunca se lanza es un uso peculiar: un `str`/constante de dominio sería más directo. No afecta a
   C1–C7; el implementer lo documenta y explica que no se registra `exception_handler` porque no llega
   a la capa HTTP (correcto: el modo local sigue mapeando `UncoveredHardArchetypeError` → 409).
3. **La distinción de causas se apoya en `candidate_count(required, original) > 0`** (`assign_teams.py:165`),
   donde `original = list(agents)` es el catálogo **de partida** (`:129`), nunca los clones (que van a
   `effective`, `:156`). Es correcto: si algún agente del catálogo cubre el `hard` y `compose_team`
   falla con el subconjunto libre, la única causa posible es la ocupación. La rama es exhaustiva
   porque `compose_team` solo lanza `UncoveredHardArchetypeError` cuando ningún agente **libre** cubre
   el `hard`.
4. **El test HTTP de C5 no fija el texto del motivo.** `test_teams_assign_routes.py:119` usa un
   `FakeAssignTeams` con un `reason` construido a mano y solo comprueba que el campo viaja y que el
   código es 200. El texto de los dos motivos se fija en la capa de caso de uso/`plan_assignments`
   (§C1/C2), que es donde se decide. Suficiente para C5 (200 con resultado por tarea); anotado.
5. **Ruido ajeno en el árbol de trabajo.** Junto a la #20 hay cambios sin commitear de las features
   #13/#15/#16/#18 (ya `done`) —`openapi.yaml`, `src/coetus/execution/**`, `src/coetus/main.py`,
   `tests/layout/*`, `specs/tablero/`, etc.—. Se comprobó por fecha y por contenido que **no** forman
   parte del diff de la #20: el diff real de esta feature son
   `src/coetus/teams/domain/exceptions/team.py` (+11), `src/coetus/teams/application/commands/assign_teams.py`
   (bloque `except` de `:162-167`) y `tests/teams/test_use_cases/test_assign_teams.py`, más el informe.
   Sin `routes.py`, `schemas.py`, `deps.py`, `openapi.yaml` ni `alembic/`.

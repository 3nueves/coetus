# Review — feature #3 `afinidad`

**Veredicto:** APPROVED

> Revisión hecha sobre el árbol de trabajo actual (feature #3 en `in_progress`).
> No se ha editado código ni hecho `git commit`. Los únicos comandos que escriben
> ficheros han sido `scripts/export_openapi.py` (salida byte-idéntica, ver C24) y
> `alembic upgrade head` (sin revisiones pendientes).
> Todas las comprobaciones se han repetido yo mismo; no se da por buena ninguna
> afirmación de `progress/impl_afinidad.md` sin evidencia.

## 1. Las dos correcciones, con datos reales

### 1.1 El grafo (`ARCHETYPE_RELATIONS`)

Volcado real de `src/coetus/teams/domain/value_objects/affinity_weights.py`
(ejecutado, no leído):

```
ARCHETYPE_PAIRS (8): creative–planner, creative–astronaut, symbolist–revolutionary,
  symbolist–planner, astronaut–philosopher, revolutionary–dreambuilder,
  dreambuilder–futurist, philosopher–futurist
8 claves × 2 vecinos = 16 aristas dirigidas; simétrico = True; autorrelaciones = []
```

- Coincide **exactamente** con los 8 pares de eklegein del spec: `{frozenset(p)} == EKLEGEIN_PAIRS` → `True`.
- **No queda nada del grafo inventado de 13 pares.** Comparado contra los 13 pares reales de
  `git show HEAD:…/affinity_weights.py` (`creative`–`symbolist`, `astronaut`–`planner`,
  `creative`–`dreambuilder`, `creative`–`futurist`, `creative`–`revolutionary`,
  `symbolist`–`philosopher`, `symbolist`–`dreambuilder`, `astronaut`–`revolutionary`,
  `astronaut`–`philosopher`, `revolutionary`–`futurist`, `planner`–`philosopher`,
  `planner`–`dreambuilder`, `dreambuilder`–`futurist`):
  `leftovers of invented graph: []` (la única arista compartida por ambos grafos es
  `astronaut`–`philosopher` y `dreambuilder`–`futurist`, que **sí** pertenecen a eklegein).
- **Contraste con la fuente de verdad externa** (solo lectura, fuera de este repo):
  `eklegein/backend/app/v2/domain/affinity_calculator.py` → `ARCHETYPE_RELATIONS` y
  `eklegein/cts-api/app/utils/data.py` → `archetypes_relations`. Los dos declaran
  literalmente `creative: [planner, astronaut]`, `symbolist: [revolutionary, planner]`,
  `astronaut: [creative, philosopher]`, `revolutionary: [dreambuilder, symbolist]`,
  `planner: [symbolist, creative]`, `dreambuilder: [futurist, revolutionary]`,
  `philosopher: [astronaut, futurist]`, `futurist: [philosopher, dreambuilder]`.
  El grafo implementado es idéntico clave por clave. `AFFINITY_WEIGHTS` también idéntico.
- `has_affinity` (`affinity.py:19-23`) sigue siendo simétrico y con autorrelación excluida
  (`if archetype_a == archetype_b: return False`).

### 1.2 La cobertura por slots

Ejecutado con el caso exacto del spec (`required = (astronaut, planner, symbolist)`):

| Escenario | `coverage_hard` | `coverage_medium` | `coverage_soft` | `coverage` |
|---|---|---|---|---|
| **Doble conteo**: solo `{"hard": astronauta}` | 1.0 | 0.0 | **0.0** | 1/3 |
| **Caso completo**: astronauta/planificador/constructor | 1.0 | 0.75 | 0.25 | 2/3 |

- **`coverage_soft == 0.0` aunque el `soft` del astronauta sea `symbolist`** (el requerido). ✔
- Con la lógica vieja (máximo sobre todos los elegidos, simulada con los helpers actuales)
  ese mismo escenario daría `{hard: 1.0, medium: 1.0, soft: 1.0}` → `coverage 1.0`. Es decir,
  **el test de regresión tiene dientes**: `test_a_member_does_not_inflate_the_level_it_is_not_assigned_to`
  distingue el defecto (`old["soft"] != s.coverage_soft` → `True`).
- `compose_team` real (greedy, catálogo del caso medido) → `member_ids == ["astronauta", "planificador", "constructor"]`
  y titular **exacto**:

```
HEADLINE: Equipo para «t»: cobertura 0.67 (hard 1.00, medium 0.75, soft 0.25) + convivencia 0.06 = 0.72. Criticidad should.
  LINE: hard-hard con astronauta: 1.00
  LINE: medium-hard con planificador: 0.75
  LINE: soft-hard con constructor: 0.25
"soft 1.00" in headline: False
```

- **Titular y líneas cuadran**: los tres números del titular (que salen de `TeamScore`) son
  los tres de las líneas (que salen de `CandidateScore.score`), por construcción
  (`affinity.py:97-102` usa `level_coverage` del perfil de **ese** nivel;
  `composition.py:53-64` puntúa cada candidato con `best_level_coverage(…, level)[1]`).
  El test lo comprueba además parseando el titular (`test_headline_and_lines_agree_on_every_level`,
  `test_composition_slot_coverage.py:109-123`).

## 2. Trazabilidad requirements ↔ tests

Todos los asertos leídos en el fichero de test, no inferidos del informe.

- R1: [x] `tests/teams/test_domain/test_affinity_weights.py::TestArchetypePairs::test_pairs_are_exactly_the_eight_eklegein_pairs` (`len(ARCHETYPE_PAIRS) == 8` y `{frozenset(p)} == EKLEGEIN_PAIRS`, esperado **hardcodeado** e independiente del código); `…::TestArchetypeRelations::test_relations_have_sixteen_directed_edges`, `…::test_relations_match_the_declared_pairs`, `…::test_relations_have_eight_archetypes_with_two_neighbours_each`
- R2: [x] `test_affinity.py::TestHasAffinity::test_every_eklegein_pair_has_affinity_in_both_orders` (recorre los 8 pares en los dos órdenes) + `…::test_related_archetypes_have_affinity` (`creative`–`astronaut` en los dos órdenes)
- R3: [x] `…::test_unrelated_archetypes_have_no_affinity` (`astronaut`–`planner` y `creative`–`dreambuilder` → `False`)
- R4: [x] `…::test_same_archetype_is_not_affinity` (`planner`–`planner` → `False`)
- R5: [x] `…::TestCoverage::test_level_coverage_related_archetype_in_soft_is_discounted` (`constructor` en `soft` == `0.25`, `0.0 < … < 1.0`); `…::test_level_coverage_related_archetype_is_between_zero_and_one`
- R6: [x] `tests/teams/test_domain/test_team_score_slots.py::TestTeamScoreBySlots::test_each_level_scores_with_the_profile_assigned_to_it` (`1.0 / 0.75 / 0.25`, `coverage == approx(2/3)`)
- R7: [x] `…::test_a_member_does_not_inflate_the_level_it_is_not_assigned_to` (`{"hard": astronauta}` → `coverage_soft == 0.0`); `tests/teams/test_domain/test_composition_slot_coverage.py::TestCompositionPurity::test_no_agent_is_assigned_to_two_levels`
- R8: [x] `…::test_a_level_without_member_scores_zero_and_coverage_is_the_mean` (`coverage_medium == 0.0`) + `…::test_a_member_does_not_inflate…`
- R9: [x] `…::test_a_level_without_member_scores_zero_and_coverage_is_the_mean` (`coverage == approx((1.0+0.0+0.25)/3)`) + `…::test_each_level_scores_with_the_profile_assigned_to_it` (`2/3`)
- R10: [x] `…::test_one_member_has_no_conviviality` (`conviviality == 0.0`); `test_affinity.py::TestTeamScore::test_team_score_with_one_member_has_no_conviviality`
- R11: [x] `…::test_without_members_is_invalid` (`{}` → `ValidationError`); `test_affinity.py::TestTeamScore::test_team_score_without_members_is_invalid`
- R12: [x] `…::TestTeamScorePurity::test_team_score_is_sync_and_io_free` (`inspect.iscoroutinefunction is False`); `…::test_affinity_module_imports_no_io_or_logging` (AST del módulo: `sqlalchemy`/`httpx`/`structlog`/`logging`); `test_affinity.py::TestPurity::test_affinity_functions_are_sync_and_io_free`; `tests/layout/test_layer_dependencies.py::test_domain_does_not_import_frameworks_or_logging`. La firma `team_score(required, assignment: dict[str, AgentProfile])` está fijada por las llamadas con mapa.
- R13: [x] `…::test_unknown_level_is_invalid` (`{"hard": p, "expert": p}` → `ValidationError`)
- R14: [x] `test_composition_slot_coverage.py::TestSlotCoverageComposition::test_headline_and_lines_agree_on_every_level`, `…::test_the_headline_shows_the_slot_coverage_of_each_member` (exige el titular `cobertura 0.67 (hard 1.00, medium 0.75, soft 0.25)` y `"soft 1.00" not in headline`), `…::test_the_lines_are_the_score_of_the_member_of_each_level`
- R15: [x] `tests/teams/test_presentation/test_teams_routes.py` (sin cambios en `git status`, verde: mismos campos `team_id/task_id/members/score/candidates/explanation`, mismo `200`, `409`, `404`, `422`) + `openapi.yaml` idéntico tras re-exportar
- R16: [x] `test_composition_slot_coverage.py::TestRelatedFallbackComposition::test_related_archetypes_fill_the_three_levels` (`0.5 / 0.375 / 0.25`); `test_composition.py::TestComposeTeam::test_compose_team_falls_back_to_related_archetypes`
- R17: [x] `test_composition.py::test_compose_team_does_not_repeat_agent`, `…::test_compose_team_leaves_out_an_already_chosen_agent`, `TestCompositionPurity::test_no_agent_is_assigned_to_two_levels`
- R18: [x] `test_composition.py` (llama a `compose_team(required, candidates)` con la firma pública intacta); `test_composition_slot_coverage.py::TestCompositionPurity::test_compose_team_is_sync_and_io_free`, `…::test_composition_module_imports_no_io_or_logging`; `tests/layout/test_layer_dependencies.py`
- R19: [x] `./init.sh` → **174 passed**, 0 fallos (148 de partida + 26 nuevos). `tests/teams/test_domain/` verde con los tests actualizados.

## 3. Tasks completas

Las 21 tasks de `specs/afinidad/tasks.md` están `[x]` y el trabajo existe:

- T1: [x] `affinity_weights.py:3-12` (8 pares) — verificado por volcado real
- T2: [x] `affinity.py:90-117` (firma nueva, `NO_MATCH_SCORE` por nivel ausente, media de tres, `ValidationError` con asignación vacía o nivel desconocido)
- T3: [x] `composition.py:30,52,69,72` (`chosen_by_level`, `member_ids` desde `values()`, `team_score` con el mapa nivel→perfil)
- T4: [x] `team_result.py` / `team_explanation.py` sin cambios (`git status` no los lista); coherencia titular↔líneas demostrada en §1.2
- T5: [x] `tests/teams/test_domain/test_affinity_weights.py` (7 tests)
- T6: [x] `test_affinity.py::TestHasAffinity` (4 tests: 8 pares en dos órdenes, no afines, mismo arquetipo)
- T7: [x] `…::TestCoverage::test_level_coverage_related_archetype_in_soft_is_discounted` + `…::test_level_coverage_exact_archetype_in_its_own_level_is_one`
- T8: [x] `test_team_score_slots.py::test_each_level_scores_with_the_profile_assigned_to_it`
- T9: [x] `…::test_a_member_does_not_inflate_the_level_it_is_not_assigned_to` (el caso del doble conteo)
- T10: [x] `…::test_a_level_without_member_scores_zero_and_coverage_is_the_mean`, `…::test_one_member_has_no_conviviality`, `…::test_without_members_is_invalid`, `…::test_unknown_level_is_invalid`
- T11: [x] `…::TestTeamScorePurity::test_team_score_is_sync_and_io_free`, `…::test_affinity_module_imports_no_io_or_logging`
- T12: [x] `test_composition_slot_coverage.py::TestSlotCoverageComposition::test_the_team_is_the_three_measured_members`, `…::test_the_headline_shows_the_slot_coverage_of_each_member`, `…::test_the_lines_are_the_score_of_the_member_of_each_level`
- T13: [x] `…::test_headline_and_lines_agree_on_every_level`
- T14: [x] `…::TestRelatedFallbackComposition::test_related_archetypes_fill_the_three_levels` (0.5/0.375/0.25)
- T15: [x] `…::TestCompositionPurity::test_no_agent_is_assigned_to_two_levels`, `…::test_compose_team_is_sync_and_io_free`, `…::test_composition_module_imports_no_io_or_logging`
- T16: [x] `test_affinity.py` actualizado — ver §4
- T17: [x] `test_affinity.py::TestTeamScore` adaptado a la firma nueva — ver §4
- T18: [x] `test_composition.py` (catálogos de los dos tests) — ver §4
- T19: [x] `test_composition_uncovered_hard.py` (catálogo `c1=(revolutionary, dreambuilder, futurist)`) — ver §4
- T20: [x] `tests/teams/test_presentation/test_teams_routes.py` y `tests/layout/test_layer_dependencies.py` sin cambios en `git status` y verdes
- T21: [x] `./init.sh` verde + mapa `R<n> → test` en `progress/impl_afinidad.md`

Ninguna task queda en `[ ]`.

## 4. Los tests que se actualizan (T16–T19) conservan su intención

Revisado con `git diff` de los tres ficheros, aserto por aserto:

| Test | Antes | Ahora | Intención |
|---|---|---|---|
| `TestHasAffinity::test_related_archetypes_have_affinity` | `astronaut`–`planner` (par inventado) | `creative`–`astronaut`, dos órdenes | **conservada** (dos afines, simétrico) |
| `…::test_unrelated_archetypes_have_no_affinity` | 1 aserto (`astronaut`–`creative`, que **sí** es eklegein) | 2 asertos (`astronaut`–`planner`, `creative`–`dreambuilder`) | **reforzada** |
| `TestCoverage::test_level_coverage_related_archetype_is_between_zero_and_one` | perfil `(revolutionary, creative, futurist)` | perfil `(creative, creative, futurist)` | **conservada** (`0.0 < score < 1.0`) |
| `…::test_level_coverage_unrelated_archetype_is_zero` | `(creative, creative, futurist)` | `(planner, dreambuilder, futurist)` | **conservada** (`== 0.0`) |
| `…::test_coverage_unrelated_profiles_is_zero` | `(creative, creative, futurist)` | `(revolutionary, dreambuilder, dreambuilder)` | **conservada** (`== 0.0`) |
| `…::test_coverage_related_archetype_is_between_zero_and_one` | `(revolutionary, dreambuilder, symbolist)` | `(creative, symbolist, futurist)` | **conservada** |
| `TestPairConviviality::test_related_profiles_are_more_convivial_than_clones` | pares no afines en eklegein (0.0 vs 0.0) | `astronaut`–`creative`, `creative`–`planner`, `symbolist`–`revolutionary` | **reforzada** (`> clones`, ahora real) |
| `TestTeamScore::test_team_score_combines_coverage_and_conviviality` | lista | mapa `{"hard","medium","soft"}`; **asertos idénticos** (1.0 / 1.0 / 0.5 / 2.5/3) | **conservada** |
| `…::test_team_score_conviviality_is_the_mean_of_pairs` | lista | mapa; el valor esperado lo calcula el test | **conservada** |
| `…::test_team_score_with_one_member_has_no_conviviality` | `coverage == 1.0` | `coverage == approx(1/3)` | **conservada en lo que da nombre al test** (`conviviality == 0.0`); el `1/3` es la consecuencia de R8+R9 y está declarado en T17/design §8 |
| `…::test_team_score_without_members_is_invalid` | `[]` | `{}` | **conservada** (`ValidationError`) |
| `test_composition.py::test_compose_team_leaves_out_an_already_chosen_agent` | catálogo `o1/o2` inventado | `o1=(symbolist,dreambuilder,futurist)`, `o2=(astronaut,philosopher,philosopher)`; **asertos idénticos** | **conservada** (trazado el greedy: `perfect` gana `hard`, no vuelve a `medium`/`soft`; `member_ids[0]=="perfect"`, `count==1`, `len(set)==3`) |
| `…::test_compose_team_falls_back_to_related_archetypes` | catálogo `r1/r2/r3` inventado | `r1=(creative,…)`, `r2=(symbolist,…)`, `r3=(futurist,…)`; **asertos idénticos** (`len==3`, `0.0 < coverage_hard < 1.0`) | **conservada** (ninguno de los tres tiene arquetipo exacto) |
| `test_composition_uncovered_hard.py::test_compose_team_raises_when_no_agent_covers_hard` | `c1=(creative,creative,futurist)` | `c1=(revolutionary,dreambuilder,futurist)`; **asertos idénticos** | **conservada** (comprobado: `creative` sí cubre `astronaut` en eklegein; `revolutionary` no cubre ningún nivel de `astronaut` → `UncoveredHardArchetypeError("astronaut")`) |

**Ningún test ha perdido su aserción original.** El único cambio de valor esperado
(`coverage 1.0 → approx(1/3)` en el test de un solo miembro) es un cambio de comportamiento
**pedido por el spec** (R8/R9, T17, design §8), no una relajación: el test sigue exigiendo
`conviviality == 0.0` y ahora exige además que los niveles sin miembro valgan 0.0. Los demás
asertos son iguales o más estrictos que antes.

## 5. Ejecución real (salida literal)

```
$ ./init.sh
── 1. Verificando herramientas base ───  [OK] python3 3.13.0 · pip3 24.2 · docker 29.6.1
── 2. Verificando archivos base ───────  [OK] los 14 ficheros base
── 3. Validando feature_list.json ─────  [OK] válido (4 features) · specs presentes
── 4. Entorno Python ──────────────────  [OK] requirements.txt · .venv
── 5. Ejecutando tests Python ─────────  174 passed, 1 warning in 0.66s   [OK] Tests Python pasan
── 6. Ejecutando migraciones Alembic ──  [OK] alembic/ y alembic.ini existen
── 7. Resumen ─────────────────────────  [OK] Entorno listo. Puedes empezar a trabajar.
exit=0

$ .venv/bin/python -m pytest tests/ -q
174 passed in 0.53s

$ .venv/bin/ruff check src tests alembic
All checks passed!

$ .venv/bin/alembic upgrade head
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
exit=0
```

Reparto de tests: `test_affinity.py` 21 · `test_affinity_weights.py` 7 · `test_team_score_slots.py` 8 ·
`test_composition_slot_coverage.py` 8 · `test_composition.py` 7 · `test_composition_uncovered_hard.py` 2 ·
`test_teams_routes.py` 4 · `test_layer_dependencies.py` 4. Los 26 nuevos = 7 + 8 + 8 (ficheros nuevos)
+ 3 añadidos en `test_affinity.py`, que cuadra con el `148 + 26 = 174` del informe.

## 6. Nada sale a la red

Suite completa ejecutada con `socket.socket.connect`, `connect_ex`, `getaddrinfo` y
`create_connection` parcheados para lanzar excepción:

```
174 passed in 0.54s
```

Todas las llamadas a `httpx` de los tests usan `httpx.MockTransport` (transporte inyectado) o
`ASGITransport(app=app)` (en proceso). No hay ninguna llamada a loopback, DNS ni sockets reales.

## 7. Sin regresión ni cambios fuera de alcance

`git status` de `src/coetus/`:

```
 M src/coetus/teams/domain/services/affinity.py
 M src/coetus/teams/domain/services/composition.py
 M src/coetus/teams/domain/value_objects/affinity_weights.py
```

- Solo `teams/domain/`. **Ni un byte** en `teams/application/` ni `teams/infrastructure/presentation/`,
  así que los DTOs y el contrato HTTP quedan intactos (coincide con design §2 y T4).
- Los tests tocados son exactamente los de `tests/teams/test_domain/` (3 modificados, 3 nuevos).
- `tests/teams/test_presentation/test_teams_routes.py` y `tests/layout/test_layer_dependencies.py` **sin cambios**.
- Pureza del dominio: `affinity.py` importa solo `itertools`, `shared.domain`, `agents.domain`,
  `tasks.domain` y su propio módulo; `composition.py` añade solo `agents.domain`, `tasks.domain`
  y el propio `teams.domain`. Sin IO, sin logger, sin frameworks, sin `async` (grep de
  `import logging|import structlog|getLogger` en `teams/domain` y `teams/application` → nada;
  `tests/layout/test_layer_dependencies.py` verde).
- Fuera de la feature, el árbol tiene cambios **de otras features/sesiones** que no se le
  imputan a #3: `docker-compose.yml`, `docs/tech_stack.md`, `src/coetus/tasks/infrastructure/adapters/llm_task_classifier.py`,
  `specs/clasificador-portable/*` (feature #2) y `docs/architecture.md`. Sobre este último, ver §9.

## 8. Checkpoints

### Código
- C1: [x] `pytest tests/ -v` → **174 passed**, 0 fallos
- C2: [x] `./init.sh` → `exit=0`, «Entorno listo»
- C3: [x] Sin `print()` en `src/` (grep → nada; `test_layer_dependencies.py::test_domain_does_not_use_print` verde)
- C4: [x] Sin `TODO`/`FIXME`/`XXX`/`HACK` en `src/` ni `tests/` (grep → nada)
- C5: [x] Sin ficheros temporales (`.bak`, `.tmp`, `.orig`, `.rej`, `~`, `.log`) ni artefactos sueltos; los untracked son spec/informe/tests legítimos

### Arquitectura
- C6: [x] El dominio no importa `infrastructure/` ni `application/` (`test_layer_dependencies.py::test_domain_does_not_import_outer_layers` verde; `affinity.py`/`composition.py` solo importan `domain/` de otros módulos)
- C7: [x] `application/` no importa `infrastructure/` (no se ha tocado `application/`)
- C8: [x] Comunicación cross-module por puertos + adaptadores (no se ha tocado; `affinity.py` solo usa **vocabulario de dominio** compartido, permitido por `docs/architecture.md` §«Vocabulario de dominio compartido»)
- C9: [x] Entidades `@dataclass` / VOs `@dataclass(frozen=True)` (`Team` no frozen, `TeamScore` frozen, `CandidateScore` VO; sin cambios en esta feature)
- C10: [x] `ValidationError` (el único error nuevo en juego) hereda de `DomainException` (`shared/domain/exceptions.py:8`); `UncoveredHardArchetypeError` sin cambios
- C11: [x] DTOs `@dataclass(frozen=True)` con primitivos — **sin cambios** en esta feature (T4 verificado por `git status`)
- C12: [x] Commands `async def execute(...) -> ResultType`; queries sin eventos — `ComposeTeam` no se ha tocado
- C13: [x] Repositorios implementan su port ABC — no se ha tocado

### Convenciones
- C14: [x] Nombres según `conventions.md` (no se añaden clases ni ficheros de código; `chosen_by_level` es una variable local en `snake_case`)
- C15: [x] No se añaden DTOs
- C16: [x] No se añaden handlers
- C17: [x] No se añade logging
- C18: [x] Sin `structlog`/`logging` en `domain/` ni `application/` (grep → nada; guard estructural verde)

### Trazabilidad
- C19: [x] Los 19 `R<n>` tienen al menos un test que los verifica de verdad (ver §2, asertos leídos)
- C20: [x] Las 21 tasks de `specs/afinidad/tasks.md` están `[x]` y el trabajo existe (ver §3)
- C21: [x] Mapa `R<n> → test` documentado en `progress/impl_afinidad.md` (§«Trazabilidad `R<n>` → test»), y contrastado: los tests citados existen y verifican lo que dice la tabla

### Migraciones
- C22: [x] No se añadieron modelos ni columnas (solo `teams/domain/`); `alembic/versions/` sin cambios en `git status` → no aplica migración nueva
- C23: [x] `alembic upgrade head` → `exit=0`, sin errores (ninguna revisión pendiente)

### Contrato OpenAPI
- C24: [x] No se añaden ni modifican endpoints (`routes.py` / `schemas.py` sin cambios en `git status`), pero se ha comprobado igualmente con el exportador: `.venv/bin/python scripts/export_openapi.py` seguido de `git status --short openapi.yaml` → **vacío** y `git diff --stat openapi.yaml` → **vacío**. `openapi.yaml` es byte-idéntico antes y después de exportar: el contrato HTTP no cambia.

## 9. Hallazgos y observaciones (ninguno bloqueante)

1. **`docs/architecture.md` modificado en el árbol de trabajo, ajeno a esta feature.**
   El diff añade la sección «Vocabulario de dominio compartido», que es justo la regla que
   legitima los imports `agents.domain` / `tasks.domain` de `affinity.py`. El informe del
   implementer de #3 dice «no se toca `docs/`» y `git status` no permite atribuirselo (el de
   #2 también lo niega). No relaja ningún checkpoint ni contradice el spec: **documenta** la
   decisión ya escrita en `docs/architecture.md` §«Vocabulario de dominio compartido». Se
   deja constancia para que el leader decida de quién es.
2. **Escrituras concurrentes durante la revisión.** `feature_list.json` pasó de
   `feature 4 = pending` a `spec_ready` y apareció `specs/contrato/` (mtime 00:47-00:48)
   mientras yo revisaba. No afecta a #3 (sigue siendo la única `in_progress`, y `./init.sh`
   re-ejecutado después sigue verde con 4 features válidas), pero conviene saberlo si el
   leader vuelve a comparar salidas.
3. **`ruff format --check` marca el repo entero** (94 ficheros, incluidos preexistentes por
   la línea en blanco tras la docstring). El informe lo declara y `ruff check` está limpio:
   el estilo se mantiene consistente con el repositorio. No es un defecto de esta feature.
4. **`test_level_coverage_related_archetype_is_between_zero_and_one`** (`test_affinity.py:101-105`)
   es el test más flojo del conjunto (`0.0 < score < 1.0`), pero su intención original era
   exactamente esa y no se ha vaciado; la precisión la aportan
   `test_level_coverage_related_archetype_in_soft_is_discounted` (`== 0.25`) y
   `test_exact_archetype_in_another_level_is_discounted` (`== 0.75`). Aceptable.
5. **Evidencia externa del grafo.** Los 8 pares se han contrastado además contra el código
   real de eklegein (`eklegein/backend/app/v2/domain/affinity_calculator.py` y
   `eklegein/cts-api/app/utils/data.py`), leídos en solo lectura y **fuera** de este
   repositorio: coinciden clave por clave con lo implementado. No era exigible para el
   veredicto (el spec fija los pares), pero cierra R1 contra su fuente original.

## 10. Cambios requeridos

Ninguno.

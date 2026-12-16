# Design — Feature #3 `afinidad`

> Dos correcciones en la puntuación del equipo, ambas dentro de `teams/domain/`.
> El contrato HTTP **no cambia**. Las funciones de afinidad y composición **siguen
> siendo puras** (sin BD, sin red, sin logger) — ver `docs/architecture.md` §«Qué NO
> hacer» y el guard estructural `tests/layout/test_layer_dependencies.py`.

## 1. Los dos defectos

### Defecto 1 — el grafo implementado no es el de eklegein

`specs/arranque/design.md` (línea 110) fija la regla: «arquetipo relacionado (**según
`ARCHETYPE_RELATIONS`**) → peso menor». `docs/proyecto-coetus.md` §6.2 lo dice con nombre
y apellidos: «un arquetipo **relacionado** (según el grafo de eklegein)». Y la tabla §9
del mismo documento lista `archetypes_relations` de eklegein como lo reutilizado.

Lo implementado, en cambio, es un grafo inventado:
`src/coetus/teams/domain/value_objects/affinity_weights.py` → `ARCHETYPE_PAIRS` con **13
pares** (`creative`–`symbolist`, `astronaut`–`planner`, `creative`–`dreambuilder`, …).

El grafo real de eklegein está verificado en su código:

- `backend/app/v2/domain/affinity_calculator.py` → `ARCHETYPE_RELATIONS` (dict de 8
  entradas, ya cerrado en ambos sentidos: 16 aristas dirigidas = 8 pares no dirigidos) y
  `has_affinity`, que comprueba las **dos** direcciones.
- `cts-api/app/utils/data.py` → `archetypes_relations` (misma tabla; `app/core/affinity.py`
  duplica la lógica, según el ADR-0025 que cita el propio módulo).

Los 8 pares, en la forma que se implementará:

```python
ARCHETYPE_PAIRS: tuple[tuple[str, str], ...] = (
    ("creative", "planner"),
    ("creative", "astronaut"),
    ("symbolist", "revolutionary"),
    ("symbolist", "planner"),
    ("astronaut", "philosopher"),
    ("revolutionary", "dreambuilder"),
    ("dreambuilder", "futurist"),
    ("philosopher", "futurist"),
)
```

`AFFINITY_WEIGHTS` (los pesos de nivel) **no se toca**: ya coincide exactamente con los de
eklegein (`hard-hard 1.0`; `hard-medium`/`medium-hard 0.75`; `hard-soft`/`soft-hard`/
`medium-medium 0.5`; `medium-soft`/`soft-medium`/`soft-soft 0.25`).

### Defecto 2 — la cobertura por nivel cuenta al mismo agente dos veces

`src/coetus/teams/domain/services/affinity.py` → `team_score`:

```python
coverage_by_level = {
    level: max(level_coverage(required, profile, level) for profile in profiles)
    for level in LEVELS
}
```

El máximo se toma sobre **todos** los miembros elegidos, no sobre el miembro asignado a ese
nivel. Medido en la aplicación en marcha con
`hard=astronaut, medium=planner, soft=symbolist` y el equipo
`astronauta(hard=astronaut, medium=planner, soft=symbolist)` +
`planificador(hard=planner, medium=dreambuilder, soft=futurist)` +
`constructor(hard=revolutionary, medium=symbolist, soft=futurist)`:

| | antes | después |
|---|---|---|
| `coverage_hard` | 1.00 | 1.00 |
| `coverage_medium` | **1.00** | 0.75 |
| `coverage_soft` | **1.00** | 0.25 |
| `coverage` | **1.00** | 0.67 |
| línea del slot `medium` | `medium-hard con planificador: 0.75` | igual |
| línea del slot `soft` | `soft-hard con constructor: 0.25` | igual |

Los `1.00` de `medium` y `soft` salen del **astronauta** (su `medium` es el `planner`
requerido y su `soft` es el `symbolist` requerido, ambos con peso diagonal `1.0`), aunque
ese agente está asignado al nivel `hard`. El titular dice `soft 1.00` mientras la línea del
miembro asignado a `soft` dice `0.25`: incoherente y engañoso.

Nota de honestidad sobre la evidencia: con el grafo inventado el `constructor` ni siquiera
entra en el equipo (la arista `symbolist`–`revolutionary` no existe en esos 13 pares) y la
línea `soft` desaparece, pero el titular sigue inflado a `soft 1.00` por el astronauta. El
defecto es el mismo en los dos estados; el test de regresión del §5 fija el estado
**después**, con el grafo ya restaurado, y reproduce la línea reportada
(`soft-hard con constructor: 0.25`).

## 2. Alcance

| Fichero | Acción |
|---|---|
| `src/coetus/teams/domain/value_objects/affinity_weights.py` | `ARCHETYPE_PAIRS` → los 8 pares de eklegein. `_build_relations()` y `AFFINITY_WEIGHTS` sin cambios |
| `src/coetus/teams/domain/services/affinity.py` | nueva firma de `team_score`; cobertura por slot |
| `src/coetus/teams/domain/services/composition.py` | `compose_team` lleva la cuenta de **qué agente ocupa cada nivel** y pasa esa asignación a `team_score` |
| `src/coetus/teams/application/dtos/team_result.py`, `team_explanation.py` | **sin cambios** (ver §6) |
| `src/coetus/teams/infrastructure/presentation/` | **sin cambios** (contrato HTTP congelado) |
| `tests/teams/test_domain/` | tests actualizados + tests nuevos |

No se toca `docs/`: `docs/proyecto-coetus.md` §6.2 y §9 ya dicen eklegein, y
`specs/arranque/design.md` ya remite a `ARCHETYPE_RELATIONS`. La corrección **alinea el
código con la decisión ya escrita**; no hay decisión nueva que documentar fuera de este
spec.

## 3. Firmas

```python
# teams/domain/value_objects/affinity_weights.py  (forma pública intacta)
ARCHETYPE_PAIRS: tuple[tuple[str, str], ...]          # 8 pares de eklegein, sin duplicar
ARCHETYPE_RELATIONS: dict[str, list[str]]             # 8 claves × 2 vecinos (16 aristas)
AFFINITY_WEIGHTS: dict[tuple[str, str], float]        # sin cambios

# teams/domain/services/affinity.py
def has_affinity(archetype_a: str, archetype_b: str) -> bool: ...        # sin cambios
def best_level_coverage(required, profile, level) -> tuple[str, float]: ...  # sin cambios
def level_coverage(required, profile, level) -> float: ...               # sin cambios
def coverage(required, profile) -> float: ...                            # sin cambios
def pair_conviviality(a, b) -> float: ...                                # sin cambios

def team_score(  # ← FIRMA NUEVA
    required: RequiredProfile,
    assignment: dict[str, AgentProfile],
) -> TeamScore: ...

# teams/domain/services/composition.py  (firma pública intacta)
def compose_team(
    required: RequiredProfile,
    candidates: list[Agent],
) -> tuple[Team, list[CandidateScore]]: ...
```

`assignment` es el mapa **nivel → perfil del miembro asignado a ese nivel**. Un nivel
ausente del mapa significa «nadie cubre ese nivel». La estructura hace estructuralmente
imposible que un mismo miembro cuente en dos niveles.

### `team_score` — cuerpo previsto

```python
def team_score(required: RequiredProfile, assignment: dict[str, AgentProfile]) -> TeamScore:
    """Puntúa el equipo: cobertura del miembro de cada nivel y convivencia media por pares."""
    if not assignment:
        raise ValidationError("no se puede puntuar un equipo sin miembros")
    unknown = sorted(set(assignment) - set(LEVELS))
    if unknown:
        raise ValidationError(f"nivel desconocido en la asignación: {unknown}")
    coverage_by_level = {
        level: level_coverage(required, assignment[level], level)
        if level in assignment
        else NO_MATCH_SCORE
        for level in LEVELS
    }
    coverage_mean = sum(coverage_by_level.values()) / len(LEVELS)
    profiles = list(assignment.values())
    if len(profiles) < 2:
        conviviality = NO_MATCH_SCORE
    else:
        pairs = [pair_conviviality(a, b) for a, b in combinations(profiles, 2)]
        conviviality = sum(pairs) / len(pairs)
    return TeamScore(
        coverage_hard=coverage_by_level["hard"],
        coverage_medium=coverage_by_level["medium"],
        coverage_soft=coverage_by_level["soft"],
        coverage=coverage_mean,
        conviviality=conviviality,
        total=coverage_mean + conviviality,
    )
```

La convivencia se calcula sobre los miembros **asignados** (los valores del mapa), igual
que antes sobre la lista de elegidos: sin cambio de comportamiento ahí.

### `compose_team` — el cambio mínimo

Se sustituye la lista `chosen` por un mapa ordenado por nivel, que es lo que el greedy ya
recorría:

```python
chosen_by_level: dict[str, Agent] = {}          # era: chosen: list[Agent]
...
chosen_by_level[level] = best                   # era: chosen.append(best)
...
team = Team(
    id=str(uuid4()),
    member_ids=[agent.id for agent in chosen_by_level.values()],
    score=team_score(
        required,
        {level: agent.profile for level, agent in chosen_by_level.items()},
    ),
    created_at=now,
    updated_at=now,
)
```

`dict` preserva el orden de inserción, así que `member_ids` sigue saliendo en orden
`hard → medium → soft`. Los `break`/`continue` actuales (sin candidatos, o nivel no `hard`
sin cobertura) dejan ese nivel **fuera** del mapa → cobertura `0.0` (R8).

## 4. Coherencia titular ↔ líneas (R14)

- Las **líneas** de la explicación salen de `CandidateScore.score` de los candidatos
  `selected`, que es `best_level_coverage(required, miembro, nivel)[1]` = `level_coverage`
  del miembro en **su** nivel.
- Los **números del titular** salen de `TeamScore`, que con la corrección es exactamente
  `level_coverage` del miembro de ese nivel.
- Por construcción son el mismo número, sin tocar `team_explanation.py` ni
  `team_result.py`. El test T11 lo fija: compara los tres pares `nivel → número` del
  titular con las tres líneas y exige que coincidan.

## 5. El caso de regresión (datos exactos)

```python
required     = RequiredProfile(astronaut, planner, symbolist)
astronauta   = AgentProfile(astronaut, planner, symbolist)      # slot hard   → 1.00
planificador = AgentProfile(planner, dreambuilder, futurist)    # slot medium → 0.75
constructor  = AgentProfile(revolutionary, symbolist, futurist) # slot soft   → 0.25
```

El greedy (hard → medium → soft, sin repetir agente) asigna esos tres slots con el grafo de
eklegein, y `team_score` debe dar:

- `coverage_hard == 1.0` (`astronauta`, arquetipo exacto en el mismo nivel),
- `coverage_medium == 0.75` (`planificador`: `planner` exacto pero en el nivel `hard`),
- `coverage_soft == 0.25` (`constructor`: `revolutionary` afín a `symbolist` en eklegein),
- `coverage == 2/3`,
- y el titular **no** contiene `soft 1.00`.

Es el caso que las dos correcciones necesitan: `symbolist`–`revolutionary` es arista de
eklegein y no del grafo inventado (defecto 1), y el `soft` del astronauta (exacto, `1.0`)
es justo el que inflaba el nivel ajeno (defecto 2).

## 6. Alternativas descartadas

1. **Dejar el grafo implementado y corregir los documentos.** Descartada: `docs/proyecto-coetus.md`
   §6.2 y §9 fijan eklegein como referencia del producto y eklegein es el producto del que
   se hereda el vocabulario; el documento manda sobre el código, no al revés.
2. **Copiar el `dict` de eklegein tal cual (`ARCHETYPE_RELATIONS = {...}`) y derivar
   `ARCHETYPE_PAIRS` de él.** Descartada: obliga a mantener a mano 16 aristas dirigidas y
   deja la simetría como disciplina manual. Con `ARCHETYPE_PAIRS` (8 pares no dirigidos) +
   `_build_relations()`, la simetría es **estructural** y no puede desincronizarse.
3. **Añadir un parámetro `assigned_levels: dict[str, str]` junto a la lista de perfiles.**
   Descartada: dos entradas paralelas pueden contradecirse (un perfil sin nivel, un nivel
   con dos perfiles) y `team_score` tendría que defenderlo con validaciones. El mapa
   nivel → perfil hace imposible el doble conteo por construcción.
4. **Cobertura del equipo = media solo de los niveles con miembro.** Descartada: el titular
   muestra siempre los tres niveles, así que su `cobertura` debe ser la media de los tres
   números que muestra; si no, el titular vuelve a no cuadrar consigo mismo. Un nivel sin
   miembro no está cubierto: vale `0.0`.
5. **Detectar el doble conteo restando del máximo los niveles ya usados por otro miembro.**
   Descartada: heurística frágil que depende del orden del greedy y no explica nada.

## 7. Excepciones y mapeo HTTP

| Excepción | Origen | HTTP |
|---|---|---|
| `ValidationError` (shared) | `team_score` sin miembros o con nivel desconocido | 422 |
| `UncoveredHardArchetypeError` | `compose_team` sin candidato que cubra `hard` | 409 |

No se añade ninguna excepción nueva. `UncoveredHardArchetypeError` no cambia: sigue
lanzándose cuando **ningún** agente cubre el `hard` con el grafo de eklegein (ojo: con el
grafo restaurado, `creative` **sí** cubre `astronaut`, así que el catálogo del test de
`uncovered_hard` debe usar arquetipos sin arista hacia `astronaut`).

## 8. Impacto en los tests existentes

Estos tests codificaban el grafo inventado o la firma vieja de `team_score`. Se actualizan
conservando su intención; ninguno puede quedar rojo (R19).

| Test | Por qué cambia | Ajuste |
|---|---|---|
| `test_affinity.py::TestHasAffinity::test_related_archetypes_have_affinity` | usaba `astronaut`–`planner`, par **inventado** | usar `creative`–`astronaut` (eklegein) en los dos órdenes |
| `…::test_unrelated_archetypes_have_no_affinity` | usaba `astronaut`–`creative`, que **sí** está en eklegein | usar `astronaut`–`planner` |
| `TestCoverage::test_level_coverage_related_archetype_is_between_zero_and_one` | `revolutionary` no es afín a `astronaut` en eklegein | perfil `(creative, …)` |
| `…::test_level_coverage_unrelated_archetype_is_zero` | `creative` sí es afín a `astronaut` | perfil `(planner, dreambuilder, futurist)` |
| `…::test_coverage_unrelated_profiles_is_zero` | `creative` sí es afín a `astronaut` | perfil `(revolutionary, dreambuilder, dreambuilder)` |
| `…::test_coverage_related_archetype_is_between_zero_and_one` | pasaba por accidente con el perfil actual | perfil `(creative, symbolist, futurist)` |
| `TestPairConviviality::test_related_profiles_are_more_convivial_than_clones` | los pares usados no son afines en eklegein (0.0 vs 0.0) | pares con arista de eklegein (`astronaut`–`creative`, `creative`–`planner`, `symbolist`–`revolutionary`) |
| `TestTeamScore::test_team_score_combines_coverage_and_conviviality` | firma nueva | `team_score(required, {"hard": p0, "medium": p1, "soft": p2})`; los números esperados no cambian |
| `…::test_team_score_conviviality_is_the_mean_of_pairs` | firma nueva | mismo mapa; el valor esperado lo calcula el propio test |
| `…::test_team_score_with_one_member_has_no_conviviality` | firma nueva + un solo slot: los niveles sin miembro valen `0.0` | `{"hard": profile}`; `coverage == pytest.approx(1/3)` (antes `1.0`) |
| `…::test_team_score_without_members_is_invalid` | firma nueva | `team_score(required, {})` |
| `test_composition.py::test_compose_team_leaves_out_an_already_chosen_agent` | con eklegein el greedy no llegaba a 3 miembros con ese catálogo | catálogo `o1=(symbolist, dreambuilder, futurist)`, `o2=(astronaut, philosopher, philosopher)` |
| `…::test_compose_team_falls_back_to_related_archetypes` | ídem | catálogo `r1=(creative, dreambuilder, futurist)`, `r2=(symbolist, dreambuilder, futurist)`, `r3=(futurist, dreambuilder, symbolist)` → 3 miembros y los tres niveles `> 0` |
| `test_composition_uncovered_hard.py::test_compose_team_raises_when_no_agent_covers_hard` | `creative` **sí** cubre `astronaut` en eklegein → ya no falla | catálogo `c1=(revolutionary, dreambuilder, futurist)` |

Los tests de presentación (`tests/teams/test_presentation/`) usan fakes y no se tocan: son
la prueba de que el contrato HTTP sigue igual (R15). `tests/layout/` tampoco se toca y sigue
vigilando que el dominio no importe frameworks ni logging (R12, R18).

## 9. Arquitectura

- Todo el cambio vive en `teams/domain/` (value objects y services) → la regla de
  dependencia no se roza.
- `affinity.py` sigue importando `AgentProfile` (agents) y `RequiredProfile` (tasks): es
  **vocabulario de dominio compartido**, explícitamente permitido por
  `docs/architecture.md` §«Vocabulario de dominio compartido».
- Sin IO, sin logger, sin `async`: `tests/layout/test_layer_dependencies.py` lo comprueba
  de forma estructural y los tests de pureza lo comprueban con
  `inspect.iscoroutinefunction`.
- Sin cambios en `presentation/`, `application/commands/compose_team.py`, DTOs ni esquemas
  Pydantic.

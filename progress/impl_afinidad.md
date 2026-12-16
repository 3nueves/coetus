# Implementación — Feature #3 `afinidad`

> Estado: implementada, `./init.sh` verde (174 tests). Pendiente de revisión.
> Dos correcciones de la puntuación del equipo, ambas en `teams/domain/`. Contrato
> HTTP intacto (`presentation/`, DTOs y esquemas sin cambios).

## Qué se cambió

| Fichero | Cambio |
|---|---|
| `src/coetus/teams/domain/value_objects/affinity_weights.py` | `ARCHETYPE_PAIRS` → los **8 pares de eklegein**. `_build_relations()` y `AFFINITY_WEIGHTS` sin tocar. |
| `src/coetus/teams/domain/services/affinity.py` | `team_score(required, assignment: dict[str, AgentProfile])`: cobertura del miembro de cada slot, `NO_MATCH_SCORE` si el nivel no tiene miembro, `coverage` = media de los tres, `ValidationError` si la asignación está vacía o trae un nivel desconocido. |
| `src/coetus/teams/domain/services/composition.py` | `chosen: list[Agent]` → `chosen_by_level: dict[str, Agent]`; `member_ids` sale de `chosen_by_level.values()` (orden `hard → medium → soft`) y `team_score` recibe el mapa nivel → perfil. |
| `src/coetus/teams/application/dtos/team_result.py`, `team_explanation.py` | **sin cambios**: el titular sale de `TeamScore` y las líneas de `CandidateScore`, que ahora son el mismo número por construcción. |

## Trazabilidad `R<n>` → test

| R | Test |
|---|---|
| R1 | `tests/teams/test_domain/test_affinity_weights.py::TestArchetypePairs::test_pairs_are_exactly_the_eight_eklegein_pairs`; `…::TestArchetypeRelations::test_relations_have_sixteen_directed_edges`, `…::test_relations_match_the_declared_pairs` |
| R2 | `tests/teams/test_domain/test_affinity.py::TestHasAffinity::test_every_eklegein_pair_has_affinity_in_both_orders`, `…::test_related_archetypes_have_affinity` |
| R3 | `tests/teams/test_domain/test_affinity.py::TestHasAffinity::test_unrelated_archetypes_have_no_affinity` (`astronaut`–`planner`, `creative`–`dreambuilder`) |
| R4 | `tests/teams/test_domain/test_affinity.py::TestHasAffinity::test_same_archetype_is_not_affinity` |
| R5 | `tests/teams/test_domain/test_affinity.py::TestCoverage::test_level_coverage_related_archetype_in_soft_is_discounted` (`constructor` en `soft` == 0.25), `…::test_level_coverage_exact_archetype_in_its_own_level_is_one`, `…::test_level_coverage_related_archetype_is_between_zero_and_one` |
| R6 | `tests/teams/test_domain/test_team_score_slots.py::TestTeamScoreBySlots::test_each_level_scores_with_the_profile_assigned_to_it` (1.0 / 0.75 / 0.25, `coverage` 2/3) |
| R7 | `…::test_a_member_does_not_inflate_the_level_it_is_not_assigned_to` (`{"hard": astronauta}` → `coverage_soft == 0.0`), `tests/teams/test_domain/test_composition_slot_coverage.py::TestCompositionPurity::test_no_agent_is_assigned_to_two_levels` |
| R8 | `…::test_a_level_without_member_scores_zero_and_coverage_is_the_mean`, `…::test_a_member_does_not_inflate_the_level_it_is_not_assigned_to` |
| R9 | `…::test_a_level_without_member_scores_zero_and_coverage_is_the_mean` (media de los tres niveles), `…::test_each_level_scores_with_the_profile_assigned_to_it` |
| R10 | `…::test_one_member_has_no_conviviality`; `tests/teams/test_domain/test_affinity.py::TestTeamScore::test_team_score_with_one_member_has_no_conviviality` |
| R11 | `…::test_without_members_is_invalid`; `…::TestTeamScore::test_team_score_without_members_is_invalid` |
| R12 | `tests/teams/test_domain/test_team_score_slots.py::TestTeamScorePurity::test_team_score_is_sync_and_io_free`, `…::test_affinity_module_imports_no_io_or_logging`; `tests/teams/test_domain/test_affinity.py::TestPurity::test_affinity_functions_are_sync_and_io_free`; `tests/layout/test_layer_dependencies.py` |
| R13 | `…::test_unknown_level_is_invalid` (`{"hard": p, "expert": p}`) |
| R14 | `tests/teams/test_domain/test_composition_slot_coverage.py::TestSlotCoverageComposition::test_headline_and_lines_agree_on_every_level`, `…::test_the_headline_shows_the_slot_coverage_of_each_member`, `…::test_the_lines_are_the_score_of_the_member_of_each_level` |
| R15 | `tests/teams/test_presentation/test_teams_routes.py` (sin cambios, en verde: mismos campos y mismo 200) |
| R16 | `tests/teams/test_domain/test_composition_slot_coverage.py::TestRelatedFallbackComposition::test_related_archetypes_fill_the_three_levels` (0.5 / 0.375 / 0.25); `tests/teams/test_domain/test_composition.py::test_compose_team_falls_back_to_related_archetypes` |
| R17 | `tests/teams/test_domain/test_composition_slot_coverage.py::TestCompositionPurity::test_no_agent_is_assigned_to_two_levels`; `tests/teams/test_domain/test_composition.py::test_compose_team_does_not_repeat_agent`, `…::test_compose_team_leaves_out_an_already_chosen_agent` |
| R18 | `tests/teams/test_domain/test_composition_slot_coverage.py::TestCompositionPurity::test_compose_team_is_sync_and_io_free`, `…::test_composition_module_imports_no_io_or_logging`; `tests/layout/test_layer_dependencies.py` |
| R19 | `./init.sh` → **174 passed** (148 de partida + 26 nuevos); `tests/teams/test_domain/` actualizado, ninguno rojo |

## Tests existentes actualizados (conservando su intención)

| Test | Ajuste |
|---|---|
| `test_affinity.py::TestHasAffinity::test_related_archetypes_have_affinity` | `astronaut`–`planner` (par inventado) → `creative`–`astronaut` (eklegein), dos órdenes |
| `…::test_unrelated_archetypes_have_no_affinity` | `astronaut`–`creative` (sí está en eklegein) → `astronaut`–`planner` y `creative`–`dreambuilder` |
| `TestCoverage::test_level_coverage_related_archetype_is_between_zero_and_one` | perfil `hard=creative` |
| `…::test_level_coverage_unrelated_archetype_is_zero` | perfil `(planner, dreambuilder, futurist)` |
| `…::test_coverage_unrelated_profiles_is_zero` | perfil `(revolutionary, dreambuilder, dreambuilder)` |
| `…::test_coverage_related_archetype_is_between_zero_and_one` | perfil `(creative, symbolist, futurist)` |
| `TestPairConviviality::test_related_profiles_are_more_convivial_than_clones` | pares con arista de eklegein (`astronaut`–`creative`, `creative`–`planner`, `symbolist`–`revolutionary`) |
| `TestTeamScore::*` | llamadas con el mapa `{"hard": …, "medium": …, "soft": …}`; un solo slot → `coverage == pytest.approx(1/3)`; `{}` para el equipo vacío |
| `test_composition.py::test_compose_team_leaves_out_an_already_chosen_agent` | catálogo `o1=(symbolist, dreambuilder, futurist)`, `o2=(astronaut, philosopher, philosopher)` |
| `…::test_compose_team_falls_back_to_related_archetypes` | catálogo `r1=(creative, …)`, `r2=(symbolist, …)`, `r3=(futurist, …)` |
| `test_composition_uncovered_hard.py::test_compose_team_raises_when_no_agent_covers_hard` | catálogo `c1=(revolutionary, dreambuilder, futurist)` (`creative` sí cubre `astronaut` en eklegein) |

## Notas

- Sin cambios en `routes.py` ni `schemas.py`: **no** se ejecutó `scripts/export_openapi.py`.
- `ruff check src tests` → limpio. `ruff format --check` marca el repo entero (94 ficheros, incluidos
  los preexistentes): se mantiene el estilo del repositorio (sin línea en blanco tras la docstring).
- Feature **no** marcada como `done`; sin `git commit`.

"""Tests del grafo de complementariedad entre arquetipos y de sus pesos."""
from coetus.teams.domain.value_objects.affinity_weights import (
    AFFINITY_WEIGHTS,
    ARCHETYPE_PAIRS,
    ARCHETYPE_RELATIONS,
)

EKLEGEIN_PAIRS = {
    frozenset({"creative", "planner"}),
    frozenset({"creative", "astronaut"}),
    frozenset({"symbolist", "revolutionary"}),
    frozenset({"symbolist", "planner"}),
    frozenset({"astronaut", "philosopher"}),
    frozenset({"revolutionary", "dreambuilder"}),
    frozenset({"dreambuilder", "futurist"}),
    frozenset({"philosopher", "futurist"}),
}

EKLEGEIN_ARCHETYPES = {
    "creative",
    "planner",
    "astronaut",
    "philosopher",
    "symbolist",
    "revolutionary",
    "dreambuilder",
    "futurist",
}


class TestArchetypePairs:
    def test_pairs_are_exactly_the_eight_eklegein_pairs(self) -> None:
        """Los pares declarados son exactamente los ocho pares de eklegein."""
        assert len(ARCHETYPE_PAIRS) == 8
        assert {frozenset(pair) for pair in ARCHETYPE_PAIRS} == EKLEGEIN_PAIRS

    def test_pairs_have_no_duplicates(self) -> None:
        """Ningún par se repite: no hay aristas redundantes."""
        assert len({frozenset(pair) for pair in ARCHETYPE_PAIRS}) == len(ARCHETYPE_PAIRS)


class TestArchetypeRelations:
    def test_relations_have_eight_archetypes_with_two_neighbours_each(self) -> None:
        """Cada uno de los ocho arquetipos de eklegein tiene exactamente dos vecinos."""
        assert set(ARCHETYPE_RELATIONS) == EKLEGEIN_ARCHETYPES
        assert all(len(neighbours) == 2 for neighbours in ARCHETYPE_RELATIONS.values())

    def test_relations_have_sixteen_directed_edges(self) -> None:
        """El grafo tiene las 16 aristas dirigidas: cada par, en los dos sentidos."""
        directed_edges = sum(len(neighbours) for neighbours in ARCHETYPE_RELATIONS.values())
        assert directed_edges == 16

    def test_relations_match_the_declared_pairs(self) -> None:
        """Las relaciones son los ocho pares del grafo, en los dos sentidos."""
        edges = {
            frozenset({archetype, neighbour})
            for archetype, neighbours in ARCHETYPE_RELATIONS.items()
            for neighbour in neighbours
        }
        assert edges == EKLEGEIN_PAIRS

    def test_relations_are_symmetric(self) -> None:
        """Cada arista está declarada en los dos sentidos."""
        for archetype, neighbours in ARCHETYPE_RELATIONS.items():
            for neighbour in neighbours:
                assert archetype in ARCHETYPE_RELATIONS[neighbour]

    def test_affinity_weights_are_unchanged(self) -> None:
        """Los pesos de nivel siguen siendo los de eklegein."""
        assert AFFINITY_WEIGHTS == {
            ("hard", "hard"): 1.0,
            ("hard", "medium"): 0.75,
            ("medium", "hard"): 0.75,
            ("hard", "soft"): 0.5,
            ("soft", "hard"): 0.5,
            ("medium", "medium"): 0.5,
            ("medium", "soft"): 0.25,
            ("soft", "medium"): 0.25,
            ("soft", "soft"): 0.25,
        }

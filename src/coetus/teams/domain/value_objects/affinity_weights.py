"""Grafo de complementariedad entre arquetipos y pesos de afinidad por nivel."""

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


def _build_relations() -> dict[str, list[str]]:
    """Construye el grafo simétrico de complementariedad a partir de los pares."""
    relations: dict[str, list[str]] = {}
    for left, right in ARCHETYPE_PAIRS:
        relations.setdefault(left, []).append(right)
        relations.setdefault(right, []).append(left)
    return relations


ARCHETYPE_RELATIONS: dict[str, list[str]] = _build_relations()

AFFINITY_WEIGHTS: dict[tuple[str, str], float] = {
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

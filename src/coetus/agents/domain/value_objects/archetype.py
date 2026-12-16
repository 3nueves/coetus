"""Value object del arquetipo: los ocho arquetipos de eklegein."""
from dataclasses import dataclass

from coetus.agents.domain.exceptions.agent import InvalidProfileError

VALID_ARCHETYPES = frozenset(
    {
        "creative",
        "symbolist",
        "astronaut",
        "revolutionary",
        "planner",
        "dreambuilder",
        "philosopher",
        "futurist",
    }
)


@dataclass(frozen=True)
class Archetype:
    """Arquetipo válido del catálogo de perfiles."""

    value: str

    def __post_init__(self) -> None:
        if self.value not in VALID_ARCHETYPES:
            raise InvalidProfileError(f"arquetipo desconocido: {self.value}")

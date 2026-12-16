"""Value object del nivel de exigencia de un arquetipo."""
from dataclasses import dataclass

from coetus.agents.domain.exceptions.agent import InvalidProfileError

VALID_LEVELS = frozenset({"hard", "medium", "soft"})


@dataclass(frozen=True)
class ArchetypeLevel:
    """Nivel de un arquetipo: hard, medium o soft."""

    value: str

    def __post_init__(self) -> None:
        if self.value not in VALID_LEVELS:
            raise InvalidProfileError(f"nivel de arquetipo desconocido: {self.value}")

"""Value object de la criticidad (impacto) de una tarea."""
from dataclasses import dataclass

from coetus.tasks.domain.exceptions.task import InvalidCriticityError

VALID_CRITICITIES = frozenset({"must", "should", "could"})


@dataclass(frozen=True)
class Criticity:
    """Impacto de una tarea en el objetivo: must, should o could."""

    value: str

    def __post_init__(self) -> None:
        if self.value not in VALID_CRITICITIES:
            raise InvalidCriticityError(f"criticidad desconocida: {self.value}")

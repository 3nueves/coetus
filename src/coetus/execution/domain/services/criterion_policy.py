"""Reglas puras del criterio de una unidad: qué intérpretes pueden ejecutarlo."""
from collections.abc import Sequence
from dataclasses import dataclass

from coetus.shared.domain.exceptions import ValidationError

DEFAULT_ALLOWED_COMMANDS: tuple[str, ...] = (
    "python",
    "python3",
    "pytest",
    "node",
    "npm test",
    "make",
)
CRITERION_NOT_ALLOWED_REASON = "el criterio no empieza por un intérprete permitido"
EMPTY_CRITERION_REASON = "el criterio de la unidad está vacío"


@dataclass(frozen=True)
class CriterionDecision:
    """Decisión sobre el criterio de una unidad: si se puede ejecutar y, si no, por qué no."""

    allowed: bool
    reason: str = ""

    def __post_init__(self) -> None:
        if not self.allowed and not self.reason.strip():
            raise ValidationError("una decisión rechazada necesita un motivo")

    @classmethod
    def allow(cls) -> "CriterionDecision":
        """Decisión de un criterio que sí se puede ejecutar."""
        return cls(allowed=True)

    @classmethod
    def reject(cls, reason: str) -> "CriterionDecision":
        """Decisión de un criterio que no se puede ejecutar, con su motivo."""
        return cls(allowed=False, reason=reason)


def parse_allowed_commands(raw: str) -> list[str]:
    """Interpreta el ajuste (entradas separadas por comas) y descarta las entradas vacías."""
    return [entry.strip() for entry in raw.split(",") if entry.strip()]


def check_criterion(criterion: str, allowed_commands: Sequence[str]) -> CriterionDecision:
    """Decide si un criterio se puede ejecutar comparando su primer intérprete."""
    tokens = criterion.split()
    if not tokens:
        return CriterionDecision.reject(EMPTY_CRITERION_REASON)
    for entry in allowed_commands:
        prefix = entry.split()
        if prefix and tokens[: len(prefix)] == prefix:
            return CriterionDecision.allow()
    return CriterionDecision.reject(f"{CRITERION_NOT_ALLOWED_REASON}: {' '.join(tokens)}")

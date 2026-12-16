"""Entidad Team y value object TeamScore."""
from dataclasses import dataclass
from datetime import datetime

from coetus.shared.domain.exceptions import ValidationError

MIN_SCORE = 0.0
MAX_SCORE = 1.0


@dataclass(frozen=True)
class TeamScore:
    """Puntuación de un equipo: cobertura por nivel y convivencia por pares."""

    coverage_hard: float
    coverage_medium: float
    coverage_soft: float
    coverage: float
    conviviality: float
    total: float

    def __post_init__(self) -> None:
        for name in ("coverage_hard", "coverage_medium", "coverage_soft", "coverage"):
            value = getattr(self, name)
            if not MIN_SCORE <= value <= MAX_SCORE:
                raise ValidationError(f"{name} fuera de rango: {value}")
        if not MIN_SCORE <= self.conviviality <= MAX_SCORE:
            raise ValidationError(f"conviviality fuera de rango: {self.conviviality}")
        if self.total < MIN_SCORE:
            raise ValidationError(f"total fuera de rango: {self.total}")


@dataclass
class Team:
    """Equipo compuesto para una tarea: miembros elegidos y puntuación."""

    id: str
    member_ids: list[str]
    score: TeamScore
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        if not self.member_ids:
            raise ValidationError("un equipo no puede quedarse sin miembros")

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Team):
            return NotImplemented
        return self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)

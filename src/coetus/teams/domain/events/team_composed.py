"""Evento de dominio emitido al componer un equipo."""
from dataclasses import dataclass

from coetus.shared.domain.events import DomainEvent

TEAM_COMPOSED = "TeamComposed"


@dataclass(frozen=True)
class TeamComposed(DomainEvent):
    """Hecho ocurrido cuando un equipo queda compuesto para una tarea."""

    @classmethod
    def for_team(
        cls,
        team_id: str,
        task_id: str,
        member_ids: list[str],
        total_score: float,
    ) -> "TeamComposed":
        """Crea el evento de composición de un equipo."""
        return cls.create(
            event_type=TEAM_COMPOSED,
            aggregate_id=team_id,
            aggregate_type="Team",
            payload={
                "task_id": task_id,
                "member_ids": list(member_ids),
                "total_score": total_score,
            },
        )

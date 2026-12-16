"""Puerto local para leer el equipo compuesto de una tarea."""
from abc import ABC, abstractmethod

from coetus.teams.domain.entities.team import Team


class TeamReader(ABC):
    """Lee el equipo compuesto de una tarea."""

    @abstractmethod
    async def find_team_for_task(self, task_id: str) -> Team | None: ...

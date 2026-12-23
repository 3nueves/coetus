"""Puerto de persistencia de equipos."""
from abc import ABC, abstractmethod

from coetus.teams.domain.entities.team import Team


class TeamRepository(ABC):
    """Guarda y recupera equipos compuestos."""

    @abstractmethod
    async def save(self, team: Team, task_id: str) -> None: ...

    @abstractmethod
    async def find_by_id(self, team_id: str) -> Team | None: ...

    @abstractmethod
    async def list_by_task(self, task_id: str) -> list[Team]: ...

    @abstractmethod
    async def list_assigned_task_ids(self) -> set[str]: ...

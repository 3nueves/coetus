"""Adaptador cross-module: lee el equipo compuesto de una tarea."""
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.execution.application.interfaces.team_reader import TeamReader
from coetus.teams.domain.entities.team import Team
from coetus.teams.infrastructure.repositories.team_repository import SQLAlchemyTeamRepository


class TeamReadAdapter(TeamReader):
    """Delega en el repositorio de equipos."""

    def __init__(self, session: AsyncSession) -> None:
        self._repo = SQLAlchemyTeamRepository(session)

    async def find_team_for_task(self, task_id: str) -> Team | None:
        """Devuelve el equipo más reciente de la tarea, o None."""
        teams = await self._repo.list_by_task(task_id)
        return teams[-1] if teams else None

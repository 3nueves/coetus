"""Repositorio SQLAlchemy de equipos."""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.teams.application.interfaces.team_repository import TeamRepository
from coetus.teams.domain.entities.team import Team, TeamScore
from coetus.teams.infrastructure.persistence.models import TeamModel


class SQLAlchemyTeamRepository(TeamRepository):
    """Guarda y recupera equipos en la base de datos."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, team: Team, task_id: str) -> None:
        """Inserta el equipo asociado a su tarea."""
        self._session.add(self.entity_to_model(team, task_id))
        await self._session.flush()

    async def find_by_id(self, team_id: str) -> Team | None:
        """Busca un equipo por su identificador."""
        stmt = select(TeamModel).where(TeamModel.id == team_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self.model_to_entity(model) if model is not None else None

    async def list_by_task(self, task_id: str) -> list[Team]:
        """Lista los equipos compuestos para una tarea."""
        stmt = (
            select(TeamModel)
            .where(TeamModel.task_id == task_id)
            .order_by(TeamModel.created_at, TeamModel.id)
        )
        result = await self._session.execute(stmt)
        return [self.model_to_entity(model) for model in result.scalars().all()]

    async def list_assigned_task_ids(self) -> set[str]:
        """Devuelve los identificadores de las tareas que ya tienen equipo."""
        stmt = select(TeamModel.task_id).distinct()
        result = await self._session.execute(stmt)
        return set(result.scalars().all())

    @staticmethod
    def entity_to_model(team: Team, task_id: str) -> TeamModel:
        """Convierte la entidad de dominio en modelo SQLAlchemy."""
        return TeamModel(
            id=team.id,
            task_id=task_id,
            member_ids=list(team.member_ids),
            coverage_hard=team.score.coverage_hard,
            coverage_medium=team.score.coverage_medium,
            coverage_soft=team.score.coverage_soft,
            coverage=team.score.coverage,
            conviviality=team.score.conviviality,
            total=team.score.total,
            created_at=team.created_at,
            updated_at=team.updated_at,
        )

    @staticmethod
    def model_to_entity(model: TeamModel) -> Team:
        """Convierte el modelo SQLAlchemy en entidad de dominio."""
        return Team(
            id=model.id,
            member_ids=list(model.member_ids),
            score=TeamScore(
                coverage_hard=model.coverage_hard,
                coverage_medium=model.coverage_medium,
                coverage_soft=model.coverage_soft,
                coverage=model.coverage,
                conviviality=model.conviviality,
                total=model.total,
            ),
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

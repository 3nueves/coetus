"""Tests del repositorio SQLAlchemy de equipos contra SQLite in-memory."""
from datetime import datetime, timezone

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.teams.domain.entities.team import Team, TeamScore
from coetus.teams.infrastructure.repositories.team_repository import SQLAlchemyTeamRepository


def _team(team_id: str) -> Team:
    """Construye un equipo con su puntuación."""
    now = datetime.now(timezone.utc)
    return Team(
        id=team_id,
        member_ids=["a1", "a2", "a3"],
        score=TeamScore(
            coverage_hard=1.0,
            coverage_medium=0.75,
            coverage_soft=0.5,
            coverage=0.75,
            conviviality=0.42,
            total=1.17,
        ),
        created_at=now,
        updated_at=now,
    )


class TestSQLAlchemyTeamRepository:
    async def test_saves_a_team_linked_to_its_task(self, db_session: AsyncSession) -> None:
        """El equipo guardado se recupera con sus miembros y su puntuación."""
        repository = SQLAlchemyTeamRepository(db_session)
        await repository.save(_team("team-1"), "task-1")

        found = await repository.find_by_id("team-1")

        assert found is not None
        assert found.member_ids == ["a1", "a2", "a3"]
        assert found.score.coverage_hard == 1.0
        assert found.score.total == pytest.approx(1.17)

    async def test_returns_none_for_an_unknown_id(self, db_session: AsyncSession) -> None:
        """Un identificador desconocido no devuelve ningún equipo."""
        repository = SQLAlchemyTeamRepository(db_session)

        assert await repository.find_by_id("missing") is None

    async def test_lists_the_teams_of_a_task(self, db_session: AsyncSession) -> None:
        """Los equipos se filtran por la tarea que los pidió."""
        repository = SQLAlchemyTeamRepository(db_session)
        await repository.save(_team("team-1"), "task-1")
        await repository.save(_team("team-2"), "task-2")

        teams = await repository.list_by_task("task-1")

        assert [team.id for team in teams] == ["team-1"]

    async def test_a_task_without_teams_lists_nothing(self, db_session: AsyncSession) -> None:
        """Una tarea sin equipos no devuelve ninguno."""
        repository = SQLAlchemyTeamRepository(db_session)

        assert await repository.list_by_task("task-1") == []

    async def test_lists_the_task_ids_that_already_have_a_team(
        self, db_session: AsyncSession
    ) -> None:
        """Los identificadores de tareas con equipo salen una vez, sin repetir."""
        repository = SQLAlchemyTeamRepository(db_session)
        await repository.save(_team("team-1"), "task-1")
        await repository.save(_team("team-2"), "task-1")
        await repository.save(_team("team-3"), "task-2")

        assigned = await repository.list_assigned_task_ids()

        assert assigned == {"task-1", "task-2"}

    async def test_a_task_without_a_team_is_not_listed(self, db_session: AsyncSession) -> None:
        """Una tarea sin equipo no aparece en los identificadores repartidos."""
        repository = SQLAlchemyTeamRepository(db_session)
        await repository.save(_team("team-1"), "task-1")

        assigned = await repository.list_assigned_task_ids()

        assert "task-2" not in assigned

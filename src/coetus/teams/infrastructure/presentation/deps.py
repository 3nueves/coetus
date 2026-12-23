"""Inyección de dependencias del módulo teams."""
from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.shared.infrastructure.database import get_db_session as _get_db_session
from coetus.teams.application.commands.assign_teams import AssignTeams
from coetus.teams.application.commands.compose_team import ComposeTeam
from coetus.teams.infrastructure.adapters.agent_catalog_adapter import AgentCatalogAdapter
from coetus.teams.infrastructure.adapters.agent_cloner_adapter import AgentClonerAdapter
from coetus.teams.infrastructure.adapters.backlog_adapter import BacklogAdapter
from coetus.teams.infrastructure.adapters.task_read_adapter import TaskReadAdapter
from coetus.teams.infrastructure.repositories.team_repository import SQLAlchemyTeamRepository


async def get_db_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """Entrega una sesión por petición y confirma la transacción al terminar."""
    async for session in _get_db_session(request.app.state.session_factory):
        yield session
        await session.commit()


def get_team_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SQLAlchemyTeamRepository:
    """Construye el repositorio de equipos de la petición."""
    return SQLAlchemyTeamRepository(session)


def get_compose_team(
    request: Request,
    repository: Annotated[SQLAlchemyTeamRepository, Depends(get_team_repository)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ComposeTeam:
    """Construye el caso de uso que compone el equipo."""
    return ComposeTeam(
        task_reader=TaskReadAdapter(session),
        agent_catalog=AgentCatalogAdapter(session),
        team_repository=repository,
        event_bus=request.app.state.event_bus,
    )


def get_assign_teams(
    request: Request,
    repository: Annotated[SQLAlchemyTeamRepository, Depends(get_team_repository)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AssignTeams:
    """Construye el caso de uso que reparte el backlog sin equipo."""
    return AssignTeams(
        task_backlog=BacklogAdapter(session),
        agent_catalog=AgentCatalogAdapter(session),
        agent_cloner=AgentClonerAdapter(session),
        team_repository=repository,
        event_bus=request.app.state.event_bus,
    )

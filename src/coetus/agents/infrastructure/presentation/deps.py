"""Inyección de dependencias del módulo agents."""
from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.agents.application.commands.register_agent import RegisterAgent
from coetus.agents.application.queries.list_agents import ListAgents
from coetus.agents.infrastructure.repositories.agent_repository import SQLAlchemyAgentRepository
from coetus.shared.infrastructure.database import get_db_session as _get_db_session


async def get_db_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """Entrega una sesión por petición y confirma la transacción al terminar."""
    async for session in _get_db_session(request.app.state.session_factory):
        yield session
        await session.commit()


def get_agent_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SQLAlchemyAgentRepository:
    """Construye el repositorio del catálogo de la petición."""
    return SQLAlchemyAgentRepository(session)


def get_register_agent(
    request: Request,
    repository: Annotated[SQLAlchemyAgentRepository, Depends(get_agent_repository)],
) -> RegisterAgent:
    """Construye el caso de uso que registra un agente."""
    return RegisterAgent(
        agent_repository=repository,
        event_bus=request.app.state.event_bus,
    )


def get_list_agents(
    repository: Annotated[SQLAlchemyAgentRepository, Depends(get_agent_repository)],
) -> ListAgents:
    """Construye la query que lista el catálogo."""
    return ListAgents(agent_repository=repository)

"""Inyección de dependencias del módulo tasks."""
from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.shared.infrastructure.database import get_db_session as _get_db_session
from coetus.tasks.application.commands.classify_and_create_task import ClassifyAndCreateTask
from coetus.tasks.application.queries.get_task import GetTask
from coetus.tasks.application.queries.list_tasks import ListTasks
from coetus.tasks.infrastructure.repositories.task_repository import SQLAlchemyTaskRepository


async def get_db_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """Entrega una sesión por petición y confirma la transacción al terminar."""
    async for session in _get_db_session(request.app.state.session_factory):
        yield session
        await session.commit()


def get_task_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SQLAlchemyTaskRepository:
    """Construye el repositorio de tareas de la petición."""
    return SQLAlchemyTaskRepository(session)


def get_classify_and_create_task(
    request: Request,
    repository: Annotated[SQLAlchemyTaskRepository, Depends(get_task_repository)],
) -> ClassifyAndCreateTask:
    """Construye el caso de uso que clasifica la frase."""
    return ClassifyAndCreateTask(
        classifier=request.app.state.task_classifier,
        task_repository=repository,
        event_bus=request.app.state.event_bus,
        confidence_threshold=request.app.state.confidence_threshold,
    )


def get_get_task(
    repository: Annotated[SQLAlchemyTaskRepository, Depends(get_task_repository)],
) -> GetTask:
    """Construye la query que lee una tarea."""
    return GetTask(task_repository=repository)


def get_list_tasks(
    repository: Annotated[SQLAlchemyTaskRepository, Depends(get_task_repository)],
) -> ListTasks:
    """Construye la query que lista tareas."""
    return ListTasks(task_repository=repository)

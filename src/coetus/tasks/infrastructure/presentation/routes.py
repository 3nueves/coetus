"""Rutas HTTP del módulo tasks."""
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from coetus.shared.infrastructure.presentation.api_key import require_api_key
from coetus.tasks.application.commands.classify_and_create_task import ClassifyAndCreateTask
from coetus.tasks.application.queries.get_task import GetTask
from coetus.tasks.application.queries.list_tasks import ListTasks
from coetus.tasks.infrastructure.presentation.deps import (
    get_classify_and_create_task,
    get_get_task,
    get_list_tasks,
)
from coetus.tasks.infrastructure.presentation.schemas import (
    CreateTaskRequest,
    TaskListResponse,
    TaskResponse,
)

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_api_key)])
async def create_task(
    body: CreateTaskRequest,
    use_case: Annotated[ClassifyAndCreateTask, Depends(get_classify_and_create_task)],
) -> TaskListResponse:
    """Clasifica la frase y crea una o más tareas."""
    return TaskListResponse.from_dto(await use_case.execute(body.text))


@router.get("")
async def list_tasks(
    use_case: Annotated[ListTasks, Depends(get_list_tasks)],
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=100)] = 20,
) -> TaskListResponse:
    """Lista las tareas más recientes primero."""
    return TaskListResponse.from_dto(await use_case.execute(page=page, per_page=per_page))


@router.get("/{task_id}")
async def get_task(
    task_id: str,
    use_case: Annotated[GetTask, Depends(get_get_task)],
) -> TaskResponse:
    """Devuelve una tarea por su identificador."""
    return TaskResponse.from_dto(await use_case.execute(task_id))

"""Rutas HTTP del módulo execution (la ejecución)."""
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.execution.application.commands.launch_execution import LaunchExecution
from coetus.execution.application.queries.get_execution import GetExecution
from coetus.execution.infrastructure.presentation.deps import (
    get_db_session,
    get_get_execution,
    get_launch_execution,
    get_schedule_execution,
)
from coetus.execution.infrastructure.presentation.schemas import (
    ExecutionResponse,
    LaunchExecutionRequest,
)
from coetus.shared.infrastructure.presentation.api_key import require_api_key

router = APIRouter(prefix="/api/v1/executions", tags=["executions"])


@router.post("", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(require_api_key)])
async def launch_execution(
    body: LaunchExecutionRequest,
    use_case: Annotated[LaunchExecution, Depends(get_launch_execution)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    schedule: Annotated[Callable[[str], None], Depends(get_schedule_execution)],
) -> ExecutionResponse:
    """Crea la ejecución y encola su tarea de fondo."""
    result = await use_case.execute(body.contract_id, body.workspace)
    await session.commit()
    schedule(result.execution_id)
    return ExecutionResponse.from_dto(result)


@router.get("/{execution_id}")
async def get_execution(
    execution_id: str,
    use_case: Annotated[GetExecution, Depends(get_get_execution)],
) -> ExecutionResponse:
    """Devuelve el estado de la ejecución y el resultado de cada unidad."""
    return ExecutionResponse.from_dto(await use_case.execute(execution_id))

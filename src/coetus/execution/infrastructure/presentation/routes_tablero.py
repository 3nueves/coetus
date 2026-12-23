"""Rutas HTML del tablero: una página que lee ejecuciones y unidades (solo lectura)."""
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse

from coetus.execution.application.dtos.execution_dto import ExecutionDTO
from coetus.execution.application.queries.list_executions import ListExecutions
from coetus.execution.application.queries.list_unit_titles import ListUnitTitles
from coetus.execution.infrastructure.presentation.deps import (
    get_list_executions,
    get_list_unit_titles,
)
from coetus.execution.infrastructure.presentation.tablero_view import (
    index_titles,
    parse_limit,
    render_board,
    render_page,
)

router = APIRouter(tags=["tablero"])

CACHE = {"Cache-Control": "no-store"}


async def _load_board(
    list_executions: ListExecutions,
    list_unit_titles: ListUnitTitles,
    limit: str | None,
) -> tuple[list[ExecutionDTO], dict[str, dict[str, str]]]:
    """Lee las ejecuciones y, con ellas, los títulos de sus unidades: DOS lecturas."""
    executions = await list_executions.execute(parse_limit(limit))
    unit_titles = await list_unit_titles.execute([item.contract_id for item in executions])
    return executions, index_titles(unit_titles)


@router.get("/tablero", include_in_schema=False)
async def tablero(
    executions_use_case: Annotated[ListExecutions, Depends(get_list_executions)],
    titles_use_case: Annotated[ListUnitTitles, Depends(get_list_unit_titles)],
    limit: str | None = None,
) -> HTMLResponse:
    """Sirve la página del tablero con las ejecuciones recientes y sus unidades."""
    executions, titles = await _load_board(executions_use_case, titles_use_case, limit)
    return HTMLResponse(render_page(executions, titles), headers=CACHE)


@router.get("/tablero/parcial", include_in_schema=False)
async def tablero_parcial(
    executions_use_case: Annotated[ListExecutions, Depends(get_list_executions)],
    titles_use_case: Annotated[ListUnitTitles, Depends(get_list_unit_titles)],
    limit: str | None = None,
) -> HTMLResponse:
    """Sirve solo el contenido del tablero, para el auto-refresco."""
    executions, titles = await _load_board(executions_use_case, titles_use_case, limit)
    return HTMLResponse(render_board(executions, titles), headers=CACHE)

"""Rutas HTTP del módulo teams."""
from typing import Annotated

from fastapi import APIRouter, Depends

from coetus.shared.infrastructure.presentation.api_key import require_api_key
from coetus.teams.application.commands.assign_teams import AssignTeams
from coetus.teams.application.commands.compose_team import ComposeTeam
from coetus.teams.infrastructure.presentation.deps import get_assign_teams, get_compose_team
from coetus.teams.infrastructure.presentation.schemas import (
    AssignmentResponse,
    ComposeTeamRequest,
    TeamResponse,
)

router = APIRouter(prefix="/api/v1/teams", tags=["teams"])


@router.post("/compose", dependencies=[Depends(require_api_key)])
async def compose_team(
    body: ComposeTeamRequest,
    use_case: Annotated[ComposeTeam, Depends(get_compose_team)],
) -> TeamResponse:
    """Compone el equipo de la tarea y explica el porqué."""
    return TeamResponse.from_dto(await use_case.execute(body.task_id))


@router.post("/assign", dependencies=[Depends(require_api_key)])
async def assign_teams(
    use_case: Annotated[AssignTeams, Depends(get_assign_teams)],
) -> AssignmentResponse:
    """Reparte todas las tareas sin equipo en una sola operación."""
    return AssignmentResponse.from_dto(await use_case.execute())

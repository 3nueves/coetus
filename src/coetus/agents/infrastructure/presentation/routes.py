"""Rutas HTTP del módulo agents."""
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from coetus.agents.application.commands.register_agent import RegisterAgent
from coetus.agents.application.queries.list_agents import ListAgents
from coetus.agents.infrastructure.presentation.deps import get_list_agents, get_register_agent
from coetus.agents.infrastructure.presentation.schemas import (
    AgentListResponse,
    AgentResponse,
    RegisterAgentRequest,
)
from coetus.shared.infrastructure.presentation.api_key import require_api_key

router = APIRouter(prefix="/api/v1/agents", tags=["agents"])


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_api_key)])
async def register_agent(
    body: RegisterAgentRequest,
    use_case: Annotated[RegisterAgent, Depends(get_register_agent)],
) -> AgentResponse:
    """Registra un agente con su perfil de arquetipos."""
    result = await use_case.execute(
        name=body.name,
        hard=body.hard,
        medium=body.medium,
        soft=body.soft,
    )
    return AgentResponse.from_dto(result)


@router.get("")
async def list_agents(
    use_case: Annotated[ListAgents, Depends(get_list_agents)],
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AgentListResponse:
    """Devuelve el catálogo de agentes con el perfil de cada uno."""
    return AgentListResponse.from_dto(await use_case.execute(page=page, per_page=per_page))

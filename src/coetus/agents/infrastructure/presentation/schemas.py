"""Schemas Pydantic del módulo agents."""
from datetime import datetime

from pydantic import BaseModel, Field

from coetus.agents.application.dtos.agent_list_result import AgentListResult
from coetus.agents.application.dtos.agent_result import AgentResult


class RegisterAgentRequest(BaseModel):
    """Perfil del agente que se da de alta en el catálogo."""

    name: str = Field(..., min_length=1, max_length=255, examples=["Astronauta de backend"])
    hard: str = Field(..., examples=["astronaut"])
    medium: str = Field(..., examples=["planner"])
    soft: str = Field(..., examples=["symbolist"])


class AgentResponse(BaseModel):
    """Agente del catálogo con su perfil."""

    id: str
    name: str
    hard: str
    medium: str
    soft: str
    created_at: datetime

    @classmethod
    def from_dto(cls, dto: AgentResult) -> "AgentResponse":
        """Convierte el DTO en respuesta HTTP."""
        return cls(
            id=dto.id,
            name=dto.name,
            hard=dto.hard,
            medium=dto.medium,
            soft=dto.soft,
            created_at=dto.created_at,
        )


class AgentListResponse(BaseModel):
    """Página del catálogo de agentes."""

    items: list[AgentResponse]
    total: int
    page: int
    per_page: int

    @classmethod
    def from_dto(cls, dto: AgentListResult) -> "AgentListResponse":
        """Convierte el DTO en respuesta HTTP."""
        return cls(
            items=[AgentResponse.from_dto(item) for item in dto.items],
            total=dto.total,
            page=dto.page,
            per_page=dto.per_page,
        )

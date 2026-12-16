"""DTO de una lista paginada de agentes."""
from dataclasses import dataclass

from coetus.agents.application.dtos.agent_result import AgentResult


@dataclass(frozen=True)
class AgentListResult:
    """Página de agentes con su total."""

    items: list[AgentResult]
    total: int
    page: int
    per_page: int

"""Query que lista el catálogo de agentes."""
from coetus.agents.application.dtos.agent_list_result import AgentListResult
from coetus.agents.application.dtos.agent_result import AgentResult
from coetus.agents.application.interfaces.agent_repository import AgentRepository

DEFAULT_PAGE = 1
DEFAULT_PER_PAGE = 20


class ListAgents:
    """Devuelve el catálogo de agentes con el perfil de cada uno."""

    def __init__(self, agent_repository: AgentRepository | None = None) -> None:
        self._agent_repo = agent_repository

    async def execute(
        self,
        page: int = DEFAULT_PAGE,
        per_page: int = DEFAULT_PER_PAGE,
    ) -> AgentListResult:
        """Devuelve una página de agentes con el total del catálogo."""
        total = await self._agent_repo.count()
        offset = (page - 1) * per_page
        agents = await self._agent_repo.find_all(limit=per_page, offset=offset)
        return AgentListResult(
            items=[AgentResult.from_entity(agent) for agent in agents],
            total=total,
            page=page,
            per_page=per_page,
        )

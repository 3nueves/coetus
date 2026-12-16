"""Caso de uso que registra un agente en el catálogo."""
from datetime import datetime, timezone
from uuid import uuid4

from coetus.agents.application.dtos.agent_result import AgentResult
from coetus.agents.application.interfaces.agent_repository import AgentRepository
from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.events.agent_registered import AgentRegistered
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.shared.application.interfaces.event_bus import EventBus


class RegisterAgent:
    """Da de alta un agente con su perfil de arquetipos."""

    def __init__(
        self,
        agent_repository: AgentRepository | None = None,
        event_bus: EventBus | None = None,
    ) -> None:
        self._agent_repo = agent_repository
        self._event_bus = event_bus

    async def execute(self, name: str, hard: str, medium: str, soft: str) -> AgentResult:
        """Valida el perfil, guarda el agente y devuelve su vista."""
        now = datetime.now(timezone.utc)
        agent = Agent(
            id=str(uuid4()),
            name=name,
            profile=AgentProfile(
                hard=Archetype(hard),
                medium=Archetype(medium),
                soft=Archetype(soft),
            ),
            created_at=now,
            updated_at=now,
        )
        await self._agent_repo.save(agent)
        if self._event_bus is not None:
            await self._event_bus.publish(
                AgentRegistered.for_agent(agent_id=agent.id, name=agent.name)
            )
        return AgentResult.from_entity(agent)

"""Tests del adaptador que registra los clones en el catálogo de agentes."""
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.agents.infrastructure.repositories.agent_repository import SQLAlchemyAgentRepository
from coetus.teams.infrastructure.adapters.agent_cloner_adapter import AgentClonerAdapter


def _clone(agent_id: str) -> Agent:
    """Construye un agente clonado."""
    now = datetime.now(timezone.utc)
    return Agent(
        id=agent_id,
        name="a1 (clon 1)",
        profile=AgentProfile(
            Archetype("astronaut"),
            Archetype("creative"),
            Archetype("symbolist"),
        ),
        created_at=now,
        updated_at=now,
    )


class TestAgentClonerAdapter:
    async def test_saves_the_clone_with_its_profile_and_its_name(
        self, db_session: AsyncSession
    ) -> None:
        """El clon queda en la tabla `agents` con su id propio, su perfil y su nombre."""
        await AgentClonerAdapter(db_session).save_clone(_clone("clone-1"))

        found = await SQLAlchemyAgentRepository(db_session).find_by_id("clone-1")

        assert found is not None
        assert found.name == "a1 (clon 1)"
        assert found.profile.hard.value == "astronaut"
        assert found.profile.medium.value == "creative"
        assert found.profile.soft.value == "symbolist"

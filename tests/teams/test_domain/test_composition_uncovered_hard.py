"""Tests del error cuando ningún agente cubre el arquetipo hard."""
from datetime import datetime, timezone

import pytest

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.domain.exceptions.team import UncoveredHardArchetypeError
from coetus.teams.domain.services.composition import compose_team


def _agent(agent_id: str, hard: str, medium: str, soft: str) -> Agent:
    """Construye un agente del catálogo con su perfil."""
    now = datetime.now(timezone.utc)
    return Agent(
        id=agent_id,
        name=agent_id,
        profile=AgentProfile(Archetype(hard), Archetype(medium), Archetype(soft)),
        created_at=now,
        updated_at=now,
    )


def _required(hard: str, medium: str, soft: str) -> RequiredProfile:
    """Construye el perfil requerido por la tarea."""
    return RequiredProfile(Archetype(hard), Archetype(medium), Archetype(soft))


class TestUncoveredHardArchetype:
    def test_compose_team_raises_when_no_agent_covers_hard(self) -> None:
        """Sin candidato que cubra el hard falla la composición y se sabe qué falta."""
        required = _required("astronaut", "planner", "philosopher")
        catalog = [_agent("c1", "revolutionary", "dreambuilder", "futurist")]
        with pytest.raises(UncoveredHardArchetypeError) as error:
            compose_team(required, catalog)
        assert error.value.archetype == "astronaut"

    def test_compose_team_raises_when_the_catalog_is_empty(self) -> None:
        """Un catálogo vacío no puede cubrir el hard."""
        required = _required("astronaut", "planner", "philosopher")
        with pytest.raises(UncoveredHardArchetypeError):
            compose_team(required, [])

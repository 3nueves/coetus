"""Tests de los value objects y la entidad del módulo agents."""
from datetime import datetime, timezone

import pytest

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.exceptions.agent import InvalidProfileError
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.agents.domain.value_objects.archetype_level import ArchetypeLevel


def _profile(
    hard: str = "astronaut",
    medium: str = "planner",
    soft: str = "symbolist",
) -> AgentProfile:
    """Construye el perfil de un agente."""
    return AgentProfile(Archetype(hard), Archetype(medium), Archetype(soft))


class TestArchetype:
    def test_accepts_the_eight_archetypes_of_the_catalog(self) -> None:
        """Los ocho arquetipos del catálogo son válidos."""
        catalog = [
            "creative",
            "symbolist",
            "astronaut",
            "revolutionary",
            "planner",
            "dreambuilder",
            "philosopher",
            "futurist",
        ]
        assert [Archetype(value).value for value in catalog] == catalog

    def test_rejects_an_unknown_archetype(self) -> None:
        """Un arquetipo fuera del catálogo no es válido."""
        with pytest.raises(InvalidProfileError):
            Archetype("wizard")

    def test_is_immutable(self) -> None:
        """El value object no se puede modificar."""
        archetype = Archetype("astronaut")
        with pytest.raises(AttributeError):
            archetype.value = "planner"


class TestArchetypeLevel:
    def test_accepts_the_three_levels(self) -> None:
        """hard, medium y soft son niveles válidos."""
        assert [ArchetypeLevel(value).value for value in ("hard", "medium", "soft")] == [
            "hard",
            "medium",
            "soft",
        ]

    def test_rejects_an_unknown_level(self) -> None:
        """Un nivel fuera del catálogo no es válido."""
        with pytest.raises(InvalidProfileError):
            ArchetypeLevel("urgent")


class TestAgentProfile:
    def test_returns_the_archetype_of_each_level(self) -> None:
        """El perfil devuelve el arquetipo del nivel pedido."""
        profile = _profile()
        assert profile.archetype_at("hard").value == "astronaut"
        assert profile.archetype_at("medium").value == "planner"
        assert profile.archetype_at("soft").value == "symbolist"

    def test_rejects_an_unknown_level(self) -> None:
        """Pedir un nivel que no existe es un error de perfil."""
        with pytest.raises(InvalidProfileError):
            _profile().archetype_at("urgent")


class TestAgent:
    def test_two_agents_with_the_same_id_are_equal(self) -> None:
        """La identidad de un agente es su identificador."""
        now = datetime.now(timezone.utc)
        first = Agent(id="a1", name="Uno", profile=_profile(), created_at=now, updated_at=now)
        second = Agent(id="a1", name="Otro", profile=_profile(), created_at=now, updated_at=now)
        assert first == second
        assert hash(first) == hash(second)

    def test_agents_with_different_ids_are_not_equal(self) -> None:
        """Dos identificadores distintos son dos agentes distintos."""
        now = datetime.now(timezone.utc)
        first = Agent(id="a1", name="Uno", profile=_profile(), created_at=now, updated_at=now)
        second = Agent(id="a2", name="Uno", profile=_profile(), created_at=now, updated_at=now)
        assert first != second

    def test_rejects_an_empty_name(self) -> None:
        """Un agente sin nombre no es válido."""
        now = datetime.now(timezone.utc)
        with pytest.raises(InvalidProfileError):
            Agent(id="a1", name="  ", profile=_profile(), created_at=now, updated_at=now)

    def test_rename_rejects_an_empty_name(self) -> None:
        """Renombrar a vacío no es válido y no cambia el nombre."""
        now = datetime.now(timezone.utc)
        agent = Agent(id="a1", name="Uno", profile=_profile(), created_at=now, updated_at=now)
        with pytest.raises(InvalidProfileError):
            agent.rename("   ")
        assert agent.name == "Uno"

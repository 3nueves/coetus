"""Tests del caso de uso que registra un agente en el catálogo."""
from unittest.mock import AsyncMock

import pytest

from coetus.agents.application.commands.register_agent import RegisterAgent
from coetus.agents.domain.exceptions.agent import InvalidProfileError


class TestRegisterAgent:
    async def test_registers_the_agent_with_its_profile(self) -> None:
        """El alta guarda el agente y devuelve su perfil."""
        repository = AsyncMock()
        use_case = RegisterAgent(agent_repository=repository, event_bus=AsyncMock())

        result = await use_case.execute(
            name="Astronauta de backend",
            hard="astronaut",
            medium="planner",
            soft="symbolist",
        )

        assert result.id
        assert result.name == "Astronauta de backend"
        assert (result.hard, result.medium, result.soft) == (
            "astronaut",
            "planner",
            "symbolist",
        )
        repository.save.assert_awaited_once()
        assert repository.save.await_args.args[0].id == result.id

    async def test_publishes_agent_registered_event(self) -> None:
        """El alta publica el evento AgentRegistered."""
        event_bus = AsyncMock()
        use_case = RegisterAgent(agent_repository=AsyncMock(), event_bus=event_bus)

        await use_case.execute(
            name="Planner",
            hard="planner",
            medium="philosopher",
            soft="dreambuilder",
        )

        event_bus.publish.assert_awaited_once()
        event = event_bus.publish.await_args.args[0]
        assert event.event_type == "AgentRegistered"
        assert event.aggregate_type == "Agent"

    async def test_rejects_an_unknown_archetype(self) -> None:
        """Un arquetipo fuera del catálogo no se registra."""
        repository = AsyncMock()
        use_case = RegisterAgent(agent_repository=repository, event_bus=AsyncMock())

        with pytest.raises(InvalidProfileError):
            await use_case.execute(
                name="Mago",
                hard="wizard",
                medium="planner",
                soft="symbolist",
            )

        repository.save.assert_not_awaited()

    async def test_rejects_an_empty_name(self) -> None:
        """Un agente sin nombre no se registra."""
        repository = AsyncMock()
        use_case = RegisterAgent(agent_repository=repository, event_bus=AsyncMock())

        with pytest.raises(InvalidProfileError):
            await use_case.execute(
                name="   ",
                hard="astronaut",
                medium="planner",
                soft="symbolist",
            )

        repository.save.assert_not_awaited()

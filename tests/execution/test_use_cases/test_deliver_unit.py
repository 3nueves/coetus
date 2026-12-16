"""Tests del caso de uso que entrega una unidad del contrato."""
from datetime import datetime, timezone
from unittest.mock import AsyncMock

import pytest

from coetus.execution.application.commands.deliver_unit import DeliverUnit
from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.exceptions.contract import (
    ContractNotFoundError,
    UnitAlreadyDeliveredError,
    UnitNotReservedError,
)
from coetus.execution.domain.value_objects.artifact_status import (
    DELIVERED_STATUS,
    FREE_STATUS,
    RESERVED_STATUS,
    ArtifactStatus,
)
from coetus.execution.domain.value_objects.unit_status import (
    DELIVERED_UNIT_STATUS,
    PENDING_UNIT_STATUS,
    UnitStatus,
)


def _unit(
    unit_id: str,
    paths: list[str],
    status: str = FREE_STATUS,
    unit_status: str = PENDING_UNIT_STATUS,
) -> Unit:
    """Construye una unidad con sus artefactos y su estado."""
    return Unit(
        id=unit_id,
        title=f"unidad {unit_id}",
        agent_id="a1",
        artifacts=[
            Artifact(path=path, unit_id=unit_id, status=ArtifactStatus(status))
            for path in paths
        ],
        depends_on=[],
        criterion="pasa el test",
        status=UnitStatus(unit_status),
    )


def _contract(unit: Unit) -> Contract:
    """Construye un contrato de una sola unidad."""
    now = datetime.now(timezone.utc)
    return Contract(
        id="c1",
        task_id="t1",
        team_id="team-1",
        member_ids=["a1"],
        units=[unit],
        interfaces=[],
        handoff_log=[],
        created_at=now,
        updated_at=now,
    )


class TestDeliverUnit:
    async def test_delivers_a_reserved_unit_and_publishes_the_event(self) -> None:
        """Entregar deja los estados finales, pasa la línea y publica UnitDelivered."""
        repository = AsyncMock()
        repository.find_by_id.return_value = _contract(_unit("u1", ["src/a.py"], RESERVED_STATUS))
        repository.deliver_unit.return_value = True
        event_bus = AsyncMock()
        use_case = DeliverUnit(contract_repository=repository, event_bus=event_bus)

        result = await use_case.execute("c1", "u1")

        assert result.status == DELIVERED_UNIT_STATUS
        assert all(artifact.status == DELIVERED_STATUS for artifact in result.artifacts)
        line = "u1 entregada por a1: src/a.py"
        repository.deliver_unit.assert_awaited_once_with("c1", "u1", line)
        event_bus.publish.assert_awaited_once()
        event = event_bus.publish.await_args.args[0]
        assert event.event_type == "UnitDelivered"
        assert event.aggregate_id == "c1"
        assert event.payload["handoff_line"] == line
        assert event.payload["paths"] == ["src/a.py"]

    async def test_rejects_an_unknown_contract(self) -> None:
        """Un contrato inexistente se rechaza con 404."""
        repository = AsyncMock()
        repository.find_by_id.return_value = None
        use_case = DeliverUnit(contract_repository=repository)

        with pytest.raises(ContractNotFoundError):
            await use_case.execute("missing", "u1")

        repository.deliver_unit.assert_not_awaited()

    async def test_rejects_delivering_a_unit_without_reserving(self) -> None:
        """Una unidad con artefactos sin reservar no se entrega."""
        repository = AsyncMock()
        repository.find_by_id.return_value = _contract(_unit("u1", ["src/a.py"], FREE_STATUS))
        use_case = DeliverUnit(contract_repository=repository)

        with pytest.raises(UnitNotReservedError):
            await use_case.execute("c1", "u1")

        repository.deliver_unit.assert_not_awaited()

    async def test_rejects_delivering_a_unit_twice(self) -> None:
        """Una unidad ya entregada no se vuelve a entregar."""
        repository = AsyncMock()
        repository.find_by_id.return_value = _contract(
            _unit("u1", ["src/a.py"], DELIVERED_STATUS, DELIVERED_UNIT_STATUS)
        )
        use_case = DeliverUnit(contract_repository=repository)

        with pytest.raises(UnitAlreadyDeliveredError):
            await use_case.execute("c1", "u1")

        repository.deliver_unit.assert_not_awaited()

    def test_has_no_messaging_port_between_agents(self) -> None:
        """El handoff no es un mensaje: no hay ningún puerto de mensajería."""
        use_case = DeliverUnit()

        assert set(vars(use_case)) == {"_contract_repo", "_event_bus"}

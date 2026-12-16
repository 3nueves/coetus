"""Tests del caso de uso que reserva un artefacto del contrato."""
from datetime import datetime, timezone
from unittest.mock import AsyncMock

import pytest

from coetus.execution.application.commands.reserve_artifact import ReserveArtifact
from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.exceptions.contract import (
    ArtifactAlreadyReservedError,
    ArtifactNotOwnedError,
    ContractNotFoundError,
)
from coetus.execution.domain.value_objects.artifact_status import (
    FREE_STATUS,
    RESERVED_STATUS,
    ArtifactStatus,
)
from coetus.execution.domain.value_objects.unit_status import (
    PENDING_UNIT_STATUS,
    UnitStatus,
)


def _unit(unit_id: str, paths: list[str], status: str = FREE_STATUS, agent_id: str = "a1") -> Unit:
    """Construye una unidad con sus artefactos en el estado indicado."""
    return Unit(
        id=unit_id,
        title=f"unidad {unit_id}",
        agent_id=agent_id,
        artifacts=[
            Artifact(path=path, unit_id=unit_id, status=ArtifactStatus(status))
            for path in paths
        ],
        depends_on=[],
        criterion="pasa el test",
        status=UnitStatus(PENDING_UNIT_STATUS),
    )


def _contract(unit: Unit | None = None) -> Contract:
    """Construye un contrato de dos unidades."""
    now = datetime.now(timezone.utc)
    return Contract(
        id="c1",
        task_id="t1",
        team_id="team-1",
        member_ids=["a1", "a2"],
        units=[unit or _unit("u1", ["src/a.py"]), _unit("u2", ["src/b.py"], agent_id="a2")],
        interfaces=[],
        handoff_log=[],
        created_at=now,
        updated_at=now,
    )


class TestReserveArtifact:
    async def test_reserves_an_artifact_and_publishes_the_event(self) -> None:
        """Reservar publica ArtifactReserved una vez con contrato, unidad y ruta."""
        repository = AsyncMock()
        repository.find_by_id.return_value = _contract()
        repository.reserve_artifact.return_value = True
        event_bus = AsyncMock()
        use_case = ReserveArtifact(contract_repository=repository, event_bus=event_bus)

        result = await use_case.execute("c1", "u1", "src/a.py")

        assert result.path == "src/a.py"
        assert result.unit_id == "u1"
        assert result.status == RESERVED_STATUS
        repository.reserve_artifact.assert_awaited_once_with("c1", "u1", "src/a.py")
        event_bus.publish.assert_awaited_once()
        event = event_bus.publish.await_args.args[0]
        assert event.event_type == "ArtifactReserved"
        assert event.aggregate_id == "c1"
        assert event.payload == {"unit_id": "u1", "path": "src/a.py"}

    async def test_rejects_an_unknown_contract(self) -> None:
        """Un contrato inexistente se rechaza con 404."""
        repository = AsyncMock()
        repository.find_by_id.return_value = None
        use_case = ReserveArtifact(contract_repository=repository)

        with pytest.raises(ContractNotFoundError):
            await use_case.execute("missing", "u1", "src/a.py")

        repository.reserve_artifact.assert_not_awaited()

    async def test_rejects_an_artifact_owned_by_another_unit(self) -> None:
        """Un artefacto ajeno se rechaza sin llamar al repositorio."""
        repository = AsyncMock()
        repository.find_by_id.return_value = _contract()
        use_case = ReserveArtifact(contract_repository=repository)

        with pytest.raises(ArtifactNotOwnedError):
            await use_case.execute("c1", "u2", "src/a.py")

        repository.reserve_artifact.assert_not_awaited()

    async def test_rejects_an_artifact_already_reserved(self) -> None:
        """Un artefacto ya reservado se rechaza antes de escribir."""
        repository = AsyncMock()
        repository.find_by_id.return_value = _contract(_unit("u1", ["src/a.py"], RESERVED_STATUS))
        use_case = ReserveArtifact(contract_repository=repository)

        with pytest.raises(ArtifactAlreadyReservedError):
            await use_case.execute("c1", "u1", "src/a.py")

        repository.reserve_artifact.assert_not_awaited()

    async def test_loses_the_race_when_the_repository_refuses(self) -> None:
        """Si otro se adelantó, la reserva se rechaza sin publicar evento."""
        repository = AsyncMock()
        repository.find_by_id.return_value = _contract()
        repository.reserve_artifact.return_value = False
        event_bus = AsyncMock()
        use_case = ReserveArtifact(contract_repository=repository, event_bus=event_bus)

        with pytest.raises(ArtifactAlreadyReservedError):
            await use_case.execute("c1", "u1", "src/a.py")

        event_bus.publish.assert_not_awaited()

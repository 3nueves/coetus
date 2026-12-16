"""Tests de la query que lee un contrato completo."""
from datetime import datetime, timezone
from unittest.mock import AsyncMock

import pytest

from coetus.execution.application.queries.get_contract import GetContract
from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.exceptions.contract import ContractNotFoundError
from coetus.execution.domain.value_objects.artifact_status import FREE_STATUS, ArtifactStatus
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration
from coetus.execution.domain.value_objects.unit_status import (
    PENDING_UNIT_STATUS,
    UnitStatus,
)


def _unit(unit_id: str, paths: list[str]) -> Unit:
    """Construye una unidad del contrato."""
    return Unit(
        id=unit_id,
        title=f"unidad {unit_id}",
        agent_id="a1",
        artifacts=[
            Artifact(path=path, unit_id=unit_id, status=ArtifactStatus(FREE_STATUS))
            for path in paths
        ],
        depends_on=[],
        criterion="pasa el test",
        status=UnitStatus(PENDING_UNIT_STATUS),
    )


def _contract() -> Contract:
    """Construye un contrato con dos unidades y una interfaz declarada."""
    now = datetime.now(timezone.utc)
    return Contract(
        id="c1",
        task_id="t1",
        team_id="team-1",
        member_ids=["a1", "a2"],
        units=[_unit("u1", ["src/a.py"]), _unit("u2", ["src/b.py"])],
        interfaces=[
            InterfaceDeclaration(
                signature="create_user(email) -> UserId",
                produces="u1",
                consumes="u2",
            )
        ],
        handoff_log=[],
        created_at=now,
        updated_at=now,
    )


class TestGetContract:
    async def test_returns_the_whole_contract(self) -> None:
        """La query devuelve el contrato con unidades, interfaces y handoff."""
        repository = AsyncMock()
        repository.find_by_id.return_value = _contract()
        use_case = GetContract(contract_repository=repository)

        result = await use_case.execute("c1")

        assert result.contract_id == "c1"
        assert result.task_id == "t1"
        assert result.team_id == "team-1"
        assert result.member_ids == ["a1", "a2"]
        assert [unit.id for unit in result.units] == ["u1", "u2"]
        assert result.units[0].artifacts[0].path == "src/a.py"
        assert result.interfaces[0].produces == "u1"
        assert result.interfaces[0].consumes == "u2"
        assert result.handoff == []

    async def test_rejects_an_unknown_contract(self) -> None:
        """Un contrato inexistente lanza ContractNotFoundError."""
        repository = AsyncMock()
        repository.find_by_id.return_value = None
        use_case = GetContract(contract_repository=repository)

        with pytest.raises(ContractNotFoundError):
            await use_case.execute("missing")

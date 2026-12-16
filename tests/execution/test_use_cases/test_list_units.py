"""Tests de la query que lista las unidades de un contrato."""
from datetime import datetime, timezone
from unittest.mock import AsyncMock

import pytest

from coetus.execution.application.queries.list_units import ListUnits
from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.exceptions.contract import ContractNotFoundError
from coetus.execution.domain.value_objects.artifact_status import FREE_STATUS, ArtifactStatus
from coetus.execution.domain.value_objects.unit_status import (
    PENDING_UNIT_STATUS,
    UnitStatus,
)


def _unit(unit_id: str, agent_id: str = "a1") -> Unit:
    """Construye una unidad del contrato."""
    return Unit(
        id=unit_id,
        title=f"unidad {unit_id}",
        agent_id=agent_id,
        artifacts=[
            Artifact(path=f"src/{unit_id}.py", unit_id=unit_id, status=ArtifactStatus(FREE_STATUS))
        ],
        depends_on=[],
        criterion="pasa el test",
        status=UnitStatus(PENDING_UNIT_STATUS),
    )


def _contract() -> Contract:
    """Construye un contrato vacío (las unidades las sirve el repositorio)."""
    now = datetime.now(timezone.utc)
    return Contract(
        id="c1",
        task_id="t1",
        team_id="team-1",
        member_ids=["a1"],
        units=[_unit("u1")],
        interfaces=[],
        handoff_log=[],
        created_at=now,
        updated_at=now,
    )


class TestListUnits:
    async def test_lists_the_units_in_declaration_order_with_the_total(self) -> None:
        """La lista respeta el orden, el total y la página pedida."""
        repository = AsyncMock()
        repository.find_by_id.return_value = _contract()
        repository.count_units.return_value = 3
        repository.list_units.return_value = [_unit("u2"), _unit("u3")]
        use_case = ListUnits(contract_repository=repository)

        result = await use_case.execute("c1", page=2, per_page=2)

        assert [unit.id for unit in result.items] == ["u2", "u3"]
        assert result.total == 3
        assert result.page == 2
        assert result.per_page == 2
        repository.list_units.assert_awaited_once_with("c1", 2, 2)

    async def test_uses_the_default_page(self) -> None:
        """Sin página explícita se usa la primera con veinte por página."""
        repository = AsyncMock()
        repository.find_by_id.return_value = _contract()
        repository.count_units.return_value = 1
        repository.list_units.return_value = [_unit("u1")]
        use_case = ListUnits(contract_repository=repository)

        result = await use_case.execute("c1")

        assert result.page == 1
        assert result.per_page == 20
        repository.list_units.assert_awaited_once_with("c1", 20, 0)

    async def test_rejects_an_unknown_contract(self) -> None:
        """Un contrato inexistente lanza ContractNotFoundError."""
        repository = AsyncMock()
        repository.find_by_id.return_value = None
        use_case = ListUnits(contract_repository=repository)

        with pytest.raises(ContractNotFoundError):
            await use_case.execute("missing")

        repository.list_units.assert_not_awaited()

"""Query que lee los títulos de las unidades de varios contratos."""
from collections.abc import Sequence

from coetus.execution.application.dtos.unit_title_dto import UnitTitleDTO
from coetus.execution.application.interfaces.contract_repository import ContractRepository


class ListUnitTitles:
    """Lee los títulos de las unidades de varios contratos de una sola vez."""

    def __init__(self, contract_repository: ContractRepository | None = None) -> None:
        self._contract_repo = contract_repository

    async def execute(self, contract_ids: Sequence[str]) -> list[UnitTitleDTO]:
        """Devuelve el título de cada unidad de esos contratos; sin contratos, nada."""
        ids = sorted(set(contract_ids))
        if not ids:
            return []
        return await self._contract_repo.list_unit_titles(ids)

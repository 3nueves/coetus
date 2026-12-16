"""Query que lista las unidades de un contrato en orden de declaración."""
from coetus.execution.application.dtos.contract_result import UnitListResult, UnitResult
from coetus.execution.application.interfaces.contract_repository import ContractRepository
from coetus.execution.domain.exceptions.contract import ContractNotFoundError


class ListUnits:
    """Lista las unidades de un contrato, paginadas."""

    def __init__(self, contract_repository: ContractRepository | None = None) -> None:
        self._contract_repo = contract_repository

    async def execute(
        self,
        contract_id: str,
        page: int = 1,
        per_page: int = 20,
    ) -> UnitListResult:
        """Devuelve las unidades del contrato o lanza ContractNotFoundError."""
        contract = await self._contract_repo.find_by_id(contract_id)
        if contract is None:
            raise ContractNotFoundError(contract_id)
        total = await self._contract_repo.count_units(contract_id)
        units = await self._contract_repo.list_units(
            contract_id,
            per_page,
            (page - 1) * per_page,
        )
        return UnitListResult(
            items=[UnitResult.from_entity(unit) for unit in units],
            total=total,
            page=page,
            per_page=per_page,
        )

"""Query que devuelve un contrato completo."""
from coetus.execution.application.dtos.contract_result import ContractResult
from coetus.execution.application.interfaces.contract_repository import ContractRepository
from coetus.execution.domain.exceptions.contract import ContractNotFoundError


class GetContract:
    """Lee el contrato entero: es el contexto que viaja entre agentes."""

    def __init__(self, contract_repository: ContractRepository | None = None) -> None:
        self._contract_repo = contract_repository

    async def execute(self, contract_id: str) -> ContractResult:
        """Devuelve el contrato o lanza ContractNotFoundError."""
        contract = await self._contract_repo.find_by_id(contract_id)
        if contract is None:
            raise ContractNotFoundError(contract_id)
        return ContractResult.from_entity(contract)

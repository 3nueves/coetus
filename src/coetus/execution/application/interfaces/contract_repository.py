"""Puerto de persistencia del contrato y su registro de artefactos."""
from abc import ABC, abstractmethod
from collections.abc import Sequence

from coetus.execution.application.dtos.unit_title_dto import UnitTitleDTO
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.entities.unit import Unit


class ContractRepository(ABC):
    """Guarda y recupera contratos y aplica las transiciones del registro."""

    @abstractmethod
    async def save(self, contract: Contract) -> None: ...

    @abstractmethod
    async def find_by_id(self, contract_id: str) -> Contract | None: ...

    @abstractmethod
    async def find_unit(self, contract_id: str, unit_id: str) -> Unit | None: ...

    @abstractmethod
    async def reserve_artifact(self, contract_id: str, unit_id: str, path: str) -> bool: ...

    @abstractmethod
    async def deliver_unit(self, contract_id: str, unit_id: str, handoff_line: str) -> bool: ...

    @abstractmethod
    async def release_reserved_artifacts(self, contract_id: str) -> list[str]: ...

    @abstractmethod
    async def list_units(self, contract_id: str, limit: int, offset: int) -> list[Unit]: ...

    @abstractmethod
    async def count_units(self, contract_id: str) -> int: ...

    @abstractmethod
    async def list_unit_titles(self, contract_ids: Sequence[str]) -> list[UnitTitleDTO]:
        """Devuelve el título de las unidades de varios contratos en una sola consulta."""
        ...

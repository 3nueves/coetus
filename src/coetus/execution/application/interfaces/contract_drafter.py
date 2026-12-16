"""Puerto del redactor: propone el borrador del contrato de una tarea y su equipo."""
from abc import ABC, abstractmethod

from coetus.execution.application.dtos.contract_draft import ContractDraft
from coetus.execution.application.dtos.contract_draft_context import ContractDraftContext


class ContractDrafter(ABC):
    """Propone el borrador del contrato de una tarea y su equipo (una llamada al modelo)."""

    @abstractmethod
    async def draft(self, context: ContractDraftContext) -> ContractDraft: ...

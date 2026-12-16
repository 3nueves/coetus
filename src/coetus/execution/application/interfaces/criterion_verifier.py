"""Puerto del verificador que ejecuta el criterio de una unidad."""
from abc import ABC, abstractmethod

from coetus.execution.application.dtos.criterion_result_dto import CriterionResultDTO


class CriterionVerifier(ABC):
    """Ejecuta el criterio de una unidad como comando y dice si pasó."""

    @abstractmethod
    async def verify(self, workspace: str, criterion: str) -> CriterionResultDTO: ...

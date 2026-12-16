"""Puerto del agente que escribe los ficheros de una unidad."""
from abc import ABC, abstractmethod

from coetus.execution.application.dtos.agent_run_dto import AgentRunDTO
from coetus.execution.domain.value_objects.agent_context import AgentContext


class AgentRunner(ABC):
    """Escribe los ficheros de una unidad pidiéndoselos al agente (una llamada por unidad)."""

    @abstractmethod
    async def run(self, context: AgentContext, workspace: str) -> AgentRunDTO: ...

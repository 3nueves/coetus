"""Puerto del agente que escribe los ficheros de una unidad."""
from abc import ABC, abstractmethod

from coetus.execution.application.dtos.agent_run_dto import AgentRunDTO
from coetus.execution.domain.value_objects.agent_context import AgentContext


class AgentRunner(ABC):
    """Escribe los ficheros de una unidad pidiéndoselos al agente (una llamada por unidad).

    Si el modelo responde pero su propuesta se rechaza (una ruta que no es de la unidad, una ruta
    que escapa del workspace, un JSON ilegible), lanza `AgentRunError` llevando en `usage` el uso
    conocido de ese turno; así el gasto que ya se pagó no se pierde aunque la escritura falle.
    """

    @abstractmethod
    async def run(self, context: AgentContext, workspace: str) -> AgentRunDTO: ...

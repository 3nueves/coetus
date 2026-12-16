"""Excepciones de dominio del módulo agents."""
from coetus.shared.domain.exceptions import EntityNotFoundError, ValidationError


class AgentNotFoundError(EntityNotFoundError):
    """Se lanza cuando se busca un agente que no existe."""

    def __init__(self, agent_id: str = "") -> None:
        super().__init__(f"no existe el agente: {agent_id}")
        self.agent_id = agent_id


class InvalidProfileError(ValidationError):
    """Se lanza cuando un arquetipo o un nivel no pertenecen al catálogo."""

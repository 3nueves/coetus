"""Entidad Agent: un agente del catálogo con su perfil de arquetipos."""
from dataclasses import dataclass
from datetime import datetime

from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.exceptions.agent import InvalidProfileError


@dataclass
class Agent:
    """Agente registrado en el catálogo, identificado por su perfil."""

    id: str
    name: str
    profile: AgentProfile
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise InvalidProfileError("el nombre del agente no puede estar vacío")

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Agent):
            return NotImplemented
        return self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)

    def rename(self, name: str) -> None:
        """Cambia el nombre del agente validando que no quede vacío."""
        if not name.strip():
            raise InvalidProfileError("el nombre del agente no puede estar vacío")
        self.name = name

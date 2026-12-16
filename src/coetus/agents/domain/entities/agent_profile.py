"""Value object del perfil de un agente: un arquetipo por nivel."""
from dataclasses import dataclass

from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.agents.domain.value_objects.archetype_level import ArchetypeLevel


@dataclass(frozen=True)
class AgentProfile:
    """Capacidades de un agente expresadas como tres arquetipos con nivel."""

    hard: Archetype
    medium: Archetype
    soft: Archetype

    def archetype_at(self, level: str) -> Archetype:
        """Devuelve el arquetipo del nivel indicado."""
        validated = ArchetypeLevel(level)
        if validated.value == "hard":
            return self.hard
        if validated.value == "medium":
            return self.medium
        return self.soft

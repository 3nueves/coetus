"""Value object del perfil requerido por una tarea."""
from dataclasses import dataclass

from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.agents.domain.value_objects.archetype_level import ArchetypeLevel


@dataclass(frozen=True)
class RequiredProfile:
    """Necesidades de una tarea expresadas como tres arquetipos con nivel."""

    hard: Archetype
    medium: Archetype
    soft: Archetype

    def archetype_at(self, level: str) -> Archetype:
        """Devuelve el arquetipo requerido en el nivel indicado."""
        validated = ArchetypeLevel(level)
        if validated.value == "hard":
            return self.hard
        if validated.value == "medium":
            return self.medium
        return self.soft

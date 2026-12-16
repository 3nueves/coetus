"""Entidad Unit: una unidad de trabajo del contrato."""
from dataclasses import dataclass

from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.value_objects.unit_status import UnitStatus


@dataclass
class Unit:
    """Unidad de trabajo: agente, artefactos, dependencias y criterio."""

    id: str
    title: str
    agent_id: str
    artifacts: list[Artifact]
    depends_on: list[str]
    criterion: str
    status: UnitStatus

    def artifact(self, path: str) -> Artifact | None:
        """Devuelve el artefacto con esa ruta, o None si no es de la unidad."""
        for artifact in self.artifacts:
            if artifact.path == path:
                return artifact
        return None

    def artifact_paths(self) -> list[str]:
        """Devuelve las rutas de los artefactos en orden de declaración."""
        return [artifact.path for artifact in self.artifacts]

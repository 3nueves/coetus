"""Value object AgentContext: todo lo que el agente sabe de la ejecución."""
from dataclasses import dataclass

from coetus.execution.domain.exceptions.contract import ArtifactNotOwnedError
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration
from coetus.shared.domain.exceptions import ValidationError


@dataclass(frozen=True)
class AgentContext:
    """Contexto cerrado de una unidad: solo lo suyo y las interfaces que toca.

    `previous_error` es el log del criterio del intento anterior de esta misma unidad:
    es lo único que un reintento añade al contexto.
    """

    unit_id: str
    title: str
    agent_id: str
    artifacts: list[str]
    criterion: str
    interfaces: list[InterfaceDeclaration]
    previous_error: str | None = None

    def __post_init__(self) -> None:
        if not self.unit_id.strip():
            raise ValidationError("el contexto del agente necesita una unidad")
        if not self.title.strip():
            raise ValidationError("el contexto del agente necesita un título")
        if not self.agent_id.strip():
            raise ValidationError("el contexto del agente necesita un agente")
        if not self.artifacts:
            raise ValidationError("el contexto del agente necesita al menos un artefacto")
        if not self.criterion.strip():
            raise ValidationError("el contexto del agente necesita un criterio")

    def assert_can_write(self, path: str) -> None:
        """Comprueba, sin tocar estado, que el agente puede escribir ese fichero."""
        if path not in self.artifacts:
            raise ArtifactNotOwnedError(self.unit_id, path)

"""Value object del nombre relativo del workspace de una ejecución."""
import posixpath
from dataclasses import dataclass

from coetus.execution.domain.exceptions.execution import InvalidWorkspacePathError


@dataclass(frozen=True)
class WorkspacePath:
    """Nombre relativo del workspace dentro de la raíz configurada."""

    value: str

    def __post_init__(self) -> None:
        if not self.value.strip():
            raise InvalidWorkspacePathError(self.value)
        if posixpath.isabs(self.value):
            raise InvalidWorkspacePathError(self.value)
        normalized = posixpath.normpath(self.value)
        if normalized in {".", ".."} or normalized.startswith("../"):
            raise InvalidWorkspacePathError(self.value)

"""Servicio puro: resuelve la ruta segura de un artefacto dentro del workspace."""
import posixpath

from coetus.execution.domain.exceptions.execution import InvalidWorkspacePathError


def resolve_artifact_path(workspace: str, path: str) -> str:
    """Devuelve la ruta relativa segura de un artefacto dentro del workspace."""
    if not path.strip():
        raise InvalidWorkspacePathError(path)
    if posixpath.isabs(path):
        raise InvalidWorkspacePathError(path)
    normalized = posixpath.normpath(path)
    if normalized in {".", ".."} or normalized.startswith("../"):
        raise InvalidWorkspacePathError(path)
    return posixpath.join(workspace, normalized)

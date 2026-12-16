"""Reglas puras del contrato: dueño único, dependencias conocidas y sin ciclos."""
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.exceptions.contract import (
    CyclicDependencyError,
    DuplicateArtifactOwnerError,
    UnknownDependencyError,
)

WHITE = 0
GRAY = 1
BLACK = 2


def assert_unique_artifact_owners(units: list[Unit]) -> None:
    """Comprueba que cada artefacto del contrato tiene un único dueño."""
    owners: dict[str, str] = {}
    for unit in units:
        for path in unit.artifact_paths():
            if path in owners:
                raise DuplicateArtifactOwnerError(path)
            owners[path] = unit.id


def assert_known_dependencies(units: list[Unit]) -> None:
    """Comprueba que cada dependencia apunta a otra unidad del contrato."""
    unit_ids = {unit.id for unit in units}
    for unit in units:
        for dependency_id in unit.depends_on:
            if dependency_id == unit.id or dependency_id not in unit_ids:
                raise UnknownDependencyError(unit.id, dependency_id)


def assert_acyclic_dependencies(units: list[Unit]) -> None:
    """Comprueba que las dependencias del contrato no forman un ciclo."""
    dependencies = {unit.id: list(unit.depends_on) for unit in units}
    colors = {unit.id: WHITE for unit in units}

    def visit(unit_id: str) -> None:
        colors[unit_id] = GRAY
        for dependency_id in dependencies[unit_id]:
            if colors[dependency_id] == GRAY:
                raise CyclicDependencyError(unit_id)
            if colors[dependency_id] == WHITE:
                visit(dependency_id)
        colors[unit_id] = BLACK

    for unit_id in dependencies:
        if colors[unit_id] == WHITE:
            visit(unit_id)

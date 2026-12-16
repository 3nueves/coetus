"""Servicio puro: orden de dependencias de las unidades de un contrato."""
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.exceptions.contract import (
    CyclicDependencyError,
    UnknownDependencyError,
)


def order_units(units: list[Unit]) -> list[Unit]:
    """Ordena las unidades en orden de dependencias (Kahn estable por declaración)."""
    by_id = {unit.id: unit for unit in units}
    for unit in units:
        for dependency_id in unit.depends_on:
            if dependency_id not in by_id:
                raise UnknownDependencyError(unit.id, dependency_id)
    ordered: list[Unit] = []
    resolved: set[str] = set()
    pending = list(units)
    while pending:
        ready = next(
            (unit for unit in pending if all(dep in resolved for dep in unit.depends_on)),
            None,
        )
        if ready is None:
            raise CyclicDependencyError(pending[0].id)
        ordered.append(ready)
        resolved.add(ready.id)
        pending.remove(ready)
    return ordered

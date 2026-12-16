"""Tests del orden de dependencias de las unidades del contrato."""
import ast
import inspect
from pathlib import Path

import pytest

from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.exceptions.contract import (
    CyclicDependencyError,
    UnknownDependencyError,
)
from coetus.execution.domain.services.dependency_order import order_units
from coetus.execution.domain.value_objects.artifact_status import (
    FREE_STATUS,
    ArtifactStatus,
)
from coetus.execution.domain.value_objects.unit_status import (
    PENDING_UNIT_STATUS,
    UnitStatus,
)

MODULE = (
    Path(__file__).resolve().parents[3]
    / "src"
    / "coetus"
    / "execution"
    / "domain"
    / "services"
    / "dependency_order.py"
)
FORBIDDEN_IMPORTS = ("sqlalchemy", "httpx", "structlog", "logging")


def _unit(unit_id: str, depends_on: list[str] | None = None) -> Unit:
    """Construye una unidad con un artefacto libre y sus dependencias."""
    return Unit(
        id=unit_id,
        title=f"unidad {unit_id}",
        agent_id="a1",
        artifacts=[
            Artifact(path=f"src/{unit_id}.py", unit_id=unit_id, status=ArtifactStatus(FREE_STATUS))
        ],
        depends_on=list(depends_on or []),
        criterion="pasa el test",
        status=UnitStatus(PENDING_UNIT_STATUS),
    )


def _ids(units: list[Unit]) -> list[str]:
    """Identificadores de las unidades en el orden devuelto."""
    return [unit.id for unit in units]


class TestOrderUnits:
    def test_orders_a_chain(self) -> None:
        """En una cadena, cada unidad va después de su dependencia."""
        units = [_unit("u3", ["u2"]), _unit("u2", ["u1"]), _unit("u1")]

        assert _ids(order_units(units)) == ["u1", "u2", "u3"]

    def test_orders_a_diamond(self) -> None:
        """En un diamante, las dos ramas van entre la raíz y la unión."""
        units = [
            _unit("u1"),
            _unit("u2", ["u1"]),
            _unit("u3", ["u1"]),
            _unit("u4", ["u2", "u3"]),
        ]

        assert _ids(order_units(units)) == ["u1", "u2", "u3", "u4"]

    def test_keeps_the_declaration_order_of_independent_units(self) -> None:
        """Las unidades independientes conservan el orden en que se declararon."""
        units = [_unit("u3"), _unit("u1"), _unit("u2")]

        assert _ids(order_units(units)) == ["u3", "u1", "u2"]

    def test_resolves_a_tie_by_declaration_order(self) -> None:
        """Entre las unidades listas se toma la primera declarada."""
        units = [_unit("u1"), _unit("u3"), _unit("u2", ["u1"])]

        assert _ids(order_units(units)) == ["u1", "u3", "u2"]

    def test_is_deterministic(self) -> None:
        """Dos llamadas con las mismas unidades dan el mismo orden."""
        units = [_unit("u3", ["u1"]), _unit("u1"), _unit("u2")]

        assert _ids(order_units(units)) == _ids(order_units(units))

    def test_detects_a_cycle(self) -> None:
        """Un ciclo de dependencias lanza CyclicDependencyError."""
        units = [_unit("u1", ["u2"]), _unit("u2", ["u1"])]

        with pytest.raises(CyclicDependencyError):
            order_units(units)

    def test_detects_an_unknown_dependency(self) -> None:
        """Una dependencia que no está en la lista lanza UnknownDependencyError."""
        with pytest.raises(UnknownDependencyError):
            order_units([_unit("u1", ["fantasma"])])


class TestPurity:
    def test_the_service_is_synchronous(self) -> None:
        """El orden es una función síncrona, no una corrutina."""
        assert inspect.iscoroutinefunction(order_units) is False

    def test_the_module_does_not_import_frameworks_or_logging(self) -> None:
        """El módulo solo usa el dominio: sin BD, sin red, sin logger."""
        tree = ast.parse(MODULE.read_text(encoding="utf-8"))
        imported: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module)

        assert [name for name in imported if name.split(".")[0] in FORBIDDEN_IMPORTS] == []

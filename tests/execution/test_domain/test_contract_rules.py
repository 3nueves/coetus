"""Tests de las reglas puras del contrato y de su pureza."""
import ast
import inspect
from pathlib import Path

import pytest

from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.exceptions.contract import (
    CyclicDependencyError,
    DuplicateArtifactOwnerError,
    UnknownDependencyError,
)
from coetus.execution.domain.services import contract_rules
from coetus.execution.domain.services.contract_rules import (
    assert_acyclic_dependencies,
    assert_known_dependencies,
    assert_unique_artifact_owners,
)
from coetus.execution.domain.value_objects.artifact_status import FREE_STATUS, ArtifactStatus
from coetus.execution.domain.value_objects.unit_status import (
    PENDING_UNIT_STATUS,
    UnitStatus,
)

FORBIDDEN_IMPORTS = ("sqlalchemy", "httpx", "structlog", "logging")


def _unit(unit_id: str, paths: list[str], depends_on: list[str] | None = None) -> Unit:
    """Construye una unidad con sus artefactos y dependencias."""
    return Unit(
        id=unit_id,
        title=f"unidad {unit_id}",
        agent_id="a1",
        artifacts=[
            Artifact(path=path, unit_id=unit_id, status=ArtifactStatus(FREE_STATUS))
            for path in paths
        ],
        depends_on=list(depends_on or []),
        criterion="pasa el test",
        status=UnitStatus(PENDING_UNIT_STATUS),
    )


class TestContractRules:
    def test_accepts_unique_artifact_owners(self) -> None:
        """Dos unidades con artefactos distintos pasan la regla."""
        assert_unique_artifact_owners([_unit("u1", ["a.py"]), _unit("u2", ["b.py"])])

    def test_rejects_a_shared_artifact(self) -> None:
        """Un artefacto en dos unidades se rechaza."""
        with pytest.raises(DuplicateArtifactOwnerError):
            assert_unique_artifact_owners([_unit("u1", ["a.py"]), _unit("u2", ["a.py"])])

    def test_accepts_known_dependencies(self) -> None:
        """Depender de una unidad del contrato es válido."""
        assert_known_dependencies([_unit("u1", ["a.py"]), _unit("u2", ["b.py"], ["u1"])])

    def test_rejects_an_unknown_dependency(self) -> None:
        """Depender de un id desconocido se rechaza."""
        with pytest.raises(UnknownDependencyError):
            assert_known_dependencies([_unit("u1", ["a.py"], ["fantasma"])])

    def test_rejects_a_self_dependency(self) -> None:
        """Depender de sí misma se rechaza."""
        with pytest.raises(UnknownDependencyError):
            assert_known_dependencies([_unit("u1", ["a.py"], ["u1"])])

    def test_accepts_an_acyclic_graph(self) -> None:
        """Un grafo sin ciclos pasa la regla."""
        assert_acyclic_dependencies(
            [_unit("u1", ["a.py"]), _unit("u2", ["b.py"], ["u1"]), _unit("u3", ["c.py"], ["u2"])]
        )

    def test_rejects_a_cycle(self) -> None:
        """Un ciclo se rechaza."""
        with pytest.raises(CyclicDependencyError):
            assert_acyclic_dependencies(
                [_unit("u1", ["a.py"], ["u2"]), _unit("u2", ["b.py"], ["u1"])]
            )


class TestContractRulesPurity:
    def test_rules_are_not_coroutines(self) -> None:
        """Las reglas son funciones síncronas, no corrutinas."""
        assert inspect.iscoroutinefunction(assert_unique_artifact_owners) is False
        assert inspect.iscoroutinefunction(assert_known_dependencies) is False
        assert inspect.iscoroutinefunction(assert_acyclic_dependencies) is False

    def test_module_does_not_import_frameworks_or_logging(self) -> None:
        """El módulo de reglas no importa frameworks, drivers ni logging."""
        source = Path(contract_rules.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        names: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module)
        assert [name for name in names if name.split(".")[0] in FORBIDDEN_IMPORTS] == []

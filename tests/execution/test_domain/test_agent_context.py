"""Tests del contexto cerrado que recibe el agente y de sus rutas seguras."""
import dataclasses
import json
from datetime import datetime, timezone

import pytest

from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.exceptions.contract import ArtifactNotOwnedError
from coetus.execution.domain.exceptions.execution import InvalidWorkspacePathError
from coetus.execution.domain.services.agent_context_builder import build_agent_context
from coetus.execution.domain.services.workspace_paths import resolve_artifact_path
from coetus.execution.domain.value_objects.agent_context import AgentContext
from coetus.execution.domain.value_objects.artifact_status import (
    FREE_STATUS,
    ArtifactStatus,
)
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration
from coetus.execution.domain.value_objects.unit_status import (
    PENDING_UNIT_STATUS,
    UnitStatus,
)
from coetus.shared.domain.exceptions import ValidationError

OTHER_UNIT_MARKERS = (
    "unidad u2",
    "unidad u3",
    "a-u2",
    "a-u3",
    "src/u2.py",
    "src/u3.py",
    "criterio de u2",
    "criterio de u3",
    '"unidades"',
    '"contrato"',
)


def _unit(unit_id: str) -> Unit:
    """Construye una unidad con su artefacto y su criterio."""
    return Unit(
        id=unit_id,
        title=f"unidad {unit_id}",
        agent_id=f"a-{unit_id}",
        artifacts=[
            Artifact(path=f"src/{unit_id}.py", unit_id=unit_id, status=ArtifactStatus(FREE_STATUS))
        ],
        depends_on=[],
        criterion=f"criterio de {unit_id}",
        status=UnitStatus(PENDING_UNIT_STATUS),
    )


def _interfaces() -> list[InterfaceDeclaration]:
    """Tres interfaces: dos tocan a u1 y una solo a u2 y u3."""
    return [
        InterfaceDeclaration(signature="crea_usuario(email)", produces="u1", consumes="u2"),
        InterfaceDeclaration(signature="saluda(nombre)", produces="u3", consumes="u1"),
        InterfaceDeclaration(signature="otra_cosa()", produces="u2", consumes="u3"),
    ]


def _serialized(context: AgentContext) -> str:
    """Serializa el contexto entero, tal y como lo vería el agente."""
    return json.dumps(dataclasses.asdict(context), ensure_ascii=False)


def _contract() -> Contract:
    """Contrato con las tres unidades y las interfaces de `_interfaces`."""
    now = datetime.now(timezone.utc)
    return Contract(
        id="c1",
        task_id="t1",
        team_id="team-1",
        member_ids=["a-u1", "a-u2", "a-u3"],
        units=[_unit("u1"), _unit("u2"), _unit("u3")],
        interfaces=_interfaces(),
        handoff_log=[],
        created_at=now,
        updated_at=now,
    )


class TestAgentContext:
    def test_carries_the_data_of_its_unit(self) -> None:
        """El contexto lleva la unidad, sus artefactos y su criterio."""
        context = build_agent_context(_unit("u1"), _interfaces())

        assert context.unit_id == "u1"
        assert context.title == "unidad u1"
        assert context.agent_id == "a-u1"
        assert context.artifacts == ["src/u1.py"]
        assert context.criterion == "criterio de u1"

    def test_carries_only_the_interfaces_its_unit_produces_or_consumes(self) -> None:
        """Solo viajan las interfaces que la unidad produce o consume."""
        context = build_agent_context(_unit("u1"), _interfaces())

        assert [interface.signature for interface in context.interfaces] == [
            "crea_usuario(email)",
            "saluda(nombre)",
        ]

    def test_does_not_carry_anything_from_the_other_units(self) -> None:
        """Ningún dato de las otras unidades aparece en el contexto."""
        context = build_agent_context(_unit("u1"), _interfaces())
        serialized = _serialized(context)

        for marker in OTHER_UNIT_MARKERS:
            assert marker not in serialized

    def test_has_no_field_for_the_other_units_nor_the_contract(self) -> None:
        """El contexto no tiene dónde meter las otras unidades ni el contrato."""
        context = build_agent_context(_unit("u1"), _interfaces())

        assert set(dataclasses.asdict(context)) == {
            "unit_id",
            "title",
            "agent_id",
            "artifacts",
            "criterion",
            "interfaces",
            "previous_error",
        }

    def test_needs_a_unit_agent_artifacts_and_criterion(self) -> None:
        """Sin unidad, título, agente, artefactos o criterio no hay contexto."""
        valid = {
            "unit_id": "u1",
            "title": "unidad u1",
            "agent_id": "a-u1",
            "artifacts": ["src/u1.py"],
            "criterion": "criterio de u1",
            "interfaces": [],
        }
        for field in ("unit_id", "title", "agent_id", "artifacts", "criterion"):
            with pytest.raises(ValidationError):
                AgentContext(**{**valid, field: "" if field != "artifacts" else []})


class TestAgentContextRetry:
    def test_carries_the_previous_error_of_its_own_unit(self) -> None:
        """El reintento lleva el log del criterio del intento anterior."""
        context = build_agent_context(_unit("u1"), _interfaces(), previous_error="1 failed")

        assert context.previous_error == "1 failed"

    def test_carries_no_previous_error_on_the_first_attempt(self) -> None:
        """El intento original no lleva error anterior."""
        assert build_agent_context(_unit("u1"), _interfaces()).previous_error is None

    def test_accepts_the_effective_agent_of_the_attempt(self) -> None:
        """El agente efectivo del intento (N2, N3) viaja en el contexto."""
        unit = _unit("u1")

        context = build_agent_context(unit, _interfaces(), agent_id="a-u9")

        assert context.agent_id == "a-u9"
        assert context.unit_id == "u1"
        assert context.artifacts == ["src/u1.py"]

    def test_does_not_touch_the_unit_nor_its_artifacts(self) -> None:
        """Cambiar de agente no toca el contrato: la unidad sigue igual."""
        unit = _unit("u1")

        context = build_agent_context(unit, _interfaces(), agent_id="a-u9")

        assert unit.agent_id == "a-u1"
        assert unit.artifact_paths() == ["src/u1.py"]
        assert context.artifacts is not unit.artifacts
        assert context.artifacts == unit.artifact_paths()

    def test_still_carries_nothing_from_the_other_units(self) -> None:
        """Ni el error anterior ni el agente efectivo abren la puerta a las demás unidades."""
        context = build_agent_context(
            _unit("u1"),
            _interfaces(),
            agent_id="a-u9",
            previous_error="1 failed",
        )
        serialized = _serialized(context)

        for marker in OTHER_UNIT_MARKERS:
            assert marker not in serialized


class TestAgentContextInterfaceArtifact:
    def test_carries_the_artifact_of_every_interface_it_touches(self) -> None:
        """El contexto (construido desde el contrato) lleva el artefacto de cada interfaz."""
        context = build_agent_context(_unit("u1"), _contract().interfaces)

        assert [interface.artifact for interface in context.interfaces] == [
            "src/u1.py",
            "src/u3.py",
        ]

    def test_the_interface_artifact_is_the_only_foreign_path(self) -> None:
        """La única ruta ajena que aparece es el artefacto declarado en la interfaz."""
        context = build_agent_context(_unit("u1"), _contract().interfaces)
        serialized = _serialized(context)

        assert "src/u3.py" in serialized
        assert "src/u2.py" not in serialized
        assert "unidad u2" not in serialized
        assert "unidad u3" not in serialized
        assert "a-u2" not in serialized
        assert "a-u3" not in serialized
        assert "criterio de u2" not in serialized
        assert "criterio de u3" not in serialized
        assert context.artifacts == ["src/u1.py"]

    def test_keeps_the_declared_artifact_of_each_interface(self) -> None:
        """El artefacto resuelto por el contrato viaja tal cual en el contexto."""
        interfaces = [
            InterfaceDeclaration(
                signature="crea_usuario(email)",
                produces="u1",
                consumes="u2",
                artifact="src/u1.py",
            ),
            InterfaceDeclaration(
                signature="saluda(nombre)",
                produces="u3",
                consumes="u1",
                artifact="src/u3.py",
            ),
        ]

        context = build_agent_context(_unit("u1"), interfaces)

        assert [(item.signature, item.artifact) for item in context.interfaces] == [
            ("crea_usuario(email)", "src/u1.py"),
            ("saluda(nombre)", "src/u3.py"),
        ]


class TestAgentContextOwnership:
    def test_accepts_its_own_artifact(self) -> None:
        """Escribir un artefacto propio es válido."""
        context = build_agent_context(_unit("u1"), [])

        assert context.assert_can_write("src/u1.py") is None

    def test_rejects_a_foreign_artifact_without_touching_state(self) -> None:
        """Escribir un artefacto ajeno se rechaza y no cambia el contexto."""
        context = build_agent_context(_unit("u1"), [])

        with pytest.raises(ArtifactNotOwnedError):
            context.assert_can_write("src/u2.py")

        assert context.artifacts == ["src/u1.py"]


class TestResolveArtifactPath:
    def test_accepts_a_relative_path(self) -> None:
        """Una ruta relativa se resuelve dentro del workspace."""
        assert resolve_artifact_path("demo", "src/a.py") == "demo/src/a.py"
        assert resolve_artifact_path("demo", "tests/test_a.py") == "demo/tests/test_a.py"

    @pytest.mark.parametrize("path", ["", "   ", "/etc/passwd", "../fuera.py", "../../fuera.py", ".."])
    def test_rejects_absolute_or_escaping_paths(self, path: str) -> None:
        """Una ruta absoluta o que sale del workspace se rechaza."""
        with pytest.raises(InvalidWorkspacePathError):
            resolve_artifact_path("demo", path)

    def test_does_not_touch_the_disk(self) -> None:
        """Resolver una ruta es aritmética de cadenas, no IO."""
        assert resolve_artifact_path("no-existe", "a/b/c.py") == "no-existe/a/b/c.py"

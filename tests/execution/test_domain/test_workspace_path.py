"""Tests del nombre relativo del workspace de una ejecución."""
import pytest

from coetus.execution.domain.exceptions.execution import InvalidWorkspacePathError
from coetus.execution.domain.value_objects.workspace_path import WorkspacePath


class TestWorkspacePath:
    def test_accepts_a_relative_name(self) -> None:
        """Un nombre relativo simple es un workspace válido."""
        assert WorkspacePath("demo-calculadora").value == "demo-calculadora"
        assert WorkspacePath("casos/demo").value == "casos/demo"

    @pytest.mark.parametrize("value", ["", "   ", "/tmp/fuera", "../fuera", "a/../../fuera", ".."])
    def test_rejects_empty_absolute_or_escaping_names(self, value: str) -> None:
        """Vacío, absoluto y todo lo que sale de la raíz se rechazan."""
        with pytest.raises(InvalidWorkspacePathError):
            WorkspacePath(value)

    def test_is_frozen(self) -> None:
        """El workspace es inmutable."""
        with pytest.raises(AttributeError):
            WorkspacePath("demo").value = "otro"

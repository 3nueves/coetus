"""Tests del value object de una interfaz declarada en el contrato."""
import dataclasses

import pytest

from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration
from coetus.shared.domain.exceptions import ValidationError


def _interface(**overrides: object) -> InterfaceDeclaration:
    """Construye una interfaz con el artefacto indicado."""
    arguments: dict[str, object] = {
        "signature": "create_user(email) -> UserId",
        "produces": "u1",
        "consumes": "u2",
    }
    arguments.update(overrides)
    return InterfaceDeclaration(**arguments)


class TestInterfaceDeclaration:
    def test_keeps_the_artifact_of_the_signature(self) -> None:
        """La interfaz guarda el artefacto donde vive su firma."""
        interface = _interface(artifact="src/u1.py")

        assert interface.artifact == "src/u1.py"
        assert interface.signature == "create_user(email) -> UserId"
        assert interface.produces == "u1"
        assert interface.consumes == "u2"

    def test_defaults_to_an_empty_artifact(self) -> None:
        """Sin artefacto el valor por defecto es vacío: lo resuelve el contrato."""
        assert _interface().artifact == ""

    def test_still_rejects_an_empty_signature(self) -> None:
        """La firma vacía sigue rechazándose, con o sin artefacto."""
        with pytest.raises(ValidationError):
            _interface(signature="   ")

    def test_still_rejects_producing_and_consuming_the_same_unit(self) -> None:
        """La interfaz no puede producir y consumir la misma unidad."""
        with pytest.raises(ValidationError):
            _interface(consumes="u1")

    def test_is_immutable(self) -> None:
        """El value object es inmutable: cambiar el artefacto crea otra instancia."""
        interface = _interface(artifact="src/u1.py")

        with pytest.raises(dataclasses.FrozenInstanceError):
            interface.artifact = "src/u9.py"  # type: ignore[misc]

        assert interface.artifact == "src/u1.py"

    def test_exposes_the_artifact_as_a_field(self) -> None:
        """El artefacto es un campo más del value object."""
        assert [field.name for field in dataclasses.fields(InterfaceDeclaration)] == [
            "signature",
            "produces",
            "consumes",
            "artifact",
        ]

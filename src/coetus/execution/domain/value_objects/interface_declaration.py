"""Value object de una interfaz declarada en el contrato."""
from dataclasses import dataclass

from coetus.shared.domain.exceptions import ValidationError


@dataclass(frozen=True)
class InterfaceDeclaration:
    """Interfaz declarada: firma, unidades que la producen y consumen y dónde vive la firma."""

    signature: str
    produces: str
    consumes: str
    artifact: str = ""

    def __post_init__(self) -> None:
        if not self.signature.strip():
            raise ValidationError("la firma de la interfaz no puede estar vacía")
        if self.produces == self.consumes:
            raise ValidationError(
                f"la interfaz no puede producir y consumir la misma unidad: {self.produces}"
            )

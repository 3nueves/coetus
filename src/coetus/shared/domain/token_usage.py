"""Value object compartido del uso de tokens de una llamada al modelo."""
from dataclasses import dataclass

from coetus.shared.domain.exceptions import ValidationError


@dataclass(frozen=True)
class TokenUsage:
    """Uso de tokens de una llamada al modelo: los de entrada y los de salida."""

    input_tokens: int
    output_tokens: int

    def __post_init__(self) -> None:
        if self.input_tokens < 0 or self.output_tokens < 0:
            raise ValidationError(
                f"el uso de tokens no puede ser negativo: "
                f"{self.input_tokens}/{self.output_tokens}"
            )

    @property
    def total(self) -> int:
        """Tokens totales de la llamada."""
        return self.input_tokens + self.output_tokens

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        """Suma dos usos: es como se acumula el gasto de una ejecución."""
        return TokenUsage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
        )

    @classmethod
    def zero(cls) -> "TokenUsage":
        """Uso nulo: el punto de partida de la acumulación."""
        return cls(0, 0)

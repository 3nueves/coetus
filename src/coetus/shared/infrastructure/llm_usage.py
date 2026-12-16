"""Ayudantes compartidos por los adaptadores que leen o estiman el uso de tokens."""
import math
from collections.abc import Mapping

from coetus.shared.domain.token_usage import TokenUsage

CONSERVATIVE_CHARS_PER_TOKEN = 3


def provider_usage(data: Mapping[str, object]) -> TokenUsage | None:
    """Uso que reporta el proveedor (bloque `usage`), o None si no lo trae."""
    block = data.get("usage")
    if not isinstance(block, Mapping):
        return None
    prompt = block.get("prompt_tokens")
    completion = block.get("completion_tokens")
    if not _is_token_count(prompt) or not _is_token_count(completion):
        return None
    return TokenUsage(input_tokens=prompt, output_tokens=completion)


def estimated_usage(prompt: str, response: str) -> TokenUsage:
    """Estimación conservadora del uso a partir del prompt y de la respuesta."""
    return TokenUsage(
        input_tokens=_estimated_tokens(prompt),
        output_tokens=_estimated_tokens(response),
    )


def _is_token_count(value: object) -> bool:
    """Si el valor es un entero no negativo (y no un booleano)."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _estimated_tokens(text: str) -> int:
    """Tokens estimados: el menor entero que no baja de sus caracteres entre tres."""
    return math.ceil(len(text) / CONSERVATIVE_CHARS_PER_TOKEN)

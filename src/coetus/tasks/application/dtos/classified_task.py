"""DTO con el perfil que el clasificador deduce de la frase."""
from dataclasses import dataclass, field

from coetus.shared.domain.token_usage import TokenUsage


@dataclass(frozen=True)
class ClassifiedTask:
    """Una de las tareas deducidas de la frase, con su perfil, su confianza y el uso del lote."""

    title: str
    hard: str
    medium: str
    soft: str
    criticity: str
    confidence: float
    usage: TokenUsage = field(default_factory=TokenUsage.zero)

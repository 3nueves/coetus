"""DTO de salida de una llamada al agente."""
from dataclasses import dataclass, field

from coetus.shared.domain.token_usage import TokenUsage


@dataclass(frozen=True)
class AgentRunDTO:
    """Artefactos que el agente escribió realmente, en orden, y el uso de la llamada."""

    written_paths: list[str]
    usage: TokenUsage = field(default_factory=TokenUsage.zero)

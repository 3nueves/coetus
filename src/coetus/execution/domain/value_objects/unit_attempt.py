"""Value object del intento de una unidad: su nivel, su agente y por qué falló."""
from dataclasses import dataclass, field

from coetus.shared.domain.exceptions import ValidationError
from coetus.shared.domain.token_usage import TokenUsage

ORIGINAL_ATTEMPT = "original"
RETRY_WITH_CONTEXT = "n1"
CHANGE_AGENT = "n2"
RECOMPOSE_UNIT = "n3"
VALID_REPAIR_LEVELS = frozenset(
    {ORIGINAL_ATTEMPT, RETRY_WITH_CONTEXT, CHANGE_AGENT, RECOMPOSE_UNIT}
)


@dataclass(frozen=True)
class UnitAttempt:
    """Un intento de ejecutar una unidad: su nivel, su agente, por qué falló y su uso."""

    level: str
    agent_id: str
    passed: bool
    reason: str | None
    criterion_log: str
    usage: TokenUsage = field(default_factory=TokenUsage.zero)

    def __post_init__(self) -> None:
        if self.level not in VALID_REPAIR_LEVELS:
            raise ValidationError(f"nivel de intento inválido: {self.level}")
        if not self.agent_id.strip():
            raise ValidationError("el intento necesita un agente")
        if self.passed and self.reason is not None:
            raise ValidationError(f"el intento que pasa no lleva motivo: {self.level}")
        if not self.passed and not (self.reason or "").strip():
            raise ValidationError(f"el intento que falla necesita un motivo: {self.level}")

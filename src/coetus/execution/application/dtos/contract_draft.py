"""DTO del borrador que propone el modelo: unidades e interfaces, sin persistir."""
from dataclasses import dataclass, field

from coetus.execution.application.dtos.unit_draft import InterfaceDraft, UnitDraft
from coetus.shared.domain.token_usage import TokenUsage


@dataclass(frozen=True)
class ContractDraft:
    """Lo que propone el modelo: unidades e interfaces, sin persistir y sin validar."""

    units: list[UnitDraft]
    interfaces: list[InterfaceDraft]
    usage: TokenUsage = field(default_factory=TokenUsage.zero)

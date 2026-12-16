"""DTOs de entrada: lo que el orquestador declara al crear el contrato."""
from dataclasses import dataclass


@dataclass(frozen=True)
class UnitDraft:
    """Borrador de una unidad del contrato."""

    id: str
    title: str
    agent_id: str
    artifacts: list[str]
    depends_on: list[str]
    criterion: str


@dataclass(frozen=True)
class InterfaceDraft:
    """Borrador de una interfaz declarada en el contrato."""

    signature: str
    produces: str
    consumes: str
    artifact: str | None = None

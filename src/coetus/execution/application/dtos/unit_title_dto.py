"""DTO del título de una unidad de un contrato."""
from dataclasses import dataclass


@dataclass(frozen=True)
class UnitTitleDTO:
    """Título de una unidad de un contrato: lo justo para pintarla."""

    contract_id: str
    unit_id: str
    title: str

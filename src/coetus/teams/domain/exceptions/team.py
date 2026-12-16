"""Excepciones de dominio del módulo teams."""
from coetus.shared.domain.exceptions import DomainException


class UncoveredHardArchetypeError(DomainException):
    """Ningún agente del catálogo cubre el arquetipo hard requerido."""

    def __init__(self, archetype: str) -> None:
        super().__init__(f"ningún agente del catálogo cubre el arquetipo hard: {archetype}")
        self.archetype = archetype

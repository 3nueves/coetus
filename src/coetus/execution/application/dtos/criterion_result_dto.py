"""DTO de salida de la ejecución del criterio de una unidad."""
from dataclasses import dataclass


@dataclass(frozen=True)
class CriterionResultDTO:
    """Resultado del criterio: si pasó, su código de salida y su log."""

    passed: bool
    exit_code: int
    log: str

"""Value object con la puntuación de un candidato evaluado por el greedy."""
from dataclasses import dataclass


@dataclass(frozen=True)
class CandidateScore:
    """Puntuación de un agente candidato para un nivel requerido."""

    agent_id: str
    agent_name: str
    level: str
    agent_level: str
    score: float
    selected: bool

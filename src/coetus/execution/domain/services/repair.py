"""Reglas puras de la reparación: qué nivel toca, con qué agente y con qué presupuesto.

El cálculo del siguiente candidato y la recomposición **delegan** en las funciones puras
del módulo `teams`: aquí no se define ninguna afinidad, ninguna cobertura ni ningún peso.
"""
from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.execution.domain.value_objects.unit_attempt import (
    CHANGE_AGENT,
    ORIGINAL_ATTEMPT,
    RETRY_WITH_CONTEXT,
    UnitAttempt,
)
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.domain.services.affinity import (
    LEVELS,
    NO_MATCH_SCORE,
    coverage,
    level_coverage,
)
from coetus.teams.domain.services.composition import compose_team

INTERFACE_FAILURE_EXIT_CODE = 2


def is_interface_failure(exit_code: int) -> bool:
    """Un criterio que sale con el código reservado a la interfaz rota."""
    return exit_code == INTERFACE_FAILURE_EXIT_CODE


def retries_used(attempts: list[UnitAttempt]) -> int:
    """Reintentos gastados: los intentos que no son el original."""
    return sum(1 for attempt in attempts if attempt.level != ORIGINAL_ATTEMPT)


def budget_exhausted(attempts: list[UnitAttempt], budget: int) -> bool:
    """Si la unidad ya gastó su presupuesto de reintentos."""
    return retries_used(attempts) >= budget


def next_level(attempts: list[UnitAttempt]) -> str:
    """Nivel que toca: N1 mientras no haya reintentos; después N2 (o N3 si no hay candidato)."""
    if retries_used(attempts) == 0:
        return RETRY_WITH_CONTEXT
    return CHANGE_AGENT


def unit_level(required: RequiredProfile, profile: AgentProfile) -> str:
    """Nivel requerido que el agente cubre mejor (empate: hard → medium → soft)."""
    best_level = LEVELS[0]
    best_score = NO_MATCH_SCORE
    for level in LEVELS:
        score = level_coverage(required, profile, level)
        if score > best_score:
            best_level = level
            best_score = score
    return best_level


def next_best_agent(
    required: RequiredProfile,
    level: str,
    candidates: list[Agent],
    tried: set[str],
) -> Agent | None:
    """Siguiente mejor candidato del score para ese nivel, o None si nadie lo cubre."""
    pool = [agent for agent in candidates if agent.id not in tried]
    if not pool:
        return None
    ranked = sorted(
        pool,
        key=lambda agent: (
            -level_coverage(required, agent.profile, level),
            -coverage(required, agent.profile),
            agent.id,
        ),
    )
    best = ranked[0]
    if level_coverage(required, best.profile, level) == NO_MATCH_SCORE:
        return None
    return best


def recompose_unit(
    required: RequiredProfile,
    level: str,
    candidates: list[Agent],
) -> Agent | None:
    """El agente que la composición pura asigna a ese nivel, o None si no asigna a nadie."""
    _team, evaluated = compose_team(required, candidates)
    selected = [
        candidate.agent_id
        for candidate in evaluated
        if candidate.level == level and candidate.selected
    ]
    if not selected:
        return None
    return next((agent for agent in candidates if agent.id == selected[0]), None)

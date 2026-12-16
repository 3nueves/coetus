"""Funciones puras de afinidad entre perfiles: sin base de datos y sin red."""
from itertools import combinations

from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.shared.domain.exceptions import ValidationError
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.domain.entities.team import TeamScore
from coetus.teams.domain.value_objects.affinity_weights import (
    AFFINITY_WEIGHTS,
    ARCHETYPE_RELATIONS,
)

LEVELS: tuple[str, ...] = ("hard", "medium", "soft")
RELATION_FACTOR = 0.5
EXACT_MATCH_SCORE = 1.0
NO_MATCH_SCORE = 0.0


def has_affinity(archetype_a: str, archetype_b: str) -> bool:
    """Indica si dos arquetipos distintos están relacionados en el grafo."""
    if archetype_a == archetype_b:
        return False
    return archetype_b in ARCHETYPE_RELATIONS.get(archetype_a, ())


def match_score(
    required_archetype: str,
    agent_archetype: str,
    required_level: str,
    agent_level: str,
) -> float:
    """Puntúa el encaje de un arquetipo de agente contra un arquetipo requerido."""
    if required_level == agent_level:
        weight = EXACT_MATCH_SCORE
    else:
        weight = AFFINITY_WEIGHTS[(required_level, agent_level)]
    if required_archetype == agent_archetype:
        return weight
    if has_affinity(required_archetype, agent_archetype):
        return weight * RELATION_FACTOR
    return NO_MATCH_SCORE


def best_level_coverage(
    required: RequiredProfile,
    profile: AgentProfile,
    level: str,
) -> tuple[str, float]:
    """Devuelve el nivel del agente que mejor cubre el nivel requerido, con su puntuación."""
    required_archetype = required.archetype_at(level).value
    scored = [
        (
            agent_level,
            match_score(
                required_archetype,
                profile.archetype_at(agent_level).value,
                level,
                agent_level,
            ),
        )
        for agent_level in LEVELS
    ]
    return max(scored, key=lambda item: item[1])


def level_coverage(required: RequiredProfile, profile: AgentProfile, level: str) -> float:
    """Cobertura de un agente sobre un nivel requerido concreto."""
    return best_level_coverage(required, profile, level)[1]


def coverage(required: RequiredProfile, profile: AgentProfile) -> float:
    """Cobertura media de un agente sobre los tres niveles requeridos."""
    scores = [level_coverage(required, profile, level) for level in LEVELS]
    return sum(scores) / len(LEVELS)


def pair_conviviality(profile_a: AgentProfile, profile_b: AgentProfile) -> float:
    """Convivencia entre dos perfiles: complementariedad media por nivel."""
    scores = []
    for level in LEVELS:
        archetype_a = profile_a.archetype_at(level).value
        archetype_b = profile_b.archetype_at(level).value
        if has_affinity(archetype_a, archetype_b):
            scores.append(AFFINITY_WEIGHTS[(level, level)])
        else:
            scores.append(NO_MATCH_SCORE)
    return sum(scores) / len(LEVELS)


def team_score(required: RequiredProfile, assignment: dict[str, AgentProfile]) -> TeamScore:
    """Puntúa el equipo: cobertura del miembro asignado a cada nivel y convivencia por pares."""
    if not assignment:
        raise ValidationError("no se puede puntuar un equipo sin miembros")
    unknown = sorted(set(assignment) - set(LEVELS))
    if unknown:
        raise ValidationError(f"nivel desconocido en la asignación: {unknown}")
    coverage_by_level = {
        level: level_coverage(required, assignment[level], level)
        if level in assignment
        else NO_MATCH_SCORE
        for level in LEVELS
    }
    coverage_mean = sum(coverage_by_level.values()) / len(LEVELS)
    profiles = list(assignment.values())
    if len(profiles) < 2:
        conviviality = NO_MATCH_SCORE
    else:
        pairs = [pair_conviviality(a, b) for a, b in combinations(profiles, 2)]
        conviviality = sum(pairs) / len(pairs)
    return TeamScore(
        coverage_hard=coverage_by_level["hard"],
        coverage_medium=coverage_by_level["medium"],
        coverage_soft=coverage_by_level["soft"],
        coverage=coverage_mean,
        conviviality=conviviality,
        total=coverage_mean + conviviality,
    )

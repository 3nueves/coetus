"""Composición del equipo con un algoritmo greedy: pura, sin IO."""
from datetime import datetime, timezone
from uuid import uuid4

from coetus.agents.domain.entities.agent import Agent
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.domain.entities.team import Team
from coetus.teams.domain.exceptions.team import UncoveredHardArchetypeError
from coetus.teams.domain.services.affinity import (
    LEVELS,
    NO_MATCH_SCORE,
    best_level_coverage,
    coverage,
    team_score,
)
from coetus.teams.domain.value_objects.candidate_score import CandidateScore

HARD_LEVEL = "hard"


def compose_team(
    required: RequiredProfile,
    candidates: list[Agent],
) -> tuple[Team, list[CandidateScore]]:
    """Elige un agente por nivel requerido sin repetir ninguno y puntúa el equipo."""
    if not candidates:
        raise UncoveredHardArchetypeError(required.hard.value)

    evaluated: list[CandidateScore] = []
    chosen_by_level: dict[str, Agent] = {}
    taken: set[str] = set()

    for level in LEVELS:
        pool = [agent for agent in candidates if agent.id not in taken]
        if not pool:
            break
        ranked = sorted(
            pool,
            key=lambda agent: (
                -best_level_coverage(required, agent.profile, level)[1],
                -coverage(required, agent.profile),
                agent.id,
            ),
        )
        best = ranked[0]
        best_score = best_level_coverage(required, best.profile, level)[1]
        if best_score == NO_MATCH_SCORE:
            if level == HARD_LEVEL:
                raise UncoveredHardArchetypeError(required.hard.value)
            continue
        taken.add(best.id)
        chosen_by_level[level] = best
        for agent in ranked:
            agent_level, score = best_level_coverage(required, agent.profile, level)
            evaluated.append(
                CandidateScore(
                    agent_id=agent.id,
                    agent_name=agent.name,
                    level=level,
                    agent_level=agent_level,
                    score=score,
                    selected=agent.id == best.id,
                )
            )

    now = datetime.now(timezone.utc)
    team = Team(
        id=str(uuid4()),
        member_ids=[agent.id for agent in chosen_by_level.values()],
        score=team_score(
            required,
            {level: agent.profile for level, agent in chosen_by_level.items()},
        ),
        created_at=now,
        updated_at=now,
    )
    return team, evaluated

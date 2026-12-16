"""DTO con la explicación del equipo construida por plantilla."""
from dataclasses import dataclass

from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.domain.entities.team import TeamScore
from coetus.teams.domain.value_objects.candidate_score import CandidateScore


@dataclass(frozen=True)
class TeamExplanation:
    """Por qué de la composición, con los números del score y sin llamar a ningún modelo."""

    headline: str
    lines: list[str]

    @classmethod
    def build(
        cls,
        task_title: str,
        required: RequiredProfile,
        criticity: str,
        selected: list[CandidateScore],
        score: TeamScore,
    ) -> "TeamExplanation":
        """Compone la explicación a partir de los números del score."""
        lines = [
            f"{candidate.level}-{candidate.agent_level} con {candidate.agent_name}: "
            f"{candidate.score:.2f}"
            for candidate in selected
        ]
        lines.append(
            f"requerido: hard={required.hard.value}, medium={required.medium.value}, "
            f"soft={required.soft.value}"
        )
        headline = (
            f"Equipo para «{task_title}»: cobertura {score.coverage:.2f} "
            f"(hard {score.coverage_hard:.2f}, medium {score.coverage_medium:.2f}, "
            f"soft {score.coverage_soft:.2f}) + convivencia {score.conviviality:.2f} "
            f"= {score.total:.2f}. Criticidad {criticity}."
        )
        return cls(headline=headline, lines=lines)

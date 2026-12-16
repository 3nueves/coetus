"""Value object ContractProblem: la regla que incumple un borrador y dónde."""
from dataclasses import dataclass

RULE_EMPTY_UNITS = "empty_units"
RULE_DUPLICATE_UNIT = "duplicate_unit"
RULE_EMPTY_CRITERION = "empty_criterion"
RULE_UNIT_WITHOUT_ARTIFACTS = "unit_without_artifacts"
RULE_EMPTY_ARTIFACT = "empty_artifact"
RULE_AGENT_NOT_IN_TEAM = "agent_not_in_team"
RULE_DUPLICATE_ARTIFACT_OWNER = "duplicate_artifact_owner"
RULE_UNKNOWN_DEPENDENCY = "unknown_dependency"
RULE_CYCLIC_DEPENDENCY = "cyclic_dependency"
RULE_UNKNOWN_INTERFACE_UNIT = "unknown_interface_unit"
RULE_INTERFACE_ARTIFACT_NOT_OWNED = "interface_artifact_not_owned"
RULE_INVALID_INTERFACE = "invalid_interface"


@dataclass(frozen=True)
class ContractProblem:
    """Problema de un borrador de contrato: la regla que incumple y dónde."""

    rule: str
    detail: str
    unit_id: str = ""
    artifact: str = ""

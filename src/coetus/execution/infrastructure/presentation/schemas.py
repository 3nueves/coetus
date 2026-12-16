"""Schemas Pydantic del módulo execution (el contrato)."""
from datetime import datetime

from pydantic import BaseModel, Field

from coetus.execution.application.dtos.contract_draft_result import (
    ContractDraftResult,
    ProblemResult,
)
from coetus.execution.application.dtos.contract_result import (
    ArtifactResult,
    ContractResult,
    UnitListResult,
    UnitResult,
)
from coetus.execution.application.dtos.execution_dto import (
    ExecutionDTO,
    TokenUsageDTO,
    UnitAttemptDTO,
    UnitOutcomeDTO,
)
from coetus.execution.application.dtos.unit_draft import UnitDraft


class UnitRequest(BaseModel):
    """Unidad declarada en el contrato."""

    id: str = Field(..., min_length=1, max_length=64)
    title: str = Field(..., min_length=1, max_length=255)
    agent_id: str = Field(..., min_length=1, max_length=36)
    artifacts: list[str] = Field(..., min_length=1)
    depends_on: list[str] = Field(default_factory=list)
    criterion: str = Field(..., min_length=1)


class InterfaceRequest(BaseModel):
    """Interfaz declarada en el contrato."""

    signature: str = Field(..., min_length=1, max_length=255)
    produces: str = Field(..., min_length=1, max_length=64)
    consumes: str = Field(..., min_length=1, max_length=64)
    artifact: str | None = Field(default=None, max_length=512)


class CreateContractRequest(BaseModel):
    """Cuerpo de creación del contrato."""

    task_id: str = Field(..., min_length=1, max_length=36)
    units: list[UnitRequest] = Field(..., min_length=1)
    interfaces: list[InterfaceRequest] = Field(default_factory=list)


class ReserveArtifactRequest(BaseModel):
    """Cuerpo de reserva de un artefacto."""

    path: str = Field(..., min_length=1, max_length=512)


class ArtifactResponse(BaseModel):
    """Artefacto del contrato con su dueño y su estado."""

    path: str
    unit_id: str
    status: str

    @classmethod
    def from_dto(cls, dto: ArtifactResult) -> "ArtifactResponse":
        """Convierte el DTO en respuesta HTTP."""
        return cls(path=dto.path, unit_id=dto.unit_id, status=dto.status)


class UnitResponse(BaseModel):
    """Unidad del contrato con sus artefactos, dependencias y criterio."""

    id: str
    title: str
    agent_id: str
    artifacts: list[ArtifactResponse]
    depends_on: list[str]
    criterion: str
    status: str

    @classmethod
    def from_dto(cls, dto: UnitResult) -> "UnitResponse":
        """Convierte el DTO en respuesta HTTP."""
        return cls(
            id=dto.id,
            title=dto.title,
            agent_id=dto.agent_id,
            artifacts=[ArtifactResponse.from_dto(artifact) for artifact in dto.artifacts],
            depends_on=list(dto.depends_on),
            criterion=dto.criterion,
            status=dto.status,
        )


class InterfaceResponse(BaseModel):
    """Interfaz declarada en el contrato."""

    signature: str
    produces: str
    consumes: str
    artifact: str


class ContractResponse(BaseModel):
    """Contrato completo: tarea, equipo, unidades, interfaces y handoff."""

    contract_id: str
    task_id: str
    team_id: str
    member_ids: list[str]
    units: list[UnitResponse]
    interfaces: list[InterfaceResponse]
    handoff: list[str]
    created_at: datetime

    @classmethod
    def from_dto(cls, dto: ContractResult) -> "ContractResponse":
        """Convierte el DTO en respuesta HTTP."""
        return cls(
            contract_id=dto.contract_id,
            task_id=dto.task_id,
            team_id=dto.team_id,
            member_ids=list(dto.member_ids),
            units=[UnitResponse.from_dto(unit) for unit in dto.units],
            interfaces=[
                InterfaceResponse(
                    signature=interface.signature,
                    produces=interface.produces,
                    consumes=interface.consumes,
                    artifact=interface.artifact,
                )
                for interface in dto.interfaces
            ],
            handoff=list(dto.handoff),
            created_at=dto.created_at,
        )


class UnitListResponse(BaseModel):
    """Contenedor paginado de unidades."""

    items: list[UnitResponse]
    total: int
    page: int
    per_page: int

    @classmethod
    def from_dto(cls, dto: UnitListResult) -> "UnitListResponse":
        """Convierte el DTO en respuesta HTTP."""
        return cls(
            items=[UnitResponse.from_dto(unit) for unit in dto.items],
            total=dto.total,
            page=dto.page,
            per_page=dto.per_page,
        )


class DraftContractRequest(BaseModel):
    """Cuerpo de la petición del borrador: la tarea y, si el humano quiere, sus pistas."""

    task_id: str = Field(..., min_length=1, max_length=36)
    hints: str = Field(default="", max_length=2000)


class DraftUnitResponse(BaseModel):
    """Unidad del borrador, con la misma forma que el cuerpo de POST /api/v1/contracts."""

    id: str
    title: str
    agent_id: str
    artifacts: list[str]
    depends_on: list[str]
    criterion: str

    @classmethod
    def from_draft(cls, draft: UnitDraft) -> "DraftUnitResponse":
        """Convierte el borrador de unidad en respuesta HTTP."""
        return cls(
            id=draft.id,
            title=draft.title,
            agent_id=draft.agent_id,
            artifacts=list(draft.artifacts),
            depends_on=list(draft.depends_on),
            criterion=draft.criterion,
        )


class ProblemResponse(BaseModel):
    """Problema del borrador: la regla que incumple y dónde."""

    rule: str
    unit_id: str
    artifact: str
    detail: str

    @classmethod
    def from_dto(cls, dto: ProblemResult) -> "ProblemResponse":
        """Convierte el DTO del problema en respuesta HTTP."""
        return cls(rule=dto.rule, unit_id=dto.unit_id, artifact=dto.artifact, detail=dto.detail)


class ContractDraftResponse(BaseModel):
    """Borrador de contrato: la tarea, el equipo, el plan, si es válido y sus problemas."""

    task_id: str
    team_id: str
    member_ids: list[str]
    units: list[DraftUnitResponse]
    interfaces: list[InterfaceResponse]
    valid: bool
    problems: list[ProblemResponse]

    @classmethod
    def from_dto(cls, dto: ContractDraftResult) -> "ContractDraftResponse":
        """Convierte el DTO del borrador en respuesta HTTP."""
        return cls(
            task_id=dto.task_id,
            team_id=dto.team_id,
            member_ids=list(dto.member_ids),
            units=[DraftUnitResponse.from_draft(unit) for unit in dto.units],
            interfaces=[
                InterfaceResponse(
                    signature=interface.signature,
                    produces=interface.produces,
                    consumes=interface.consumes,
                    artifact=interface.artifact or "",
                )
                for interface in dto.interfaces
            ],
            valid=dto.valid,
            problems=[ProblemResponse.from_dto(problem) for problem in dto.problems],
        )


class LaunchExecutionRequest(BaseModel):
    """Cuerpo de lanzamiento de una ejecución."""

    contract_id: str = Field(..., min_length=1, max_length=36)
    workspace: str = Field(..., min_length=1, max_length=255, examples=["demo-calculadora"])


class TokenUsageResponse(BaseModel):
    """Uso de tokens de un intento, de una unidad o de una ejecución."""

    input_tokens: int
    output_tokens: int
    total: int

    @classmethod
    def from_dto(cls, dto: TokenUsageDTO) -> "TokenUsageResponse":
        """Convierte el DTO en respuesta HTTP."""
        return cls(
            input_tokens=dto.input_tokens,
            output_tokens=dto.output_tokens,
            total=dto.total,
        )


class UnitAttemptResponse(BaseModel):
    """Intento de ejecutar una unidad: su nivel, su agente y por qué falló."""

    level: str
    agent_id: str
    passed: bool
    reason: str | None
    criterion_log: str
    usage: TokenUsageResponse

    @classmethod
    def from_dto(cls, dto: UnitAttemptDTO) -> "UnitAttemptResponse":
        """Convierte el DTO en respuesta HTTP."""
        return cls(
            level=dto.level,
            agent_id=dto.agent_id,
            passed=dto.passed,
            reason=dto.reason,
            criterion_log=dto.criterion_log,
            usage=TokenUsageResponse.from_dto(dto.usage),
        )


class UnitOutcomeResponse(BaseModel):
    """Resultado de una unidad del plan: su estado, su motivo, su log y sus intentos."""

    unit_id: str
    status: str
    reason: str | None
    criterion_log: str
    attempts: list[UnitAttemptResponse] = Field(default_factory=list)
    tokens: TokenUsageResponse
    estimated_cost: float | None

    @classmethod
    def from_dto(cls, dto: UnitOutcomeDTO) -> "UnitOutcomeResponse":
        """Convierte el DTO en respuesta HTTP."""
        return cls(
            unit_id=dto.unit_id,
            status=dto.status,
            reason=dto.reason,
            criterion_log=dto.criterion_log,
            attempts=[UnitAttemptResponse.from_dto(attempt) for attempt in dto.attempts],
            tokens=TokenUsageResponse.from_dto(dto.tokens),
            estimated_cost=dto.estimated_cost,
        )


class ExecutionResponse(BaseModel):
    """Ejecución completa: su estado, su plan y el resultado de cada unidad."""

    execution_id: str
    contract_id: str
    workspace: str
    status: str
    unit_ids: list[str]
    units: list[UnitOutcomeResponse]
    created_at: datetime
    finished_at: datetime | None
    tokens: TokenUsageResponse
    estimated_cost: float | None

    @classmethod
    def from_dto(cls, dto: ExecutionDTO) -> "ExecutionResponse":
        """Convierte el DTO en respuesta HTTP."""
        return cls(
            execution_id=dto.execution_id,
            contract_id=dto.contract_id,
            workspace=dto.workspace,
            status=dto.status,
            unit_ids=list(dto.unit_ids),
            units=[UnitOutcomeResponse.from_dto(outcome) for outcome in dto.outcomes],
            created_at=dto.created_at,
            finished_at=dto.finished_at,
            tokens=TokenUsageResponse.from_dto(dto.tokens),
            estimated_cost=dto.estimated_cost,
        )

"""Rutas HTTP del módulo execution (el contrato)."""
from typing import Annotated

from fastapi import APIRouter, Depends, status

from coetus.execution.application.commands.create_contract import CreateContract
from coetus.execution.application.commands.deliver_unit import DeliverUnit
from coetus.execution.application.commands.reserve_artifact import ReserveArtifact
from coetus.execution.application.dtos.unit_draft import InterfaceDraft, UnitDraft
from coetus.execution.application.queries.draft_contract import DraftContract
from coetus.execution.application.queries.get_contract import GetContract
from coetus.execution.application.queries.list_units import ListUnits
from coetus.execution.infrastructure.presentation.deps import (
    get_create_contract,
    get_deliver_unit,
    get_draft_contract,
    get_get_contract,
    get_list_units,
    get_reserve_artifact,
)
from coetus.execution.infrastructure.presentation.schemas import (
    ArtifactResponse,
    ContractDraftResponse,
    ContractResponse,
    CreateContractRequest,
    DraftContractRequest,
    ReserveArtifactRequest,
    UnitListResponse,
    UnitResponse,
)
from coetus.shared.infrastructure.presentation.api_key import require_api_key

router = APIRouter(prefix="/api/v1/contracts", tags=["contracts"])


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_api_key)])
async def create_contract(
    body: CreateContractRequest,
    use_case: Annotated[CreateContract, Depends(get_create_contract)],
) -> ContractResponse:
    """Crea el contrato de la tarea con sus unidades e interfaces."""
    result = await use_case.execute(
        task_id=body.task_id,
        units=[
            UnitDraft(
                id=unit.id,
                title=unit.title,
                agent_id=unit.agent_id,
                artifacts=list(unit.artifacts),
                depends_on=list(unit.depends_on),
                criterion=unit.criterion,
            )
            for unit in body.units
        ],
        interfaces=[
            InterfaceDraft(
                signature=interface.signature,
                produces=interface.produces,
                consumes=interface.consumes,
                artifact=interface.artifact,
            )
            for interface in body.interfaces
        ],
    )
    return ContractResponse.from_dto(result)


@router.post("/draft", status_code=status.HTTP_200_OK, dependencies=[Depends(require_api_key)])
async def draft_contract(
    body: DraftContractRequest,
    use_case: Annotated[DraftContract, Depends(get_draft_contract)],
) -> ContractDraftResponse:
    """Propone el borrador del contrato de la tarea; no lo persiste."""
    return ContractDraftResponse.from_dto(await use_case.execute(body.task_id, body.hints))


@router.get("/{contract_id}")
async def get_contract(
    contract_id: str,
    use_case: Annotated[GetContract, Depends(get_get_contract)],
) -> ContractResponse:
    """Devuelve el contrato entero."""
    return ContractResponse.from_dto(await use_case.execute(contract_id))


@router.get("/{contract_id}/units")
async def list_units(
    contract_id: str,
    use_case: Annotated[ListUnits, Depends(get_list_units)],
) -> UnitListResponse:
    """Lista las unidades del contrato en orden de declaración."""
    return UnitListResponse.from_dto(await use_case.execute(contract_id))


@router.post("/{contract_id}/units/{unit_id}/artifacts", dependencies=[Depends(require_api_key)])
async def reserve_artifact(
    contract_id: str,
    unit_id: str,
    body: ReserveArtifactRequest,
    use_case: Annotated[ReserveArtifact, Depends(get_reserve_artifact)],
) -> ArtifactResponse:
    """Reserva un artefacto de la unidad."""
    result = await use_case.execute(contract_id, unit_id, body.path)
    return ArtifactResponse.from_dto(result)


@router.post("/{contract_id}/units/{unit_id}/deliver", dependencies=[Depends(require_api_key)])
async def deliver_unit(
    contract_id: str,
    unit_id: str,
    use_case: Annotated[DeliverUnit, Depends(get_deliver_unit)],
) -> UnitResponse:
    """Entrega la unidad y registra la línea de handoff."""
    return UnitResponse.from_dto(await use_case.execute(contract_id, unit_id))

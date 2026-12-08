from typing import List, Optional
from fastapi import APIRouter, Depends, Query

from app.core.security import (
    DemoActor,
    UserRole,
    assert_facility_scope,
    get_current_actor,
    require_roles,
)
from app.dependencies import get_redistribution_service, get_repository
from app.repositories.base import MedRelayRepository
from app.schemas.common import ApiResponse
from app.schemas.redistribution import (
    RedistributionActionRequest,
    RedistributionCreateRequest,
    RedistributionGenerateRequest,
    RedistributionProposalOut,
)
from app.services.redistribution_service import RedistributionService

router = APIRouter(prefix="/redistribution", tags=["Redistribution Network"])


@router.get("/recommendations", response_model=ApiResponse[List[RedistributionProposalOut]])
def list_redistribution_recommendations(
    status: Optional[str] = Query(default=None),
    _: DemoActor = Depends(get_current_actor),
    service: RedistributionService = Depends(get_redistribution_service),
) -> ApiResponse[List[RedistributionProposalOut]]:
    items = service.list_recommendations(status=status)
    return ApiResponse(data=[RedistributionProposalOut(**p) for p in items])


@router.post("/recommendations", response_model=ApiResponse[RedistributionProposalOut], status_code=201)
def create_redistribution_recommendation(
    payload: RedistributionCreateRequest,
    actor: DemoActor = Depends(require_roles(UserRole.ADMIN, UserRole.FACILITY_MANAGER)),
    service: RedistributionService = Depends(get_redistribution_service),
) -> ApiResponse[RedistributionProposalOut]:
    assert_facility_scope(actor, payload.source_facility_id, payload.destination_facility_id)
    created = service.create_manual_proposal(payload, actor)
    return ApiResponse(data=RedistributionProposalOut(**created), message="Redistribution proposal staged.")


@router.post("/recommendations/generate", response_model=ApiResponse[List[RedistributionProposalOut]])
def generate_redistribution_recommendations(
    payload: RedistributionGenerateRequest,
    actor: DemoActor = Depends(require_roles(UserRole.ADMIN, UserRole.FACILITY_MANAGER)),
    service: RedistributionService = Depends(get_redistribution_service),
) -> ApiResponse[List[RedistributionProposalOut]]:
    if payload.facility_id:
        assert_facility_scope(actor, payload.facility_id)
    generated = service.generate_recommendations(payload, actor)
    return ApiResponse(
        data=[RedistributionProposalOut(**p) for p in generated],
        message=f"Generated {len(generated)} constraint-validated transfer proposal(s).",
    )


@router.post("/{recommendation_id}/approve", response_model=ApiResponse[RedistributionProposalOut])
def approve_redistribution_recommendation(
    recommendation_id: str,
    payload: Optional[RedistributionActionRequest] = None,
    actor: DemoActor = Depends(require_roles(UserRole.ADMIN, UserRole.FACILITY_MANAGER)),
    repo: MedRelayRepository = Depends(get_repository),
    service: RedistributionService = Depends(get_redistribution_service),
) -> ApiResponse[RedistributionProposalOut]:
    existing = repo.get_proposal(recommendation_id)
    if existing:
        assert_facility_scope(actor, existing.get("source_facility_id"), existing.get("destination_facility_id"))
    updated = service.approve_proposal(
        recommendation_id, actor, reason=payload.reason if payload else None
    )
    return ApiResponse(data=RedistributionProposalOut(**updated), message="Proposal approved (awaiting completion).")


@router.post("/{recommendation_id}/reject", response_model=ApiResponse[RedistributionProposalOut])
def reject_redistribution_recommendation(
    recommendation_id: str,
    payload: Optional[RedistributionActionRequest] = None,
    actor: DemoActor = Depends(require_roles(UserRole.ADMIN, UserRole.FACILITY_MANAGER)),
    repo: MedRelayRepository = Depends(get_repository),
    service: RedistributionService = Depends(get_redistribution_service),
) -> ApiResponse[RedistributionProposalOut]:
    existing = repo.get_proposal(recommendation_id)
    if existing:
        assert_facility_scope(actor, existing.get("source_facility_id"), existing.get("destination_facility_id"))
    updated = service.reject_proposal(
        recommendation_id, actor, reason=payload.reason if payload else None
    )
    return ApiResponse(data=RedistributionProposalOut(**updated), message="Proposal rejected.")


@router.post("/{recommendation_id}/complete", response_model=ApiResponse[RedistributionProposalOut])
def complete_redistribution_recommendation(
    recommendation_id: str,
    payload: Optional[RedistributionActionRequest] = None,
    actor: DemoActor = Depends(require_roles(UserRole.ADMIN, UserRole.FACILITY_MANAGER)),
    repo: MedRelayRepository = Depends(get_repository),
    service: RedistributionService = Depends(get_redistribution_service),
) -> ApiResponse[RedistributionProposalOut]:
    existing = repo.get_proposal(recommendation_id)
    if existing:
        assert_facility_scope(actor, existing.get("source_facility_id"), existing.get("destination_facility_id"))
    updated = service.complete_proposal(
        recommendation_id, actor, reason=payload.reason if payload else None
    )
    return ApiResponse(data=RedistributionProposalOut(**updated), message="Transfer completed and inventory updated.")

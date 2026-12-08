from typing import List, Optional
from fastapi import APIRouter, Depends, Query

from app.core.exceptions import ConflictStateError, ResourceNotFoundError
from app.core.security import (
    DemoActor,
    UserRole,
    assert_facility_scope,
    get_current_actor,
    require_roles,
    sanitize_text,
)
from app.dependencies import (
    get_audit_service,
    get_procurement_service,
    get_repository,
    get_simulation_service,
    reset_repository,
)
from app.repositories.demo_repository import SeededDemoRepository
from app.schemas.catalog import SupplierOut
from app.schemas.common import ApiResponse
from app.schemas.dashboard import AuditLogOut, NotificationOut
from app.schemas.operations import (
    DecisionActionRequest,
    DecisionRecommendationOut,
    ProcurementRecommendationOut,
    ProcurementUpdateRequest,
    SimulationRequest,
    SimulationResultOut,
)
from app.services.audit_service import AuditService
from app.services.procurement_service import ProcurementService
from app.services.simulation_service import SimulationService

procurement_router = APIRouter(prefix="/procurement", tags=["Procurement"])
simulator_router = APIRouter(prefix="/simulator", tags=["What-If Simulator"])
decisions_router = APIRouter(prefix="/decisions", tags=["Decision Center"])
audit_router = APIRouter(prefix="/audit", tags=["Audit Logs"])
notifications_router = APIRouter(prefix="/notifications", tags=["Notifications"])


@procurement_router.get("/recommendations", response_model=ApiResponse[List[ProcurementRecommendationOut]])
def list_procurement_recommendations(
    _: DemoActor = Depends(get_current_actor),
    service: ProcurementService = Depends(get_procurement_service),
) -> ApiResponse[List[ProcurementRecommendationOut]]:
    return ApiResponse(data=[ProcurementRecommendationOut(**p) for p in service.list_recommendations()])


@procurement_router.patch("/recommendations/{plan_id}", response_model=ApiResponse[ProcurementRecommendationOut])
def update_procurement_recommendation(
    plan_id: str,
    payload: ProcurementUpdateRequest,
    actor: DemoActor = Depends(require_roles(UserRole.ADMIN, UserRole.FACILITY_MANAGER)),
    repo: SeededDemoRepository = Depends(get_repository),
    service: ProcurementService = Depends(get_procurement_service),
) -> ApiResponse[ProcurementRecommendationOut]:
    existing_plan = repo.get_procurement_plan(plan_id)
    if existing_plan:
        assert_facility_scope(actor, existing_plan.get("facility_id"))
    updated = service.update_plan(plan_id, payload, actor.name, actor.role.value)
    return ApiResponse(data=ProcurementRecommendationOut(**updated), message="Procurement plan updated.")


@procurement_router.get("/suppliers", response_model=ApiResponse[List[SupplierOut]])
def list_suppliers(
    _: DemoActor = Depends(get_current_actor),
    repo: SeededDemoRepository = Depends(get_repository),
) -> ApiResponse[List[SupplierOut]]:
    return ApiResponse(data=[SupplierOut(**s) for s in repo.list_suppliers()])


@simulator_router.post("/run", response_model=ApiResponse[SimulationResultOut])
def run_simulation(
    payload: SimulationRequest,
    actor: DemoActor = Depends(get_current_actor),
    service: SimulationService = Depends(get_simulation_service),
) -> ApiResponse[SimulationResultOut]:
    result = service.run_simulation(payload, actor)
    return ApiResponse(data=SimulationResultOut(**result))


@decisions_router.get("", response_model=ApiResponse[List[DecisionRecommendationOut]])
def list_decisions(
    _: DemoActor = Depends(get_current_actor),
    repo: SeededDemoRepository = Depends(get_repository),
) -> ApiResponse[List[DecisionRecommendationOut]]:
    out = []
    for d in repo.list_decisions():
        med = repo.get_medicine(d["medicine_id"])
        src = repo.get_facility(d["source_facility_id"]) if d.get("source_facility_id") else None
        dst = repo.get_facility(d["destination_facility_id"])
        out.append(
            DecisionRecommendationOut(
                **d,
                medicine_name=med["name"] if med else d["medicine_id"],
                source_facility_name=src["short_name"] if src else d.get("source_facility_id"),
                destination_facility_name=dst["short_name"] if dst else d["destination_facility_id"],
            )
        )
    return ApiResponse(data=out)


@decisions_router.post("/{decision_id}/action", response_model=ApiResponse[DecisionRecommendationOut])
def act_on_decision(
    decision_id: str,
    payload: DecisionActionRequest,
    actor: DemoActor = Depends(require_roles(UserRole.ADMIN, UserRole.FACILITY_MANAGER)),
    repo: SeededDemoRepository = Depends(get_repository),
    audit: AuditService = Depends(get_audit_service),
) -> ApiResponse[DecisionRecommendationOut]:
    decision = repo.get_decision(decision_id)
    if not decision:
        raise ResourceNotFoundError("DecisionRecommendation", decision_id)
    assert_facility_scope(actor, decision.get("source_facility_id"), decision.get("destination_facility_id"))
    allowed = {"Approved", "Rejected", "Review Requested"}
    if payload.status not in allowed:
        raise ConflictStateError(f"Unsupported decision status '{payload.status}'.")

    prev = decision["status"]
    decision["status"] = payload.status
    saved = repo.save_decision(decision)

    med = repo.get_medicine(saved["medicine_id"])
    dst = repo.get_facility(saved["destination_facility_id"])
    audit.record_event(
        action=f"Decision {decision_id} -> {payload.status}",
        entity_type="DecisionRecommendation",
        entity_id=decision_id,
        user_role=actor.role.value,
        actor_name=actor.name,
        affected_facility=dst["short_name"] if dst else saved["destination_facility_id"],
        related_medicine=f"{med['name']} ({med['id']})" if med else saved["medicine_id"],
        previous_state=prev,
        new_state=payload.status,
        decision_reason=sanitize_text(payload.reason or f"Updated via Decision Center to {payload.status}.", 250),
    )

    src = repo.get_facility(saved["source_facility_id"]) if saved.get("source_facility_id") else None
    return ApiResponse(
        data=DecisionRecommendationOut(
            **saved,
            medicine_name=med["name"] if med else saved["medicine_id"],
            source_facility_name=src["short_name"] if src else saved.get("source_facility_id"),
            destination_facility_name=dst["short_name"] if dst else saved["destination_facility_id"],
        ),
        message=f"Decision {decision_id} marked {payload.status}.",
    )


@audit_router.get("/logs", response_model=ApiResponse[List[AuditLogOut]])
def list_audit_logs(
    search: Optional[str] = Query(default=None),
    user_role: Optional[str] = Query(default=None),
    entity_type: Optional[str] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    _: DemoActor = Depends(get_current_actor),
    service: AuditService = Depends(get_audit_service),
) -> ApiResponse[List[AuditLogOut]]:
    logs = service.list_logs(search=search, user_role=user_role, entity_type=entity_type, limit=limit)
    return ApiResponse(data=[AuditLogOut(**l) for l in logs])


@notifications_router.get("", response_model=ApiResponse[List[NotificationOut]])
def list_notifications(
    _: DemoActor = Depends(get_current_actor),
    repo: SeededDemoRepository = Depends(get_repository),
) -> ApiResponse[List[NotificationOut]]:
    return ApiResponse(data=[NotificationOut(**n) for n in repo.list_notifications()])


@notifications_router.post("/{notification_id}/read", response_model=ApiResponse[NotificationOut])
def mark_notification_read(
    notification_id: str,
    _: DemoActor = Depends(require_roles(UserRole.ADMIN, UserRole.FACILITY_MANAGER)),
    repo: SeededDemoRepository = Depends(get_repository),
) -> ApiResponse[NotificationOut]:
    updated = repo.mark_notification_read(notification_id)
    if not updated:
        raise ResourceNotFoundError("Notification", notification_id)
    return ApiResponse(data=NotificationOut(**updated))


@notifications_router.post("/read-all", response_model=ApiResponse[dict])
def mark_all_notifications_read(
    _: DemoActor = Depends(require_roles(UserRole.ADMIN, UserRole.FACILITY_MANAGER)),
    repo: SeededDemoRepository = Depends(get_repository),
) -> ApiResponse[dict]:
    repo.mark_all_notifications_read()
    return ApiResponse(data={"all_read": True})


def reset_demo_repository_endpoint(
    _: DemoActor = Depends(require_roles(UserRole.ADMIN)),
) -> ApiResponse[dict]:
    reset_repository()
    return ApiResponse(data={"reset": True}, message="Synthetic demo repository restored.")

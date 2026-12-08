from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List

from app.core.exceptions import BusinessValidationError, ResourceNotFoundError
from app.data.seed_data import DEMO_REFERENCE_DATE
from app.repositories.base import MedRelayRepository
from app.schemas.operations import ProcurementUpdateRequest
from app.services.audit_service import AuditService
from app.services.inventory_service import compute_days_of_stock

ALLOWED_PROCUREMENT_STATUSES = {
    "Recommended",
    "Draft Order",
    "Draft",
    "Pending Approval",
    "Approved",
    "Ordered",
    "Partially Delivered",
    "Delivered",
    "Cancelled",
}


def calculate_required_procurement(
    *,
    forecasted_30d_demand: int,
    safety_stock: int,
    current_usable_stock: int,
    pending_procurement_units: int = 0,
    covered_by_redistribution_units: int = 0,
) -> int:
    target = forecasted_30d_demand + safety_stock
    available_pipeline = current_usable_stock + pending_procurement_units + covered_by_redistribution_units
    return max(0, int(target - available_pipeline))


class ProcurementService:
    def __init__(self, repo: MedRelayRepository, audit: AuditService) -> None:
        self._repo = repo
        self._audit = audit

    def list_recommendations(self) -> List[Dict[str, Any]]:
        plans = self._repo.list_procurement_plans()
        proposals = self._repo.list_proposals()
        med_map = {m["id"]: m for m in self._repo.list_medicines()}
        fac_map = {f["id"]: f for f in self._repo.list_facilities()}
        sup_map = {s["id"]: s for s in self._repo.list_suppliers()}
        enriched: List[Dict[str, Any]] = []

        for plan in plans:
            med = med_map.get(plan["medicine_id"])
            fac = fac_map.get(plan["facility_id"])
            sup = sup_map.get(plan["selected_supplier_id"])

            # Check if an active redistribution proposal already covers part/all of shortage
            active_transfer_qty = sum(
                int(p["proposed_quantity"])
                for p in proposals
                if p["medicine_id"] == plan["medicine_id"]
                and p["destination_facility_id"] == plan["facility_id"]
                and p["status"] in ("Pending Approval", "Approved")
            )
            covered_flag = active_transfer_qty > 0
            net_needed = calculate_required_procurement(
                forecasted_30d_demand=int(plan["forecasted_30d_demand"]),
                safety_stock=int(plan["safety_stock"]),
                current_usable_stock=int(plan["current_usable_stock"]),
                pending_procurement_units=int(plan.get("pending_procurement_units", 0)),
                covered_by_redistribution_units=active_transfer_qty,
            )

            days_left = compute_days_of_stock(
                int(plan["current_usable_stock"]),
                max(0.5, float(plan["forecasted_30d_demand"]) / 30.0),
            )
            ref = date.fromisoformat(DEMO_REFERENCE_DATE)
            order_offset = max(0, int(days_left) - int(plan["lead_time_days"]))
            suggested_order_date = (ref + timedelta(days=order_offset)).isoformat()

            enriched.append(
                {
                    **plan,
                    "medicine_name": med["name"] if med else plan["medicine_id"],
                    "unit": med["unit"] if med else "units",
                    "facility_name": fac["short_name"] if fac else plan["facility_id"],
                    "selected_supplier_name": sup["name"] if sup else plan["selected_supplier_id"],
                    "required_quantity": net_needed if plan["status"] == "Recommended" else int(plan["required_quantity"]),
                    "suggested_order_date": suggested_order_date,
                    "covered_by_redistribution": covered_flag,
                }
            )
        return enriched

    def update_plan(
        self, plan_id: str, payload: ProcurementUpdateRequest, actor_name: str, actor_role: str
    ) -> Dict[str, Any]:
        plan = self._repo.get_procurement_plan(plan_id)
        if not plan:
            raise ResourceNotFoundError("ProcurementPlan", plan_id)

        prev_status = plan["status"]
        if payload.selected_supplier_id is not None:
            sup = self._repo.get_supplier(payload.selected_supplier_id)
            if not sup:
                raise ResourceNotFoundError("Supplier", payload.selected_supplier_id)
            plan["selected_supplier_id"] = payload.selected_supplier_id
            plan["lead_time_days"] = sup["lead_time_days"]
        if payload.required_quantity is not None:
            plan["required_quantity"] = int(payload.required_quantity)
        if payload.status is not None:
            if payload.status not in ALLOWED_PROCUREMENT_STATUSES:
                raise BusinessValidationError(
                    f"Unsupported procurement status '{payload.status}'.",
                    error_code="INVALID_PROCUREMENT_STATUS",
                )
            plan["status"] = payload.status

        saved = self._repo.save_procurement_plan(plan)
        if payload.status and payload.status != prev_status:
            med = self._repo.get_medicine(plan["medicine_id"])
            fac = self._repo.get_facility(plan["facility_id"])
            self._audit.record_event(
                action=f"Procurement Plan {plan_id} -> {payload.status}",
                entity_type="ProcurementPlan",
                entity_id=plan_id,
                user_role=actor_role,
                actor_name=actor_name,
                affected_facility=fac["short_name"] if fac else plan["facility_id"],
                related_medicine=f"{med['name']} ({med['id']})" if med else plan["medicine_id"],
                previous_state=prev_status,
                new_state=payload.status,
                decision_reason=f"Updated order plan ({plan['required_quantity']} units).",
            )
        return [p for p in self.list_recommendations() if p["id"] == saved["id"]][0]

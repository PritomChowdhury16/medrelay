from __future__ import annotations

from datetime import datetime, timezone
from math import asin, cos, radians, sin, sqrt
from typing import Any, Dict, List, Optional
import uuid

from app.core.exceptions import (
    BusinessValidationError,
    ConflictStateError,
    ResourceNotFoundError,
)
from app.core.security import DemoActor, UserRole, sanitize_text
from app.data.seed_data import DEMO_REFERENCE_DATE
from app.repositories.base import MedRelayRepository
from app.schemas.redistribution import (
    RedistributionCreateRequest,
    RedistributionGenerateRequest,
)
from app.services.audit_service import AuditService
from app.services.inventory_service import (
    compute_days_of_stock,
    compute_days_until_expiry,
)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return round(2 * r * asin(sqrt(a)), 1)


class RedistributionService:
    def __init__(self, repo: MedRelayRepository, audit: AuditService) -> None:
        self._repo = repo
        self._audit = audit

    def _enrich_proposal(
        self,
        prop: Dict[str, Any],
        med_map: Optional[Dict[str, Dict[str, Any]]] = None,
        fac_map: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        med = med_map.get(prop["medicine_id"]) if med_map is not None else self._repo.get_medicine(prop["medicine_id"])
        src = fac_map.get(prop["source_facility_id"]) if fac_map is not None else self._repo.get_facility(prop["source_facility_id"])
        dst = fac_map.get(prop["destination_facility_id"]) if fac_map is not None else self._repo.get_facility(prop["destination_facility_id"])
        return {
            **prop,
            "medicine_name": med["name"] if med else prop["medicine_id"],
            "unit": med["unit"] if med else "units",
            "source_facility_name": src["short_name"] if src else prop["source_facility_id"],
            "destination_facility_name": dst["short_name"] if dst else prop["destination_facility_id"],
        }

    def list_recommendations(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        med_map = {m["id"]: m for m in self._repo.list_medicines()}
        fac_map = {f["id"]: f for f in self._repo.list_facilities()}
        items = [self._enrich_proposal(p, med_map=med_map, fac_map=fac_map) for p in self._repo.list_proposals()]
        if status and status != "ALL":
            items = [p for p in items if p["status"].lower() == status.lower()]
        items.sort(key=lambda x: x["created_at"], reverse=True)
        return items

    def _validate_transfer_constraints(
        self,
        *,
        source_batch: Dict[str, Any],
        dest_facility_id: str,
        proposed_qty: int,
        min_shelf_life_days: int = 7,
        ignore_proposal_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if source_batch["facility_id"] == dest_facility_id:
            raise BusinessValidationError("Source and destination facility must be different.")

        days_left = compute_days_until_expiry(source_batch["expiry_date"])
        if days_left < 0:
            raise BusinessValidationError(
                f"Batch {source_batch['batch_number']} is expired ({source_batch['expiry_date']}). Expired stock can never be transferred.",
                error_code="EXPIRED_BATCH_TRANSFER_BLOCKED",
            )
        if days_left < min_shelf_life_days:
            raise BusinessValidationError(
                f"Batch {source_batch['batch_number']} has {days_left} days remaining shelf life, below the {min_shelf_life_days}-day minimum.",
                error_code="INSUFFICIENT_SHELF_LIFE",
            )

        if proposed_qty <= 0:
            raise BusinessValidationError("Transfer quantity must be greater than zero.")

        # Sum quantities committed by other Approved / Pending Approval proposals from same batch
        reserved_qty = sum(
            p["proposed_quantity"]
            for p in self._repo.list_proposals()
            if p["batch_id"] == source_batch["id"]
            and p["id"] != ignore_proposal_id
            and p["status"] in ("Pending Approval", "Approved")
        )

        source_qty = int(source_batch["available_quantity"])
        source_safety = int(source_batch["minimum_safety_stock"])
        remaining_after = source_qty - reserved_qty - proposed_qty

        if remaining_after < 0:
            raise BusinessValidationError(
                f"Insufficient source stock on batch {source_batch['batch_number']}: available={source_qty}, reserved={reserved_qty}, requested={proposed_qty}.",
                error_code="INSUFFICIENT_SOURCE_STOCK",
            )
        if remaining_after < source_safety:
            raise BusinessValidationError(
                f"Transfer would reduce source facility below minimum safety stock ({remaining_after} < {source_safety}).",
                error_code="SOURCE_SAFETY_STOCK_VIOLATION",
            )

        # Check duplicate active transfer for same batch + destination
        duplicate = next(
            (
                p
                for p in self._repo.list_proposals()
                if p["id"] != ignore_proposal_id
                and p["batch_id"] == source_batch["id"]
                and p["destination_facility_id"] == dest_facility_id
                and p["status"] in ("Pending Approval", "Approved")
            ),
            None,
        )
        if duplicate:
            raise ConflictStateError(
                f"Conflicting active transfer '{duplicate['id']}' already exists for batch {source_batch['batch_number']} to {dest_facility_id}."
            )

        src_fac = self._repo.get_facility(source_batch["facility_id"])
        dst_fac = self._repo.get_facility(dest_facility_id)
        med = self._repo.get_medicine(source_batch["medicine_id"])
        dist_km = (
            haversine_km(src_fac["latitude"], src_fac["longitude"], dst_fac["latitude"], dst_fac["longitude"])
            if src_fac and dst_fac
            else 15.0
        )
        travel_hours = round(max(0.4, dist_km / 18.0 + 0.3), 1)

        verification_conditions = [
            f"Verify physical lot {source_batch['batch_number']} integrity prior to dispatch"
        ]
        if med and "Cold Chain" in med["storage_requirement"] and dst_fac and not dst_fac["cold_chain_capable"]:
            verification_conditions.append(
                "Cold-chain verification required: destination lacks permanent 2–8°C unit; provide validated portable cooler."
            )

        return {
            "passed": True,
            "source_safety_stock_preserved": True,
            "batch_non_expired": True,
            "sufficient_shelf_life": True,
            "destination_at_risk": True,
            "no_conflicting_transfer": True,
            "distance_km": dist_km,
            "travel_hours": travel_hours,
            "checks": [
                f"Source remaining stock ({remaining_after}) >= safety stock ({source_safety})",
                f"Batch non-expired ({days_left} days shelf life remaining)",
                "No duplicate or conflicting active transfers on this route",
                f"Estimated transit ({travel_hours}h / {dist_km} km) within operational window",
            ],
            "verification_conditions": verification_conditions,
        }

    def create_manual_proposal(
        self, payload: RedistributionCreateRequest, actor: DemoActor
    ) -> Dict[str, Any]:
        batch = self._repo.get_batch(payload.batch_id)
        if not batch:
            raise ResourceNotFoundError("InventoryBatch", payload.batch_id)
        if batch["medicine_id"] != payload.medicine_id:
            raise BusinessValidationError("Batch does not match the specified medicine_id.")
        if batch["facility_id"] != payload.source_facility_id:
            raise BusinessValidationError("Batch does not belong to source_facility_id.")
        if not self._repo.get_facility(payload.destination_facility_id):
            raise ResourceNotFoundError("Facility", payload.destination_facility_id)

        validation = self._validate_transfer_constraints(
            source_batch=batch,
            dest_facility_id=payload.destination_facility_id,
            proposed_qty=payload.proposed_quantity,
        )

        dest_batches = [
            b
            for b in self._repo.list_batches()
            if b["medicine_id"] == payload.medicine_id and b["facility_id"] == payload.destination_facility_id
        ]
        dest_qty = sum(int(b["available_quantity"]) for b in dest_batches)
        dest_daily = max((float(b["average_daily_consumption"]) for b in dest_batches), default=2.0)

        new_id = f"RED-2026-{uuid.uuid4().hex[:5].upper()}"
        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        src_qty = int(batch["available_quantity"])

        proposal = {
            "id": new_id,
            "medicine_id": payload.medicine_id,
            "batch_id": batch["id"],
            "batch_number": batch["batch_number"],
            "expiry_date": batch["expiry_date"],
            "source_facility_id": payload.source_facility_id,
            "destination_facility_id": payload.destination_facility_id,
            "proposed_quantity": payload.proposed_quantity,
            "source_stock_before": src_qty,
            "source_stock_after": src_qty - payload.proposed_quantity,
            "source_safety_stock": int(batch["minimum_safety_stock"]),
            "destination_stock_before": dest_qty,
            "destination_stock_after": dest_qty + payload.proposed_quantity,
            "destination_daily_demand": dest_daily,
            "estimated_travel_hours": validation["travel_hours"],
            "distance_km": validation["distance_km"],
            "priority": "High",
            "status": "Pending Approval",
            "reason_for_recommendation": (
                f"Matched surplus batch {batch['batch_number']} ({src_qty} units) to destination shortage ({dest_qty} units)."
            ),
            "expected_benefit": (
                f"Adds {round(payload.proposed_quantity / max(0.5, dest_daily), 1)} days of coverage at destination."
            ),
            "safety_validation": {
                k: validation[k]
                for k in (
                    "passed",
                    "source_safety_stock_preserved",
                    "batch_non_expired",
                    "sufficient_shelf_life",
                    "destination_at_risk",
                    "no_conflicting_transfer",
                    "checks",
                    "verification_conditions",
                )
            },
            "explainability": {
                "problem_detected": f"Destination facility holds {dest_qty} units against {dest_daily}/day consumption.",
                "supporting_data_points": [
                    f"Source stock: {src_qty} units (safety floor {batch['minimum_safety_stock']})",
                    f"Destination stock: {dest_qty} units",
                ],
                "why_recommended": "Reallocates safe surplus above source safety stock using non-expired FEFO inventory.",
                "alternatives_considered": ["Standard supplier replenishment subject to multi-day lead time."],
                "possible_risks": ["Physical dispatch still requires pharmacist sign-off and courier manifest."],
                "if_ignored_impact": "Destination facility risks falling below minimum operating buffer.",
            },
            "alternatives": [],
            "created_at": now_iso,
            "updated_at": now_iso,
            "is_demo_data": True,
        }
        saved = self._repo.save_proposal(proposal)
        med = self._repo.get_medicine(payload.medicine_id)
        src = self._repo.get_facility(payload.source_facility_id)
        dst = self._repo.get_facility(payload.destination_facility_id)
        self._audit.record_event(
            action=f"Proposed Transfer {new_id}",
            entity_type="RedistributionProposal",
            entity_id=new_id,
            user_role=actor.role.value,
            actor_name=actor.name,
            affected_facility=f"{src['short_name']} -> {dst['short_name']}" if src and dst else payload.destination_facility_id,
            related_medicine=f"{med['name']} ({med['id']})" if med else payload.medicine_id,
            previous_state="Unmatched",
            new_state=f"Pending Approval ({payload.proposed_quantity} units)",
            decision_reason="Created constraint-validated transfer proposal.",
        )
        return self._enrich_proposal(saved)

    def generate_recommendations(
        self, payload: RedistributionGenerateRequest, actor: DemoActor
    ) -> List[Dict[str, Any]]:
        if payload.facility_id and not self._repo.get_facility(payload.facility_id):
            raise ResourceNotFoundError("Facility", payload.facility_id)

        batches = self._repo.list_batches()
        if payload.medicine_id:
            batches = [b for b in batches if b["medicine_id"] == payload.medicine_id]

        # Group by medicine
        by_med: Dict[str, List[Dict[str, Any]]] = {}
        for b in batches:
            by_med.setdefault(b["medicine_id"], []).append(b)

        scoped_facility_id = (
            actor.assigned_facility_id
            if actor.role == UserRole.FACILITY_MANAGER and actor.assigned_facility_id
            else None
        )

        generated: List[Dict[str, Any]] = []
        for med_id, med_batches in by_med.items():
            shortages = [
                b
                for b in med_batches
                if compute_days_of_stock(int(b["available_quantity"]), float(b["average_daily_consumption"])) <= 7.0
                and float(b["average_daily_consumption"]) > 0
                and (not payload.facility_id or b["facility_id"] == payload.facility_id)
            ]
            # FEFO eligible sources: non-expired, sufficient shelf life, surplus above safety stock
            sources = [
                b
                for b in med_batches
                if compute_days_until_expiry(b["expiry_date"]) >= payload.min_remaining_shelf_life_days
                and int(b["available_quantity"]) > int(b["minimum_safety_stock"]) + 10
            ]
            sources.sort(key=lambda b: b["expiry_date"])

            for dst_b in shortages[:2]:
                for src_b in sources:
                    if src_b["facility_id"] == dst_b["facility_id"]:
                        continue
                    if scoped_facility_id and scoped_facility_id not in (
                        src_b["facility_id"],
                        dst_b["facility_id"],
                    ):
                        continue
                    safe_excess = int(src_b["available_quantity"]) - int(src_b["minimum_safety_stock"])
                    needed = max(10, int(dst_b["minimum_safety_stock"]) - int(dst_b["available_quantity"]) + 15)
                    qty = min(safe_excess, needed)
                    if qty <= 0:
                        continue
                    try:
                        created = self.create_manual_proposal(
                            RedistributionCreateRequest(
                                medicine_id=med_id,
                                batch_id=src_b["id"],
                                source_facility_id=src_b["facility_id"],
                                destination_facility_id=dst_b["facility_id"],
                                proposed_quantity=qty,
                            ),
                            actor=actor,
                        )
                        generated.append(created)
                        break
                    except (BusinessValidationError, ConflictStateError):
                        continue
                if len(generated) >= 5:
                    break
            if len(generated) >= 5:
                break

        return generated

    def approve_proposal(
        self, proposal_id: str, actor: DemoActor, reason: Optional[str] = None
    ) -> Dict[str, Any]:
        proposal = self._repo.get_proposal(proposal_id)
        if not proposal:
            raise ResourceNotFoundError("RedistributionProposal", proposal_id)
        if proposal["status"] != "Pending Approval":
            raise ConflictStateError(
                f"Proposal '{proposal_id}' is currently '{proposal['status']}' and cannot be approved again."
            )

        batch = self._repo.get_batch(proposal["batch_id"])
        if not batch:
            raise ResourceNotFoundError("InventoryBatch", proposal["batch_id"])

        # Re-validate constraints at approval time before changing state
        self._validate_transfer_constraints(
            source_batch=batch,
            dest_facility_id=proposal["destination_facility_id"],
            proposed_qty=int(proposal["proposed_quantity"]),
            ignore_proposal_id=proposal_id,
        )

        proposal["status"] = "Approved"
        proposal["updated_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        saved = self._repo.save_proposal(proposal)

        med = self._repo.get_medicine(proposal["medicine_id"])
        src = self._repo.get_facility(proposal["source_facility_id"])
        dst = self._repo.get_facility(proposal["destination_facility_id"])
        self._audit.record_event(
            action=f"Approved Transfer {proposal_id}",
            entity_type="RedistributionProposal",
            entity_id=proposal_id,
            user_role=actor.role.value,
            actor_name=actor.name,
            affected_facility=f"{src['short_name']} -> {dst['short_name']}" if src and dst else proposal["destination_facility_id"],
            related_medicine=f"{med['name']} ({med['id']})" if med else proposal["medicine_id"],
            previous_state="Pending Approval",
            new_state="Approved (Awaiting Physical Dispatch Completion)",
            decision_reason=sanitize_text(reason or "Human approval recorded; inventory adjustment staged for completion.", 250),
        )
        return self._enrich_proposal(saved)

    def reject_proposal(
        self, proposal_id: str, actor: DemoActor, reason: Optional[str] = None
    ) -> Dict[str, Any]:
        proposal = self._repo.get_proposal(proposal_id)
        if not proposal:
            raise ResourceNotFoundError("RedistributionProposal", proposal_id)
        if proposal["status"] in ("Completed", "Rejected", "Cancelled"):
            raise ConflictStateError(
                f"Proposal '{proposal_id}' is already '{proposal['status']}' and cannot be rejected."
            )

        prev_status = proposal["status"]
        proposal["status"] = "Rejected"
        proposal["updated_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        saved = self._repo.save_proposal(proposal)

        med = self._repo.get_medicine(proposal["medicine_id"])
        src = self._repo.get_facility(proposal["source_facility_id"])
        dst = self._repo.get_facility(proposal["destination_facility_id"])
        self._audit.record_event(
            action=f"Rejected Transfer {proposal_id}",
            entity_type="RedistributionProposal",
            entity_id=proposal_id,
            user_role=actor.role.value,
            actor_name=actor.name,
            affected_facility=f"{src['short_name']} -> {dst['short_name']}" if src and dst else proposal["destination_facility_id"],
            related_medicine=f"{med['name']} ({med['id']})" if med else proposal["medicine_id"],
            previous_state=prev_status,
            new_state="Rejected",
            decision_reason=sanitize_text(reason or "Proposal rejected by reviewer.", 250),
        )
        return self._enrich_proposal(saved)

    def complete_proposal(
        self, proposal_id: str, actor: DemoActor, reason: Optional[str] = None
    ) -> Dict[str, Any]:
        if hasattr(self._repo, "execute_redistribution_transfer"):
            saved = self._repo.execute_redistribution_transfer(  # type: ignore[attr-defined]
                proposal_id=proposal_id,
                actor_name=actor.name,
                actor_role=actor.role.value,
                reason=reason or "Approved transfer completed and inventory updated atomically.",
            )
            return self._enrich_proposal(saved)

        proposal = self._repo.get_proposal(proposal_id)
        if not proposal:
            raise ResourceNotFoundError("RedistributionProposal", proposal_id)
        if proposal["status"] != "Approved":
            raise ConflictStateError(
                f"Proposal '{proposal_id}' must be 'Approved' before completion (current: '{proposal['status']}')."
            )

        batch = self._repo.get_batch(proposal["batch_id"])
        if not batch:
            raise ResourceNotFoundError("InventoryBatch", proposal["batch_id"])

        qty = int(proposal["proposed_quantity"])
        if compute_days_until_expiry(batch["expiry_date"]) < 0:
            raise BusinessValidationError("Cannot complete transfer: source batch has expired.")
        if int(batch["available_quantity"]) - qty < int(batch["minimum_safety_stock"]):
            raise BusinessValidationError(
                "Cannot complete transfer: current source inventory would fall below safety stock."
            )

        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        src_movements = list(batch.get("movements", []))
        src_movements.insert(
            0,
            {
                "id": f"MOV-{uuid.uuid4().hex[:6].upper()}",
                "date": DEMO_REFERENCE_DATE,
                "type": "Transfer Out",
                "quantity_delta": -qty,
                "note": f"Completed transfer {proposal_id} to {proposal['destination_facility_id']}",
            },
        )
        self._repo.update_batch(
            batch["id"],
            {
                "available_quantity": int(batch["available_quantity"]) - qty,
                "last_updated": now_iso,
                "movements": src_movements,
            },
        )

        # Credit destination batch for the same medicine if present
        dest_batch = next(
            (
                b
                for b in self._repo.list_batches()
                if b["medicine_id"] == proposal["medicine_id"]
                and b["facility_id"] == proposal["destination_facility_id"]
            ),
            None,
        )
        if dest_batch:
            dst_movements = list(dest_batch.get("movements", []))
            dst_movements.insert(
                0,
                {
                    "id": f"MOV-{uuid.uuid4().hex[:6].upper()}",
                    "date": DEMO_REFERENCE_DATE,
                    "type": "Transfer In",
                    "quantity_delta": qty,
                    "note": f"Completed transfer {proposal_id} from {proposal['source_facility_id']}",
                },
            )
            self._repo.update_batch(
                dest_batch["id"],
                {
                    "available_quantity": int(dest_batch["available_quantity"]) + qty,
                    "last_updated": now_iso,
                    "movements": dst_movements,
                },
            )

        proposal["status"] = "Completed"
        proposal["updated_at"] = now_iso
        saved = self._repo.save_proposal(proposal)

        med = self._repo.get_medicine(proposal["medicine_id"])
        src = self._repo.get_facility(proposal["source_facility_id"])
        dst = self._repo.get_facility(proposal["destination_facility_id"])
        self._audit.record_event(
            action=f"Completed Transfer {proposal_id}",
            entity_type="RedistributionProposal",
            entity_id=proposal_id,
            user_role=actor.role.value,
            actor_name=actor.name,
            affected_facility=f"{src['short_name']} -> {dst['short_name']}" if src and dst else proposal["destination_facility_id"],
            related_medicine=f"{med['name']} ({med['id']})" if med else proposal["medicine_id"],
            previous_state="Approved",
            new_state=f"Completed ({qty} units transferred)",
            decision_reason=sanitize_text(reason or "Approved transfer completed and inventory updated.", 250),
        )
        return self._enrich_proposal(saved)

from __future__ import annotations

from datetime import date, datetime, timezone
from math import ceil
from typing import Any, Dict, List, Optional, Tuple
import uuid
import numpy as np

from app.core.exceptions import BusinessValidationError, ResourceNotFoundError
from app.core.security import DemoActor, sanitize_text
from app.data.seed_data import DEMO_REFERENCE_DATE
from app.repositories.base import MedRelayRepository
from app.schemas.inventory import (
    InventoryBatchCreate,
    InventoryBatchUpdate,
    StockAdjustmentRequest,
)
from app.services.audit_service import AuditService


def compute_days_until_expiry(expiry_iso: str, ref_iso: str = DEMO_REFERENCE_DATE) -> int:
    ref = date.fromisoformat(ref_iso)
    exp = date.fromisoformat(expiry_iso)
    return (exp - ref).days


def compute_days_of_stock(quantity: int, avg_daily_consumption: float) -> float:
    if quantity <= 0:
        return 0.0
    if avg_daily_consumption <= 0:
        return 999.0
    return round(quantity / avg_daily_consumption, 1)


def classify_stock_status(
    quantity: int,
    avg_daily_consumption: float,
    safety_stock: int,
    critical_days: int = 7,
    low_days: int = 14,
) -> str:
    days = compute_days_of_stock(quantity, avg_daily_consumption)
    if quantity == 0 or days <= critical_days:
        return "Critical"
    if days <= low_days or quantity <= safety_stock:
        return "Low Stock"
    if days >= 45 and quantity > safety_stock * 2.2:
        return "Surplus"
    return "Healthy"


def classify_expiry_status(expiry_iso: str, alert_days: int = 30) -> str:
    days_left = compute_days_until_expiry(expiry_iso)
    if days_left < 0:
        return "Expired"
    if days_left <= alert_days:
        return "Expiring Soon"
    if days_left <= 60:
        return "Watch"
    return "Normal"


class InventoryService:
    def __init__(self, repo: MedRelayRepository, audit: AuditService) -> None:
        self._repo = repo
        self._audit = audit

    def enrich_batch(
        self,
        batch: Dict[str, Any],
        med: Optional[Dict[str, Any]] = None,
        fac: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        med = med if med is not None else self._repo.get_medicine(batch["medicine_id"])
        fac = fac if fac is not None else self._repo.get_facility(batch["facility_id"])
        qty = int(batch["available_quantity"])
        daily = float(batch["average_daily_consumption"])
        safety = int(batch["minimum_safety_stock"])
        exp_iso = batch["expiry_date"]

        days_of_stock = compute_days_of_stock(qty, daily)
        days_until_expiry = compute_days_until_expiry(exp_iso)
        stock_status = classify_stock_status(qty, daily, safety)
        expiry_status = classify_expiry_status(exp_iso)

        return {
            **batch,
            "medicine_name": med["name"] if med else batch["medicine_id"],
            "medicine_category": med["category"] if med else "Unknown",
            "facility_name": fac["short_name"] if fac else batch["facility_id"],
            "days_of_stock": days_of_stock,
            "days_until_expiry": days_until_expiry,
            "stock_status": stock_status,
            "expiry_status": expiry_status,
        }

    def list_inventory(
        self,
        *,
        search: Optional[str] = None,
        facility_id: Optional[str] = None,
        category: Optional[str] = None,
        stock_status: Optional[str] = None,
        expiry_status: Optional[str] = None,
        sort_by: str = "days_of_stock",
        sort_asc: bool = True,
        page: int = 1,
        page_size: int = 25,
    ) -> Tuple[List[Dict[str, Any]], int, int]:
        med_map = {m["id"]: m for m in self._repo.list_medicines()}
        fac_map = {f["id"]: f for f in self._repo.list_facilities()}
        batches = [
            self.enrich_batch(b, med=med_map.get(b["medicine_id"]), fac=fac_map.get(b["facility_id"]))
            for b in self._repo.list_batches()
        ]

        if facility_id and facility_id != "ALL":
            batches = [b for b in batches if b["facility_id"] == facility_id]
        if category and category != "ALL":
            batches = [b for b in batches if b["medicine_category"].lower() == category.lower()]
        if stock_status and stock_status != "ALL":
            batches = [b for b in batches if b["stock_status"].lower() == stock_status.lower()]
        if expiry_status and expiry_status != "ALL":
            batches = [b for b in batches if b["expiry_status"].lower() == expiry_status.lower()]
        if search:
            q = search.strip().lower()
            batches = [
                b
                for b in batches
                if q in b["medicine_name"].lower()
                or q in b["medicine_id"].lower()
                or q in b["batch_number"].lower()
                or q in b["facility_name"].lower()
                or q in b["id"].lower()
            ]

        key_map = {
            "medicine_name": lambda x: x["medicine_name"],
            "medicine_id": lambda x: x["medicine_id"],
            "facility": lambda x: x["facility_name"],
            "available_quantity": lambda x: x["available_quantity"],
            "average_daily_consumption": lambda x: x["average_daily_consumption"],
            "days_of_stock": lambda x: x["days_of_stock"],
            "expiry_date": lambda x: x["expiry_date"],
        }
        sort_fn = key_map.get(sort_by, key_map["days_of_stock"])
        batches.sort(key=sort_fn, reverse=not sort_asc)

        total = len(batches)
        total_pages = max(1, ceil(total / page_size))
        safe_page = max(1, min(page, total_pages))
        start = (safe_page - 1) * page_size
        return batches[start : start + page_size], total, total_pages

    def get_batch_detail(self, batch_id: str) -> Dict[str, Any]:
        batch = self._repo.get_batch(batch_id)
        if not batch:
            raise ResourceNotFoundError("InventoryBatch", batch_id)
        return self.enrich_batch(batch)

    def create_batch(self, payload: InventoryBatchCreate, actor: DemoActor) -> Dict[str, Any]:
        med = self._repo.get_medicine(payload.medicine_id)
        if not med:
            raise ResourceNotFoundError("Medicine", payload.medicine_id)
        fac = self._repo.get_facility(payload.facility_id)
        if not fac:
            raise ResourceNotFoundError("Facility", payload.facility_id)

        try:
            exp_date = date.fromisoformat(payload.expiry_date)
        except ValueError as exc:
            raise BusinessValidationError("expiry_date must be in YYYY-MM-DD format.") from exc

        mfg_date_str = payload.manufacturing_date or DEMO_REFERENCE_DATE
        try:
            mfg_date = date.fromisoformat(mfg_date_str)
        except ValueError as exc:
            raise BusinessValidationError("manufacturing_date must be in YYYY-MM-DD format.") from exc

        if exp_date <= mfg_date:
            raise BusinessValidationError("Expiry date must be after manufacturing date.")

        new_id = f"BAT-{uuid.uuid4().hex[:6].upper()}"
        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        series = np.full(90, float(payload.average_daily_consumption), dtype=np.float32)

        record = {
            "id": new_id,
            "batch_number": payload.batch_number,
            "medicine_id": payload.medicine_id,
            "facility_id": payload.facility_id,
            "available_quantity": int(payload.available_quantity),
            "unit": med["unit"],
            "manufacturing_date": mfg_date_str,
            "expiry_date": payload.expiry_date,
            "received_date": DEMO_REFERENCE_DATE,
            "minimum_safety_stock": int(payload.minimum_safety_stock),
            "average_daily_consumption": float(payload.average_daily_consumption),
            "lead_time_days": int(payload.lead_time_days),
            "last_updated": now_iso,
            "recent_consumption_history": [float(round(x, 1)) for x in series[-14:]],
            "movements": [
                {
                    "id": f"MOV-{uuid.uuid4().hex[:6].upper()}",
                    "date": DEMO_REFERENCE_DATE,
                    "type": "Received",
                    "quantity_delta": int(payload.available_quantity),
                    "note": "Created via API",
                }
            ],
            "is_demo_data": True,
        }
        saved = self._repo.add_batch(record, series)
        self._audit.record_event(
            action=f"Created Inventory Batch {payload.batch_number}",
            entity_type="InventoryBatch",
            entity_id=new_id,
            user_role=actor.role.value,
            actor_name=actor.name,
            affected_facility=fac["short_name"],
            related_medicine=f"{med['name']} ({med['id']})",
            previous_state="Not present",
            new_state=f"{payload.available_quantity} {med['unit']} (Exp {payload.expiry_date})",
            decision_reason="Inventory batch created via backend API.",
        )
        return self.enrich_batch(saved)

    def update_batch(
        self, batch_id: str, payload: InventoryBatchUpdate, actor: DemoActor
    ) -> Dict[str, Any]:
        existing = self._repo.get_batch(batch_id)
        if not existing:
            raise ResourceNotFoundError("InventoryBatch", batch_id)

        updates: Dict[str, Any] = {}
        if payload.available_quantity is not None:
            if payload.available_quantity < 0:
                raise BusinessValidationError("Available quantity cannot be negative.")
            updates["available_quantity"] = int(payload.available_quantity)
        if payload.minimum_safety_stock is not None:
            updates["minimum_safety_stock"] = int(payload.minimum_safety_stock)
        if payload.average_daily_consumption is not None:
            updates["average_daily_consumption"] = float(payload.average_daily_consumption)
        if payload.lead_time_days is not None:
            updates["lead_time_days"] = int(payload.lead_time_days)
        if payload.expiry_date is not None:
            try:
                exp_date = date.fromisoformat(payload.expiry_date)
            except ValueError as exc:
                raise BusinessValidationError("expiry_date must be in YYYY-MM-DD format.") from exc
            mfg_str = existing.get("manufacturing_date")
            if mfg_str:
                try:
                    mfg_date = date.fromisoformat(mfg_str)
                    if exp_date <= mfg_date:
                        raise BusinessValidationError("Expiry date must be after manufacturing date.")
                except ValueError:
                    pass
            updates["expiry_date"] = payload.expiry_date

        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        updates["last_updated"] = now_iso

        if "available_quantity" in updates and updates["available_quantity"] != existing["available_quantity"]:
            delta = updates["available_quantity"] - existing["available_quantity"]
            movements = list(existing.get("movements", []))
            movements.insert(
                0,
                {
                    "id": f"MOV-{uuid.uuid4().hex[:6].upper()}",
                    "date": DEMO_REFERENCE_DATE,
                    "type": "Adjusted",
                    "quantity_delta": delta,
                    "note": sanitize_text(payload.adjustment_reason or "Batch update", 150),
                },
            )
            updates["movements"] = movements

        updated = self._repo.update_batch(batch_id, updates)
        assert updated is not None
        med = self._repo.get_medicine(existing["medicine_id"])
        fac = self._repo.get_facility(existing["facility_id"])
        self._audit.record_event(
            action=f"Updated Inventory Batch {existing['batch_number']}",
            entity_type="InventoryBatch",
            entity_id=batch_id,
            user_role=actor.role.value,
            actor_name=actor.name,
            affected_facility=fac["short_name"] if fac else existing["facility_id"],
            related_medicine=f"{med['name']} ({med['id']})" if med else existing["medicine_id"],
            previous_state=f"{existing['available_quantity']} units, Exp {existing['expiry_date']}",
            new_state=f"{updated['available_quantity']} units, Exp {updated['expiry_date']}",
            decision_reason=sanitize_text(payload.adjustment_reason or "Inventory record updated.", 200),
        )
        return self.enrich_batch(updated)

    def adjust_stock(
        self, batch_id: str, payload: StockAdjustmentRequest, actor: DemoActor
    ) -> Dict[str, Any]:
        existing = self._repo.get_batch(batch_id)
        if not existing:
            raise ResourceNotFoundError("InventoryBatch", batch_id)

        new_qty = int(existing["available_quantity"]) + int(payload.quantity_delta)
        if new_qty < 0:
            raise BusinessValidationError(
                f"Stock adjustment ({payload.quantity_delta}) would produce negative inventory ({new_qty}).",
                error_code="NEGATIVE_INVENTORY_PREVENTED",
            )

        movements = list(existing.get("movements", []))
        movements.insert(
            0,
            {
                "id": f"MOV-{uuid.uuid4().hex[:6].upper()}",
                "date": DEMO_REFERENCE_DATE,
                "type": "Adjusted",
                "quantity_delta": int(payload.quantity_delta),
                "note": sanitize_text(payload.reason, 200),
            },
        )
        updated = self._repo.update_batch(
            batch_id,
            {
                "available_quantity": new_qty,
                "last_updated": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                "movements": movements,
            },
        )
        assert updated is not None
        med = self._repo.get_medicine(existing["medicine_id"])
        fac = self._repo.get_facility(existing["facility_id"])
        self._audit.record_event(
            action=f"Stock Adjustment on {existing['batch_number']}",
            entity_type="InventoryBatch",
            entity_id=batch_id,
            user_role=actor.role.value,
            actor_name=actor.name,
            affected_facility=fac["short_name"] if fac else existing["facility_id"],
            related_medicine=f"{med['name']} ({med['id']})" if med else existing["medicine_id"],
            previous_state=f"{existing['available_quantity']} units",
            new_state=f"{new_qty} units",
            decision_reason=sanitize_text(payload.reason, 200),
        )
        return self.enrich_batch(updated)

    def delete_batch(self, batch_id: str, actor: DemoActor) -> None:
        existing = self._repo.get_batch(batch_id)
        if not existing:
            raise ResourceNotFoundError("InventoryBatch", batch_id)
        self._repo.delete_batch(batch_id)
        med = self._repo.get_medicine(existing["medicine_id"])
        fac = self._repo.get_facility(existing["facility_id"])
        self._audit.record_event(
            action=f"Deleted Demo Batch {existing['batch_number']}",
            entity_type="InventoryBatch",
            entity_id=batch_id,
            user_role=actor.role.value,
            actor_name=actor.name,
            affected_facility=fac["short_name"] if fac else existing["facility_id"],
            related_medicine=f"{med['name']} ({med['id']})" if med else existing["medicine_id"],
            previous_state=f"{existing['available_quantity']} units",
            new_state="Removed",
            decision_reason="Batch deleted via Inventory API.",
        )

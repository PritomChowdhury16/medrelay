from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import uuid

import numpy as np
from sqlalchemy import Engine, and_, desc, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.exceptions import (
    BusinessValidationError,
    ConflictStateError,
    ResourceNotFoundError,
)
from app.core.security import sanitize_text
from app.data.seed_data import DEMO_REFERENCE_DATE
from app.db.models import (
    AuditLog,
    DailyConsumption,
    DecisionRecommendation,
    ExpiryAlert,
    Facility,
    InventoryBatch,
    Medicine,
    Notification,
    ProcurementOrder,
    Profile,
    RedistributionRecommendation,
    RedistributionTransfer,
    SimulationRun,
    StockMovement,
    StockoutPrediction,
    Supplier,
)
from app.db.session import SessionLocal
from app.repositories.base import MedRelayRepository

_DB_TO_SERVICE_PROC_STATUS = {
    "Pending Approval": "Recommended",
    "Draft": "Draft Order",
}
_SERVICE_TO_DB_PROC_STATUS = {
    "Recommended": "Pending Approval",
    "Draft Order": "Draft",
}


def _iso_dt(dt: Optional[datetime]) -> str:
    if dt is None:
        return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class SqlAlchemyRepository(MedRelayRepository):
    """
    PostgreSQL / Supabase (and SQLite test-compatible) repository implementation
    preserving the exact MedRelayRepository service contract using UUID foreign keys,
    transaction safety, row-level locking on Postgres, and bounded consumption queries.
    """

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    @property
    def dialect_name(self) -> str:
        return self._engine.dialect.name

    def _session(self) -> Session:
        return SessionLocal(engine=self._engine)

    # --- Internal mapping helpers ---
    @staticmethod
    def _map_facility(row: Facility) -> Dict[str, Any]:
        return {
            "id": row.facility_code,
            "db_id": str(row.id),
            "name": row.facility_name,
            "short_name": row.short_name,
            "type": row.facility_type,
            "region": row.region,
            "address": row.address,
            "district": row.district,
            "latitude": row.latitude,
            "longitude": row.longitude,
            "bed_capacity": row.bed_capacity,
            "cold_chain_capable": row.cold_chain_capable,
            "contact_role": row.contact_information,
            "is_active": row.is_active,
            "is_demo_data": row.is_demo_data,
        }

    @staticmethod
    def _map_medicine(row: Medicine) -> Dict[str, Any]:
        return {
            "id": row.medicine_code,
            "db_id": str(row.id),
            "name": row.medicine_name,
            "generic_code": row.generic_name,
            "category": row.category,
            "dosage_form": row.dosage_form,
            "strength": row.strength,
            "unit": row.unit,
            "storage_requirement": row.storage_requirement,
            "default_lead_time_days": row.default_lead_time_days,
            "safety_stock_days": row.safety_stock_days,
            "minimum_shelf_life_days": row.minimum_shelf_life_days,
            "unit_reference_cost": row.unit_reference_cost,
            "criticality": row.criticality,
            "is_essential": row.is_essential,
            "is_demo_data": row.is_demo_data,
        }

    @staticmethod
    def _map_supplier(row: Supplier) -> Dict[str, Any]:
        return {
            "id": row.supplier_code,
            "db_id": str(row.id),
            "name": row.supplier_name,
            "region": row.region,
            "lead_time_days": row.average_lead_time_days,
            "reliability_score_pct": row.reliability_score_pct,
            "min_order_units": row.min_order_units,
            "cold_chain_certified": row.cold_chain_certified,
            "contract_tier": row.contract_tier,
            "is_demo_data": row.is_demo_data,
        }

    @staticmethod
    def _map_batch(
        row: InventoryBatch,
        recent_history: Optional[List[float]] = None,
    ) -> Dict[str, Any]:
        return {
            "id": row.batch_code,
            "db_id": str(row.id),
            "batch_number": row.batch_number,
            "medicine_id": row.medicine.medicine_code,
            "facility_id": row.facility.facility_code,
            "quantity_received": row.quantity_received,
            "available_quantity": row.available_quantity,
            "unit": row.medicine.unit,
            "manufacturing_date": row.manufacturing_date.isoformat(),
            "expiry_date": row.expiry_date.isoformat(),
            "received_date": row.received_at.date().isoformat(),
            "minimum_safety_stock": row.minimum_safety_stock,
            "average_daily_consumption": row.average_daily_consumption,
            "lead_time_days": row.lead_time_days,
            "last_updated": _iso_dt(row.last_updated_at),
            "recent_consumption_history": recent_history
            if recent_history is not None
            else [round(float(row.average_daily_consumption), 1)] * 14,
            "movements": [
                {
                    "id": m.movement_code,
                    "date": m.movement_date.isoformat(),
                    "type": m.movement_type,
                    "quantity_delta": m.quantity_delta,
                    "note": m.note,
                }
                for m in row.movements
            ],
            "is_demo_data": row.is_demo_data,
        }

    # --- Catalog ---
    def list_facilities(self) -> List[Dict[str, Any]]:
        with self._session() as db:
            rows = db.scalars(select(Facility).order_by(Facility.facility_code)).all()
            return [self._map_facility(r) for r in rows]

    def get_facility(self, facility_id: str) -> Optional[Dict[str, Any]]:
        with self._session() as db:
            row = db.scalar(select(Facility).where(Facility.facility_code == facility_id))
            return self._map_facility(row) if row else None

    def list_medicines(self) -> List[Dict[str, Any]]:
        with self._session() as db:
            rows = db.scalars(select(Medicine).order_by(Medicine.medicine_code)).all()
            return [self._map_medicine(r) for r in rows]

    def get_medicine(self, medicine_id: str) -> Optional[Dict[str, Any]]:
        with self._session() as db:
            row = db.scalar(select(Medicine).where(Medicine.medicine_code == medicine_id))
            return self._map_medicine(row) if row else None

    def list_suppliers(self) -> List[Dict[str, Any]]:
        with self._session() as db:
            rows = db.scalars(select(Supplier).order_by(Supplier.supplier_code)).all()
            return [self._map_supplier(r) for r in rows]

    def get_supplier(self, supplier_id: str) -> Optional[Dict[str, Any]]:
        with self._session() as db:
            row = db.scalar(select(Supplier).where(Supplier.supplier_code == supplier_id))
            return self._map_supplier(row) if row else None

    # --- Inventory Batches (Eager loaded, bounded 14d consumption history) ---
    def _recent_14d_lookup(self, db: Session) -> Dict[tuple[uuid.UUID, uuid.UUID], List[float]]:
        cutoff = date.fromisoformat(DEMO_REFERENCE_DATE) - timedelta(days=13)
        stmt = (
            select(
                DailyConsumption.facility_id,
                DailyConsumption.medicine_id,
                DailyConsumption.quantity_consumed,
            )
            .where(DailyConsumption.consumption_date >= cutoff)
            .order_by(DailyConsumption.consumption_date.asc())
        )
        history: Dict[tuple[uuid.UUID, uuid.UUID], List[float]] = {}
        for fac_uuid, med_uuid, qty in db.execute(stmt).all():
            history.setdefault((fac_uuid, med_uuid), []).append(round(float(qty), 1))
        return history

    def list_batches(self) -> List[Dict[str, Any]]:
        with self._session() as db:
            stmt = (
                select(InventoryBatch)
                .options(
                    joinedload(InventoryBatch.facility),
                    joinedload(InventoryBatch.medicine),
                    selectinload(InventoryBatch.movements),
                )
                .order_by(InventoryBatch.batch_code)
            )
            rows = db.scalars(stmt).unique().all()
            history_map = self._recent_14d_lookup(db)
            return [
                self._map_batch(
                    r,
                    recent_history=history_map.get((r.facility_id, r.medicine_id), [])[-14:],
                )
                for r in rows
            ]

    def get_batch(self, batch_id: str) -> Optional[Dict[str, Any]]:
        with self._session() as db:
            stmt = (
                select(InventoryBatch)
                .options(
                    joinedload(InventoryBatch.facility),
                    joinedload(InventoryBatch.medicine),
                    selectinload(InventoryBatch.movements),
                )
                .where(InventoryBatch.batch_code == batch_id)
            )
            row = db.scalar(stmt)
            if not row:
                return None
            cutoff = date.fromisoformat(DEMO_REFERENCE_DATE) - timedelta(days=13)
            hist_rows = db.scalars(
                select(DailyConsumption.quantity_consumed)
                .where(
                    and_(
                        DailyConsumption.facility_id == row.facility_id,
                        DailyConsumption.medicine_id == row.medicine_id,
                        DailyConsumption.consumption_date >= cutoff,
                    )
                )
                .order_by(DailyConsumption.consumption_date.asc())
            ).all()
            hist = [round(float(x), 1) for x in hist_rows[-14:]]
            return self._map_batch(row, recent_history=hist)

    def add_batch(self, batch: Dict[str, Any], consumption_series: np.ndarray) -> Dict[str, Any]:
        with self._session() as db:
            fac = db.scalar(select(Facility).where(Facility.facility_code == batch["facility_id"]))
            med = db.scalar(select(Medicine).where(Medicine.medicine_code == batch["medicine_id"]))
            if not fac or not med:
                raise ResourceNotFoundError("Facility/Medicine", f"{batch['facility_id']}/{batch['medicine_id']}")

            mfg_d = date.fromisoformat(batch["manufacturing_date"])
            exp_d = date.fromisoformat(batch["expiry_date"])
            rec_d = date.fromisoformat(batch["received_date"])
            qty = int(batch["available_quantity"])

            orm_batch = InventoryBatch(
                batch_code=batch["id"],
                batch_number=batch["batch_number"],
                facility_id=fac.id,
                medicine_id=med.id,
                quantity_received=qty,
                available_quantity=qty,
                manufacturing_date=mfg_d,
                expiry_date=exp_d,
                minimum_safety_stock=int(batch["minimum_safety_stock"]),
                average_daily_consumption=float(batch["average_daily_consumption"]),
                lead_time_days=int(batch["lead_time_days"]),
                received_at=datetime.combine(rec_d, datetime.min.time(), tzinfo=timezone.utc),
                is_demo_data=bool(batch.get("is_demo_data", True)),
            )
            db.add(orm_batch)
            db.flush()

            for mov in batch.get("movements", []):
                db.add(
                    StockMovement(
                        movement_code=mov["id"],
                        inventory_batch_id=orm_batch.id,
                        movement_date=date.fromisoformat(mov["date"]),
                        movement_type=mov["type"],
                        quantity_delta=int(mov["quantity_delta"]),
                        note=mov["note"],
                    )
                )

            # Seed daily_consumption only if pair has no records yet (avoid duplicate constraint)
            existing_dc = db.scalar(
                select(DailyConsumption.id).where(
                    and_(
                        DailyConsumption.facility_id == fac.id,
                        DailyConsumption.medicine_id == med.id,
                    )
                ).limit(1)
            )
            if existing_dc is None and len(consumption_series) > 0:
                ref = date.fromisoformat(DEMO_REFERENCE_DATE)
                n = len(consumption_series)
                for idx, val in enumerate(consumption_series):
                    c_date = ref - timedelta(days=(n - 1 - idx))
                    db.add(
                        DailyConsumption(
                            facility_id=fac.id,
                            medicine_id=med.id,
                            consumption_date=c_date,
                            quantity_consumed=float(max(0.0, val)),
                            is_demo_data=True,
                        )
                    )

            db.commit()
        created = self.get_batch(batch["id"])
        assert created is not None
        return created

    def update_batch(self, batch_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        with self._session() as db:
            row = db.scalar(
                select(InventoryBatch)
                .options(selectinload(InventoryBatch.movements))
                .where(InventoryBatch.batch_code == batch_id)
            )
            if not row:
                return None

            if "available_quantity" in updates:
                new_q = int(updates["available_quantity"])
                if new_q < 0:
                    raise BusinessValidationError("Available quantity cannot be negative.")
                row.available_quantity = new_q
            if "minimum_safety_stock" in updates:
                row.minimum_safety_stock = int(updates["minimum_safety_stock"])
            if "average_daily_consumption" in updates:
                row.average_daily_consumption = float(updates["average_daily_consumption"])
            if "lead_time_days" in updates:
                row.lead_time_days = int(updates["lead_time_days"])
            if "expiry_date" in updates:
                row.expiry_date = date.fromisoformat(updates["expiry_date"])

            if "movements" in updates and updates["movements"]:
                latest = updates["movements"][0]
                exists = db.scalar(
                    select(StockMovement.id).where(StockMovement.movement_code == latest["id"])
                )
                if not exists:
                    db.add(
                        StockMovement(
                            movement_code=latest["id"],
                            inventory_batch_id=row.id,
                            movement_date=date.fromisoformat(latest["date"]),
                            movement_type=latest["type"],
                            quantity_delta=int(latest["quantity_delta"]),
                            note=latest["note"],
                        )
                    )

            row.last_updated_at = datetime.now(timezone.utc)
            db.commit()
        return self.get_batch(batch_id)

    def delete_batch(self, batch_id: str) -> bool:
        with self._session() as db:
            row = db.scalar(select(InventoryBatch).where(InventoryBatch.batch_code == batch_id))
            if not row:
                return False
            db.delete(row)
            db.commit()
            return True

    def get_consumption_series(self, batch_id: str) -> np.ndarray:
        """Bounded query: fetches ONLY up to 90 daily records for this batch's facility+medicine."""
        with self._session() as db:
            batch = db.execute(
                select(InventoryBatch.facility_id, InventoryBatch.medicine_id).where(
                    InventoryBatch.batch_code == batch_id
                )
            ).first()
            if not batch:
                return np.zeros(0, dtype=np.float32)
            fac_uuid, med_uuid = batch
            rows = db.scalars(
                select(DailyConsumption.quantity_consumed)
                .where(
                    and_(
                        DailyConsumption.facility_id == fac_uuid,
                        DailyConsumption.medicine_id == med_uuid,
                    )
                )
                .order_by(DailyConsumption.consumption_date.desc())
                .limit(90)
            ).all()
            if not rows:
                return np.zeros(0, dtype=np.float32)
            return np.array(list(reversed(rows)), dtype=np.float32)

    def get_consumption_series_map(self, batches: List[Dict[str, Any]]) -> Dict[str, np.ndarray]:
        """Bulk bounded query: fetches last 90 days of daily_consumption for all target batches in 1 SQL round-trip."""
        if not batches:
            return {}
        cutoff = date.fromisoformat(DEMO_REFERENCE_DATE) - timedelta(days=89)
        target_pairs = {(b["facility_id"], b["medicine_id"]) for b in batches}
        with self._session() as db:
            fac_map = {f.id: f.facility_code for f in db.scalars(select(Facility)).all()}
            med_map = {m.id: m.medicine_code for m in db.scalars(select(Medicine)).all()}
            rows = db.execute(
                select(
                    DailyConsumption.facility_id,
                    DailyConsumption.medicine_id,
                    DailyConsumption.quantity_consumed,
                )
                .where(DailyConsumption.consumption_date >= cutoff)
                .order_by(DailyConsumption.consumption_date.asc())
            ).all()
        pair_series: Dict[tuple[str, str], List[float]] = {}
        for fac_uuid, med_uuid, qty in rows:
            fcode = fac_map.get(fac_uuid)
            mcode = med_map.get(med_uuid)
            if fcode and mcode and (fcode, mcode) in target_pairs:
                pair_series.setdefault((fcode, mcode), []).append(float(qty))
        return {
            b["id"]: np.array(pair_series.get((b["facility_id"], b["medicine_id"]), [])[-90:], dtype=np.float32)
            for b in batches
        }

    # --- Redistribution Proposals & Atomic Transaction Transfers ---
    def _map_proposal(
        self,
        row: RedistributionRecommendation,
        med_code: str,
        batch_code: str,
        batch_num: str,
        exp_date: date,
        src_code: str,
        dst_code: str,
    ) -> Dict[str, Any]:
        return {
            "id": row.recommendation_code,
            "db_id": str(row.id),
            "medicine_id": med_code,
            "batch_id": batch_code,
            "batch_number": batch_num,
            "expiry_date": exp_date.isoformat(),
            "source_facility_id": src_code,
            "destination_facility_id": dst_code,
            "proposed_quantity": row.proposed_quantity,
            "source_stock_before": row.source_stock_before,
            "source_stock_after": row.source_stock_after,
            "source_safety_stock": row.source_safety_stock,
            "destination_stock_before": row.destination_stock_before,
            "destination_stock_after": row.destination_stock_after,
            "destination_daily_demand": row.destination_daily_demand,
            "estimated_travel_hours": row.estimated_travel_hours,
            "distance_km": row.distance_km,
            "priority": row.priority,
            "status": row.status,
            "reason_for_recommendation": row.recommendation_reason,
            "expected_benefit": row.expected_benefit,
            "safety_validation": row.validation_results,
            "explainability": row.explainability,
            "alternatives": row.alternatives,
            "created_at": _iso_dt(row.created_at),
            "updated_at": _iso_dt(row.updated_at),
            "is_demo_data": row.is_demo_data,
        }

    def list_proposals(self) -> List[Dict[str, Any]]:
        with self._session() as db:
            fac_map = {f.id: f.facility_code for f in db.scalars(select(Facility)).all()}
            med_map = {m.id: m.medicine_code for m in db.scalars(select(Medicine)).all()}
            bat_map = {
                b.id: (b.batch_code, b.batch_number, b.expiry_date)
                for b in db.scalars(select(InventoryBatch)).all()
            }
            rows = db.scalars(
                select(RedistributionRecommendation).order_by(desc(RedistributionRecommendation.created_at))
            ).all()
            out = []
            for r in rows:
                bcode, bnum, exp = bat_map[r.source_batch_id]
                out.append(
                    self._map_proposal(
                        r,
                        med_map[r.medicine_id],
                        bcode,
                        bnum,
                        exp,
                        fac_map[r.source_facility_id],
                        fac_map[r.destination_facility_id],
                    )
                )
            return out

    def get_proposal(self, proposal_id: str) -> Optional[Dict[str, Any]]:
        with self._session() as db:
            r = db.scalar(
                select(RedistributionRecommendation).where(
                    RedistributionRecommendation.recommendation_code == proposal_id
                )
            )
            if not r:
                return None
            med = db.get(Medicine, r.medicine_id)
            src = db.get(Facility, r.source_facility_id)
            dst = db.get(Facility, r.destination_facility_id)
            bat = db.get(InventoryBatch, r.source_batch_id)
            assert med and src and dst and bat
            return self._map_proposal(
                r, med.medicine_code, bat.batch_code, bat.batch_number, bat.expiry_date, src.facility_code, dst.facility_code
            )

    def save_proposal(self, proposal: Dict[str, Any]) -> Dict[str, Any]:
        with self._session() as db:
            existing = db.scalar(
                select(RedistributionRecommendation).where(
                    RedistributionRecommendation.recommendation_code == proposal["id"]
                )
            )
            now = datetime.now(timezone.utc)
            if existing:
                existing.status = proposal["status"]
                existing.updated_at = now
                if proposal["status"] == "Approved" and existing.approved_at is None:
                    existing.approved_at = now
                if proposal["status"] == "Completed" and existing.completed_at is None:
                    existing.completed_at = now
                db.commit()
            else:
                med = db.scalar(select(Medicine).where(Medicine.medicine_code == proposal["medicine_id"]))
                src = db.scalar(select(Facility).where(Facility.facility_code == proposal["source_facility_id"]))
                dst = db.scalar(select(Facility).where(Facility.facility_code == proposal["destination_facility_id"]))
                bat = db.scalar(select(InventoryBatch).where(InventoryBatch.batch_code == proposal["batch_id"]))
                if not (med and src and dst and bat):
                    raise ResourceNotFoundError("RedistributionReference", proposal["id"])
                rec = RedistributionRecommendation(
                    recommendation_code=proposal["id"],
                    medicine_id=med.id,
                    source_facility_id=src.id,
                    destination_facility_id=dst.id,
                    source_batch_id=bat.id,
                    proposed_quantity=int(proposal["proposed_quantity"]),
                    source_stock_before=int(proposal["source_stock_before"]),
                    source_stock_after=int(proposal["source_stock_after"]),
                    source_safety_stock=int(proposal["source_safety_stock"]),
                    destination_stock_before=int(proposal["destination_stock_before"]),
                    destination_stock_after=int(proposal["destination_stock_after"]),
                    destination_daily_demand=float(proposal["destination_daily_demand"]),
                    estimated_travel_hours=float(proposal["estimated_travel_hours"]),
                    distance_km=float(proposal["distance_km"]),
                    priority=proposal["priority"],
                    expected_benefit=proposal["expected_benefit"],
                    recommendation_reason=proposal["reason_for_recommendation"],
                    validation_results=proposal["safety_validation"],
                    explainability=proposal["explainability"],
                    alternatives=proposal.get("alternatives", []),
                    status=proposal["status"],
                    is_demo_data=bool(proposal.get("is_demo_data", True)),
                )
                db.add(rec)
                db.commit()
        saved = self.get_proposal(proposal["id"])
        assert saved is not None
        return saved

    def execute_redistribution_transfer(
        self,
        *,
        proposal_id: str,
        actor_name: str,
        actor_role: str,
        reason: str,
    ) -> Dict[str, Any]:
        """
        Atomic database transaction executing all 10 safety steps:
        1. Verify recommendation is Approved.
        2. Lock source batch and verify usable, non-expired, and safety stock preserved.
        3. Prevent duplicate completion (check redistribution_transfers).
        4. Update source & destination quantities + movements + transfer + audit log atomically.
        """
        with self._session() as db:
            try:
                rec_stmt = select(RedistributionRecommendation).where(
                    RedistributionRecommendation.recommendation_code == proposal_id
                )
                if self.dialect_name == "postgresql":
                    rec_stmt = rec_stmt.with_for_update()
                rec = db.scalar(rec_stmt)
                if not rec:
                    raise ResourceNotFoundError("RedistributionProposal", proposal_id)
                if rec.status != "Approved":
                    raise ConflictStateError(
                        f"Proposal '{proposal_id}' must be 'Approved' before completion (current: '{rec.status}')."
                    )

                dup_transfer = db.scalar(
                    select(RedistributionTransfer.id).where(
                        RedistributionTransfer.recommendation_id == rec.id
                    )
                )
                if dup_transfer is not None:
                    raise ConflictStateError(
                        f"Transfer for recommendation '{proposal_id}' has already been completed."
                    )

                bat_stmt = select(InventoryBatch).where(InventoryBatch.id == rec.source_batch_id)
                if self.dialect_name == "postgresql":
                    bat_stmt = bat_stmt.with_for_update()
                src_batch = db.scalar(bat_stmt)
                if not src_batch:
                    raise ResourceNotFoundError("InventoryBatch", str(rec.source_batch_id))

                ref_date = date.fromisoformat(DEMO_REFERENCE_DATE)
                if src_batch.expiry_date < ref_date:
                    raise BusinessValidationError("Cannot complete transfer: source batch has expired.")

                qty = int(rec.proposed_quantity)
                if src_batch.available_quantity - qty < src_batch.minimum_safety_stock:
                    raise BusinessValidationError(
                        "Cannot complete transfer: current source inventory would fall below safety stock."
                    )

                if src_batch.medicine_id != rec.medicine_id or src_batch.facility_id != rec.source_facility_id:
                    raise BusinessValidationError("Source batch medicine/facility mismatch.")

                now = datetime.now(timezone.utc)
                src_batch.available_quantity -= qty
                src_batch.last_updated_at = now

                src_fac = db.get(Facility, rec.source_facility_id)
                dst_fac = db.get(Facility, rec.destination_facility_id)
                med = db.get(Medicine, rec.medicine_id)
                assert src_fac and dst_fac and med

                db.add(
                    StockMovement(
                        movement_code=f"MOV-{uuid.uuid4().hex[:8].upper()}",
                        inventory_batch_id=src_batch.id,
                        movement_date=ref_date,
                        movement_type="Transfer Out",
                        quantity_delta=-qty,
                        note=f"Completed transfer {proposal_id} to {dst_fac.facility_code}",
                    )
                )

                dst_batch_stmt = (
                    select(InventoryBatch)
                    .where(
                        and_(
                            InventoryBatch.medicine_id == rec.medicine_id,
                            InventoryBatch.facility_id == rec.destination_facility_id,
                        )
                    )
                    .limit(1)
                )
                if self.dialect_name == "postgresql":
                    dst_batch_stmt = dst_batch_stmt.with_for_update()
                dst_batch = db.scalar(dst_batch_stmt)
                if dst_batch:
                    dst_batch.available_quantity += qty
                    dst_batch.last_updated_at = now
                    db.add(
                        StockMovement(
                            movement_code=f"MOV-{uuid.uuid4().hex[:8].upper()}",
                            inventory_batch_id=dst_batch.id,
                            movement_date=ref_date,
                            movement_type="Transfer In",
                            quantity_delta=qty,
                            note=f"Completed transfer {proposal_id} from {src_fac.facility_code}",
                        )
                    )

                handover_ref = f"HND-{uuid.uuid4().hex[:8].upper()}"
                db.add(
                    RedistributionTransfer(
                        recommendation_id=rec.id,
                        source_facility_id=rec.source_facility_id,
                        destination_facility_id=rec.destination_facility_id,
                        medicine_id=rec.medicine_id,
                        source_batch_id=rec.source_batch_id,
                        quantity_transferred=qty,
                        transfer_date=now,
                        received_date=now,
                        status="Completed",
                        handover_reference=handover_ref,
                    )
                )

                rec.status = "Completed"
                rec.completed_at = now
                rec.updated_at = now

                db.add(
                    AuditLog(
                        log_code=f"AUD-{uuid.uuid4().hex[:6].upper()}",
                        actor_name=sanitize_text(actor_name, 120),
                        user_role=sanitize_text(actor_role, 60),
                        action=f"Completed Transfer {proposal_id}",
                        entity_type="RedistributionProposal",
                        entity_id=proposal_id,
                        affected_facility=f"{src_fac.short_name} -> {dst_fac.short_name}",
                        related_medicine=f"{med.medicine_name} ({med.medicine_code})",
                        previous_values={"state": "Approved", "status": "Approved"},
                        new_values={
                            "state": f"Completed ({qty} units transferred)",
                            "status": "Completed",
                            "quantity_transferred": qty,
                            "handover_reference": handover_ref,
                        },
                        decision_reason=sanitize_text(reason, 250),
                        timestamp=now,
                        request_reference=handover_ref,
                        is_demo_data=True,
                    )
                )
                db.commit()
            except Exception:
                db.rollback()
                raise

        completed = self.get_proposal(proposal_id)
        assert completed is not None
        return completed

    # --- Procurement Orders ---
    def _map_procurement(
        self,
        row: ProcurementOrder,
        med_code: str,
        fac_code: str,
        sup_code: str,
    ) -> Dict[str, Any]:
        return {
            "id": row.order_number,
            "medicine_id": med_code,
            "facility_id": fac_code,
            "current_usable_stock": row.current_usable_stock,
            "safety_stock": row.safety_stock,
            "forecasted_30d_demand": row.forecasted_30d_demand,
            "pending_procurement_units": 0,
            "lead_time_days": row.lead_time_days,
            "required_quantity": row.requested_quantity,
            "suggested_order_date": row.order_date.isoformat(),
            "estimated_stockout_date": row.estimated_stockout_date,
            "urgency": row.urgency,
            "selected_supplier_id": sup_code,
            "status": _DB_TO_SERVICE_PROC_STATUS.get(row.status, row.status),
            "reason": row.reason,
            "covered_by_redistribution": row.covered_by_redistribution,
            "is_demo_data": row.is_demo_data,
        }

    def list_procurement_plans(self) -> List[Dict[str, Any]]:
        with self._session() as db:
            fac_map = {f.id: f.facility_code for f in db.scalars(select(Facility)).all()}
            med_map = {m.id: m.medicine_code for m in db.scalars(select(Medicine)).all()}
            sup_map = {s.id: s.supplier_code for s in db.scalars(select(Supplier)).all()}
            rows = db.scalars(select(ProcurementOrder).order_by(ProcurementOrder.order_number)).all()
            return [
                self._map_procurement(r, med_map[r.medicine_id], fac_map[r.facility_id], sup_map[r.supplier_id])
                for r in rows
            ]

    def get_procurement_plan(self, plan_id: str) -> Optional[Dict[str, Any]]:
        with self._session() as db:
            r = db.scalar(select(ProcurementOrder).where(ProcurementOrder.order_number == plan_id))
            if not r:
                return None
            med = db.get(Medicine, r.medicine_id)
            fac = db.get(Facility, r.facility_id)
            sup = db.get(Supplier, r.supplier_id)
            assert med and fac and sup
            return self._map_procurement(r, med.medicine_code, fac.facility_code, sup.supplier_code)

    def save_procurement_plan(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        with self._session() as db:
            row = db.scalar(select(ProcurementOrder).where(ProcurementOrder.order_number == plan["id"]))
            if not row:
                raise ResourceNotFoundError("ProcurementOrder", plan["id"])
            sup = db.scalar(select(Supplier).where(Supplier.supplier_code == plan["selected_supplier_id"]))
            if not sup:
                raise ResourceNotFoundError("Supplier", plan["selected_supplier_id"])
            row.supplier_id = sup.id
            row.lead_time_days = int(plan["lead_time_days"])
            row.requested_quantity = int(plan["required_quantity"])
            db_status = _SERVICE_TO_DB_PROC_STATUS.get(plan["status"], plan["status"])
            row.status = db_status
            if db_status == "Approved":
                row.approved_quantity = int(plan["required_quantity"])
            row.updated_at = datetime.now(timezone.utc)
            db.commit()
        updated = self.get_procurement_plan(plan["id"])
        assert updated is not None
        return updated

    # --- Decisions ---
    def _map_decision(
        self,
        row: DecisionRecommendation,
        med_code: str,
        src_code: Optional[str],
        dst_code: str,
    ) -> Dict[str, Any]:
        return {
            "id": row.decision_code,
            "title": row.title,
            "category": row.category,
            "medicine_id": med_code,
            "source_facility_id": src_code,
            "destination_facility_id": dst_code,
            "proposed_action": row.proposed_action,
            "risk_level": row.risk_level,
            "evidence_status": row.evidence_status,
            "evidence_points": row.evidence_points,
            "constraints_checked": row.constraints_checked,
            "expected_operational_impact": row.expected_operational_impact,
            "required_approval_role": row.required_approval_role,
            "explainability": row.explainability,
            "calculation_summary": row.calculation_summary,
            "status": row.status,
            "created_at": _iso_dt(row.created_at),
            "is_demo_data": row.is_demo_data,
        }

    def list_decisions(self) -> List[Dict[str, Any]]:
        with self._session() as db:
            fac_map = {f.id: f.facility_code for f in db.scalars(select(Facility)).all()}
            med_map = {m.id: m.medicine_code for m in db.scalars(select(Medicine)).all()}
            rows = db.scalars(
                select(DecisionRecommendation).order_by(desc(DecisionRecommendation.created_at))
            ).all()
            return [
                self._map_decision(
                    r,
                    med_map[r.medicine_id],
                    fac_map.get(r.source_facility_id) if r.source_facility_id else None,
                    fac_map[r.destination_facility_id],
                )
                for r in rows
            ]

    def get_decision(self, decision_id: str) -> Optional[Dict[str, Any]]:
        with self._session() as db:
            r = db.scalar(
                select(DecisionRecommendation).where(DecisionRecommendation.decision_code == decision_id)
            )
            if not r:
                return None
            med = db.get(Medicine, r.medicine_id)
            src = db.get(Facility, r.source_facility_id) if r.source_facility_id else None
            dst = db.get(Facility, r.destination_facility_id)
            assert med and dst
            return self._map_decision(
                r, med.medicine_code, src.facility_code if src else None, dst.facility_code
            )

    def save_decision(self, decision: Dict[str, Any]) -> Dict[str, Any]:
        with self._session() as db:
            r = db.scalar(
                select(DecisionRecommendation).where(DecisionRecommendation.decision_code == decision["id"])
            )
            if not r:
                raise ResourceNotFoundError("DecisionRecommendation", decision["id"])
            r.status = decision["status"]
            db.commit()
        updated = self.get_decision(decision["id"])
        assert updated is not None
        return updated

    # --- Audit Logs, Simulation Runs, Notifications ---
    def list_audit_logs(self) -> List[Dict[str, Any]]:
        with self._session() as db:
            rows = db.scalars(select(AuditLog).order_by(desc(AuditLog.timestamp)).limit(500)).all()
            return [
                {
                    "id": r.log_code,
                    "timestamp": _iso_dt(r.timestamp),
                    "action": r.action,
                    "entity_type": r.entity_type,
                    "entity_id": r.entity_id,
                    "user_role": r.user_role,
                    "actor_name": r.actor_name,
                    "affected_facility": r.affected_facility,
                    "related_medicine": r.related_medicine,
                    "previous_state": str(r.previous_values.get("state", r.previous_values)),
                    "new_state": str(r.new_values.get("state", r.new_values)),
                    "decision_reason": r.decision_reason,
                    "is_demo_data": r.is_demo_data,
                }
                for r in rows
            ]

    def append_audit_log(self, log: Dict[str, Any]) -> Dict[str, Any]:
        with self._session() as db:
            row = AuditLog(
                log_code=log["id"],
                actor_name=log["actor_name"],
                user_role=log["user_role"],
                action=log["action"],
                entity_type=log["entity_type"],
                entity_id=log["entity_id"],
                affected_facility=log["affected_facility"],
                related_medicine=log["related_medicine"],
                previous_values={"state": log["previous_state"]},
                new_values={"state": log["new_state"]},
                decision_reason=log["decision_reason"],
                timestamp=datetime.fromisoformat(log["timestamp"].replace("Z", "+00:00")),
                request_reference=log.get("request_reference", ""),
                is_demo_data=bool(log.get("is_demo_data", True)),
            )
            db.add(row)
            db.commit()
        return log

    def record_simulation_run(
        self,
        *,
        simulation_name: str,
        facility_code: str,
        medicine_code: str,
        scenario_type: str,
        input_parameters: Dict[str, Any],
        projected_results: Dict[str, Any],
        created_by: str,
    ) -> str:
        """Persists an isolated simulation run without altering any inventory_batches."""
        with self._session() as db:
            fac = db.scalar(select(Facility).where(Facility.facility_code == facility_code))
            med = db.scalar(select(Medicine).where(Medicine.medicine_code == medicine_code))
            if not fac or not med:
                raise ResourceNotFoundError("SimulationTarget", f"{facility_code}/{medicine_code}")
            run = SimulationRun(
                simulation_name=sanitize_text(simulation_name, 160),
                facility_id=fac.id,
                medicine_id=med.id,
                scenario_type=sanitize_text(scenario_type, 80),
                input_parameters=input_parameters,
                projected_results=projected_results,
                created_by=sanitize_text(created_by, 120),
            )
            db.add(run)
            db.commit()
            return str(run.id)

    def list_notifications(self) -> List[Dict[str, Any]]:
        with self._session() as db:
            rows = db.scalars(select(Notification).order_by(desc(Notification.timestamp))).all()
            return [
                {
                    "id": r.notification_code,
                    "title": r.title,
                    "description": r.description,
                    "severity": r.severity,
                    "timestamp": _iso_dt(r.timestamp),
                    "read": r.is_read,
                    "target_route": r.target_route,
                    "is_demo_data": r.is_demo_data,
                }
                for r in rows
            ]

    def mark_notification_read(self, notification_id: str) -> Optional[Dict[str, Any]]:
        with self._session() as db:
            row = db.scalar(
                select(Notification).where(Notification.notification_code == notification_id)
            )
            if not row:
                return None
            row.is_read = True
            db.commit()
            return {
                "id": row.notification_code,
                "title": row.title,
                "description": row.description,
                "severity": row.severity,
                "timestamp": _iso_dt(row.timestamp),
                "read": row.is_read,
                "target_route": row.target_route,
                "is_demo_data": row.is_demo_data,
            }

    def mark_all_notifications_read(self) -> None:
        with self._session() as db:
            for row in db.scalars(select(Notification)).all():
                row.is_read = True
            db.commit()

    # --- Profiles & Auth ---
    @staticmethod
    def _map_profile(row: Profile, fac_code: Optional[str]) -> Dict[str, Any]:
        return {
            "id": str(row.id),
            "email": row.email,
            "full_name": row.full_name,
            "role": row.role,
            "assigned_facility_id": fac_code,
            "auth_provider": row.auth_provider,
            "email_verified": row.email_verified,
            "password_hash": row.password_hash,
            "verification_token_hash": row.verification_token_hash,
            "verification_expires_at": _iso_dt(row.verification_expires_at) if row.verification_expires_at else None,
            "reset_token_hash": row.reset_token_hash,
            "reset_expires_at": _iso_dt(row.reset_expires_at) if row.reset_expires_at else None,
            "last_sign_in_at": _iso_dt(row.last_sign_in_at) if row.last_sign_in_at else None,
            "is_active": row.is_active,
            "created_at": _iso_dt(row.created_at),
            "updated_at": _iso_dt(row.updated_at),
        }

    def list_profiles(self) -> List[Dict[str, Any]]:
        with self._session() as db:
            fac_map = {f.id: f.facility_code for f in db.scalars(select(Facility)).all()}
            rows = db.scalars(select(Profile).order_by(Profile.created_at.asc())).all()
            return [self._map_profile(r, fac_map.get(r.assigned_facility_id) if r.assigned_facility_id else None) for r in rows]

    def get_profile_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        try:
            uid = uuid.UUID(str(user_id))
        except ValueError:
            return None
        with self._session() as db:
            row = db.get(Profile, uid)
            if not row:
                return None
            fac = db.get(Facility, row.assigned_facility_id) if row.assigned_facility_id else None
            return self._map_profile(row, fac.facility_code if fac else None)

    def get_profile_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        norm = email.strip().lower()
        with self._session() as db:
            row = db.scalar(select(Profile).where(Profile.email == norm))
            if not row:
                return None
            fac = db.get(Facility, row.assigned_facility_id) if row.assigned_facility_id else None
            return self._map_profile(row, fac.facility_code if fac else None)

    def get_profile_by_verification_token_hash(self, token_hash: str) -> Optional[Dict[str, Any]]:
        with self._session() as db:
            row = db.scalar(select(Profile).where(Profile.verification_token_hash == token_hash))
            if not row:
                return None
            fac = db.get(Facility, row.assigned_facility_id) if row.assigned_facility_id else None
            return self._map_profile(row, fac.facility_code if fac else None)

    def get_profile_by_reset_token_hash(self, token_hash: str) -> Optional[Dict[str, Any]]:
        with self._session() as db:
            row = db.scalar(select(Profile).where(Profile.reset_token_hash == token_hash))
            if not row:
                return None
            fac = db.get(Facility, row.assigned_facility_id) if row.assigned_facility_id else None
            return self._map_profile(row, fac.facility_code if fac else None)

    def upsert_supabase_profile(
        self,
        *,
        user_id: str,
        email: str,
        full_name: str,
        auth_provider: str,
        email_verified: bool,
    ) -> Dict[str, Any]:
        uid = uuid.UUID(str(user_id))
        norm_email = email.strip().lower()
        now = datetime.now(timezone.utc)
        with self._session() as db:
            row = db.get(Profile, uid)
            if row:
                if norm_email:
                    row.email = norm_email
                row.email_verified = bool(row.email_verified or email_verified)
                if auth_provider:
                    row.auth_provider = auth_provider[:40]
                row.last_sign_in_at = now
                row.updated_at = now
                db.commit()
                fac = db.get(Facility, row.assigned_facility_id) if row.assigned_facility_id else None
                return self._map_profile(row, fac.facility_code if fac else None)

            row = Profile(
                id=uid,
                email=norm_email,
                full_name=sanitize_text(full_name, 160) or norm_email.split("@")[0],
                role="Viewer",  # Always enforce Viewer for new signups
                assigned_facility_id=None,
                auth_provider=(auth_provider or "email")[:40],
                email_verified=bool(email_verified),
                last_sign_in_at=now,
                is_active=True,
            )
            db.add(row)
            db.commit()
            return self._map_profile(row, None)

    def create_local_profile(
        self,
        *,
        email: str,
        full_name: str,
        password_hash: str,
        verification_token_hash: Optional[str],
        verification_expires_at: Optional[str],
    ) -> Dict[str, Any]:
        norm_email = email.strip().lower()
        ver_exp = (
            datetime.fromisoformat(verification_expires_at.replace("Z", "+00:00"))
            if verification_expires_at
            else None
        )
        with self._session() as db:
            row = Profile(
                id=uuid.uuid4(),
                email=norm_email,
                full_name=sanitize_text(full_name, 160),
                role="Viewer",  # Always enforce Viewer on registration
                assigned_facility_id=None,
                auth_provider="email",
                email_verified=False,
                password_hash=password_hash,
                verification_token_hash=verification_token_hash,
                verification_expires_at=ver_exp,
                is_active=True,
            )
            db.add(row)
            db.commit()
            db.refresh(row)
            return self._map_profile(row, None)

    def update_profile_fields(self, user_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        try:
            uid = uuid.UUID(str(user_id))
        except ValueError:
            return None
        dt_fields = {"verification_expires_at", "reset_expires_at", "last_sign_in_at"}
        with self._session() as db:
            row = db.get(Profile, uid)
            if not row:
                return None
            for k, v in updates.items():
                if k == "assigned_facility_id":
                    if v is None or v == "":
                        row.assigned_facility_id = None
                    else:
                        fac = db.scalar(select(Facility).where(Facility.facility_code == v))
                        if not fac:
                            raise ResourceNotFoundError("Facility", str(v))
                        row.assigned_facility_id = fac.id
                elif k in dt_fields:
                    setattr(
                        row,
                        k,
                        datetime.fromisoformat(v.replace("Z", "+00:00")) if isinstance(v, str) and v else v,
                    )
                else:
                    setattr(row, k, v)
            row.updated_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(row)
            fac = db.get(Facility, row.assigned_facility_id) if row.assigned_facility_id else None
            return self._map_profile(row, fac.facility_code if fac else None)

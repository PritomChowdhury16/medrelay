from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import uuid
from typing import Any, Dict, List

import numpy as np
from sqlalchemy import Engine, delete, insert, select

from app.config import get_settings
from app.core.logging import logger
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
from app.db.session import SessionLocal, create_db_engine
from app.repositories.demo_repository import SeededDemoRepository


def _chunked_insert(db: Any, model: Any, rows: List[Dict[str, Any]], chunk_size: int = 500) -> None:
    for start in range(0, len(rows), chunk_size):
        chunk = rows[start : start + chunk_size]
        if chunk:
            db.execute(insert(model), chunk)


def seed_database(engine: Engine, *, reset: bool = False, seed: int = 20261206) -> Dict[str, int]:
    """
    Deterministically seeds PostgreSQL / Supabase (or test SQLite) with:
    - 10 fictional facilities (FAC-A..FAC-J)
    - 30 synthetic medicines (MED-X01..MED-030)
    - 20 synthetic suppliers (SUP-1..SUP-20)
    - 1,000 inventory batches (BAT-1001..BAT-2000) + movements
    - 90,000 daily consumption records (300 facility-medicine pairs x 300 days)
    - Redistribution proposals, procurement orders, stockout predictions, expiry alerts,
      decisions, audit logs, notifications, and demo user role profiles.
    """
    demo = SeededDemoRepository(seed=seed)
    ref_date = date.fromisoformat(DEMO_REFERENCE_DATE)

    with SessionLocal(engine=engine) as db:
        existing_count = db.query(Facility).count()
        if existing_count > 0 and not reset:
            logger.info("Database already contains %d facilities; skipping seed (use reset=True to re-seed).", existing_count)
            return {"facilities": existing_count, "skipped": 1}

        if reset:
            # Respect FK order when clearing demo tables
            for model in (
                RedistributionTransfer,
                RedistributionRecommendation,
                ExpiryAlert,
                StockoutPrediction,
                StockMovement,
                DailyConsumption,
                ProcurementOrder,
                DecisionRecommendation,
                SimulationRun,
                AuditLog,
                Notification,
                InventoryBatch,
                Profile,
                Supplier,
                Medicine,
                Facility,
            ):
                db.execute(delete(model))
            db.commit()

        # 1. Facilities
        fac_uuid_map: Dict[str, uuid.UUID] = {}
        fac_rows = []
        for f in demo.list_facilities():
            fid = uuid.uuid5(uuid.NAMESPACE_DNS, f"medrelay.facility.{f['id']}")
            fac_uuid_map[f["id"]] = fid
            fac_rows.append(
                Facility(
                    id=fid,
                    facility_code=f["id"],
                    facility_name=f["name"],
                    short_name=f["short_name"],
                    facility_type=f["type"],
                    region=f["region"],
                    address=f["address"],
                    district=f["region"],
                    latitude=f["latitude"],
                    longitude=f["longitude"],
                    bed_capacity=f["bed_capacity"],
                    cold_chain_capable=f["cold_chain_capable"],
                    contact_information=f["contact_role"],
                    is_active=True,
                    is_demo_data=True,
                )
            )
        db.add_all(fac_rows)

        # 2. Medicines
        med_uuid_map: Dict[str, uuid.UUID] = {}
        med_rows = []
        for m in demo.list_medicines():
            mid = uuid.uuid5(uuid.NAMESPACE_DNS, f"medrelay.medicine.{m['id']}")
            med_uuid_map[m["id"]] = mid
            med_rows.append(
                Medicine(
                    id=mid,
                    medicine_code=m["id"],
                    medicine_name=m["name"],
                    generic_name=m["generic_code"],
                    category=m["category"],
                    dosage_form=m["unit"].rstrip("s").title() or "Unit",
                    strength="Standard Demo Spec",
                    unit=m["unit"],
                    storage_requirement=m["storage_requirement"],
                    default_lead_time_days=m["default_lead_time_days"],
                    safety_stock_days=m["safety_stock_days"],
                    minimum_shelf_life_days=7,
                    unit_reference_cost=m["unit_reference_cost"],
                    criticality=m["criticality"],
                    is_essential=m["criticality"] == "Essential",
                    is_active=True,
                    is_demo_data=True,
                )
            )
        db.add_all(med_rows)

        # 3. Suppliers
        sup_uuid_map: Dict[str, uuid.UUID] = {}
        sup_rows = []
        for s in demo.list_suppliers():
            sid = uuid.uuid5(uuid.NAMESPACE_DNS, f"medrelay.supplier.{s['id']}")
            sup_uuid_map[s["id"]] = sid
            sup_rows.append(
                Supplier(
                    id=sid,
                    supplier_code=s["id"],
                    supplier_name=s["name"],
                    region=s["region"],
                    contact_information=f"orders+{s['id'].lower()}@demo-supplier.invalid",
                    address=f"Demo Logistics Park ({s['region']})",
                    average_lead_time_days=s["lead_time_days"],
                    reliability_score_pct=s["reliability_score_pct"],
                    min_order_units=s["min_order_units"],
                    cold_chain_certified=s["cold_chain_certified"],
                    contract_tier=s["contract_tier"],
                    is_active=True,
                    is_demo_data=True,
                )
            )
        db.add_all(sup_rows)
        db.flush()

        # 4. Demo User Profiles (Supabase Auth compatible placeholders)
        demo_profiles = [
            Profile(
                id=uuid.uuid5(uuid.NAMESPACE_DNS, "medrelay.profile.admin"),
                email="admin.demo@medrelay.invalid",
                full_name="Dr. Elena Vance (Demo)",
                role="Admin",
                assigned_facility_id=None,
                auth_provider="seeded_demo",
                email_verified=True,
                is_active=True,
            ),
            Profile(
                id=uuid.uuid5(uuid.NAMESPACE_DNS, "medrelay.profile.manager.fac-a"),
                email="manager.fac-a@medrelay.invalid",
                full_name="Marcus Lin — Facility A Lead (Demo)",
                role="Facility Manager",
                assigned_facility_id=fac_uuid_map["FAC-A"],
                auth_provider="seeded_demo",
                email_verified=True,
                is_active=True,
            ),
            Profile(
                id=uuid.uuid5(uuid.NAMESPACE_DNS, "medrelay.profile.viewer"),
                email="viewer.demo@medrelay.invalid",
                full_name="Audit Viewer (Demo)",
                role="Viewer",
                assigned_facility_id=None,
                auth_provider="seeded_demo",
                email_verified=True,
                is_active=True,
            ),
        ]
        db.add_all(demo_profiles)

        # 5. Inventory Batches (1,000) & Stock Movements
        batches = demo.list_batches()
        batch_uuid_map: Dict[str, uuid.UUID] = {}
        batch_mappings: List[Dict[str, Any]] = []
        movement_mappings: List[Dict[str, Any]] = []
        expiry_mappings: List[Dict[str, Any]] = []
        prediction_mappings: List[Dict[str, Any]] = []

        # Track (facility_code, medicine_code) base daily consumption for 90,000 daily records
        pair_daily_map: Dict[tuple[str, str], float] = {}
        now_utc = datetime.now(timezone.utc)

        for idx, b in enumerate(batches):
            bid = uuid.uuid5(uuid.NAMESPACE_DNS, f"medrelay.batch.{b['id']}")
            batch_uuid_map[b["id"]] = bid
            fid = fac_uuid_map[b["facility_id"]]
            mid = med_uuid_map[b["medicine_id"]]
            pair_daily_map.setdefault((b["facility_id"], b["medicine_id"]), float(b["average_daily_consumption"]))

            mfg_d = date.fromisoformat(b["manufacturing_date"])
            exp_d = date.fromisoformat(b["expiry_date"])
            rec_d = date.fromisoformat(b["received_date"])
            qty = int(b["available_quantity"])

            batch_mappings.append(
                {
                    "id": bid,
                    "batch_code": b["id"],
                    "batch_number": b["batch_number"],
                    "facility_id": fid,
                    "medicine_id": mid,
                    "quantity_received": max(qty, 20),
                    "available_quantity": qty,
                    "manufacturing_date": mfg_d,
                    "expiry_date": exp_d,
                    "minimum_safety_stock": int(b["minimum_safety_stock"]),
                    "average_daily_consumption": float(b["average_daily_consumption"]),
                    "lead_time_days": int(b["lead_time_days"]),
                    "received_at": datetime.combine(rec_d, datetime.min.time(), tzinfo=timezone.utc),
                    "last_updated_at": now_utc,
                    "is_demo_data": True,
                }
            )

            for m_idx, mov in enumerate(b.get("movements", [])):
                movement_mappings.append(
                    {
                        "id": uuid.uuid5(uuid.NAMESPACE_DNS, f"medrelay.mov.{b['id']}.{m_idx}"),
                        "movement_code": f"{b['id']}-MOV-{m_idx + 1}",
                        "inventory_batch_id": bid,
                        "movement_date": date.fromisoformat(mov["date"]),
                        "movement_type": mov["type"],
                        "quantity_delta": int(mov["quantity_delta"]),
                        "note": mov["note"],
                        "created_at": now_utc,
                    }
                )

            days_to_exp = (exp_d - ref_date).days
            if days_to_exp <= 60:
                alert_type = "EXPIRED" if days_to_exp < 0 else ("CRITICAL_30D" if days_to_exp <= 30 else "WATCH_60D")
                risk_status = "Expired" if days_to_exp < 0 else ("Expiring Soon" if days_to_exp <= 30 else "Watch")
                expiry_mappings.append(
                    {
                        "id": uuid.uuid5(uuid.NAMESPACE_DNS, f"medrelay.exp.{b['id']}.{alert_type}"),
                        "inventory_batch_id": bid,
                        "alert_type": alert_type,
                        "days_until_expiry": days_to_exp,
                        "quantity_at_risk": qty,
                        "risk_status": risk_status,
                        "generated_at": now_utc,
                        "resolved_at": None,
                        "is_demo_data": True,
                    }
                )

            if idx < 40:
                usable = 0 if days_to_exp < 0 else qty
                daily = float(b["average_daily_consumption"])
                days_rem = 0.0 if usable <= 0 else (999.0 if daily <= 0 else round(usable / daily, 1))
                risk_lvl = "Low" if (daily <= 0 and usable > 0) else ("Critical" if days_rem <= 7 else ("High" if days_rem <= 14 else "Low"))
                est_date = "No stockout in 12 mo" if days_rem >= 365 else (ref_date + timedelta(days=int(days_rem))).isoformat()
                prediction_mappings.append(
                    {
                        "id": uuid.uuid5(uuid.NAMESPACE_DNS, f"medrelay.pred.{b['id']}"),
                        "facility_id": fid,
                        "medicine_id": mid,
                        "inventory_batch_id": bid,
                        "prediction_date": ref_date,
                        "forecast_horizon_days": 14,
                        "estimated_daily_consumption": daily,
                        "available_usable_stock": usable,
                        "estimated_days_remaining": days_rem,
                        "estimated_stockout_date": est_date,
                        "risk_level": risk_lvl,
                        "prediction_method": "Deterministic Seeded Baseline (Demo)",
                        "evidence": [f"Seeded usable stock {usable} at {daily}/day."],
                        "model_version": "ridge-ma-v1-demo",
                        "is_demo_data": True,
                        "created_at": now_utc,
                    }
                )

        pg_mode = engine.dialect.name == "postgresql"
        _chunked_insert(db, InventoryBatch, batch_mappings, chunk_size=1000 if pg_mode else 250)
        _chunked_insert(db, StockMovement, movement_mappings, chunk_size=2000 if pg_mode else 500)
        _chunked_insert(db, ExpiryAlert, expiry_mappings, chunk_size=2000 if pg_mode else 500)
        _chunked_insert(db, StockoutPrediction, prediction_mappings, chunk_size=2000 if pg_mode else 500)

        # 6. 90,000 Daily Consumption Records: 300 (facility x medicine) pairs x 300 days
        # Strictly satisfies UNIQUE (facility_id, medicine_id, consumption_date) AND total=90,000
        rng = np.random.default_rng(seed)
        fac_codes = [f["id"] for f in demo.list_facilities()]
        med_codes = [m["id"] for m in demo.list_medicines()]
        dc_mappings: List[Dict[str, Any]] = []
        dc_chunk_size = 5000 if pg_mode else 500

        for fcode in fac_codes:
            fid = fac_uuid_map[fcode]
            for mcode in med_codes:
                mid = med_uuid_map[mcode]
                base_daily = pair_daily_map.get((fcode, mcode), 2.2)
                if fcode == "FAC-H" and mcode == "MED-027":
                    base_daily = 0.0
                if base_daily <= 0:
                    vals = np.zeros(300, dtype=np.float32)
                else:
                    days_arr = np.arange(300, dtype=np.float32)
                    seasonal = 1.0 + 0.08 * np.sin(2.0 * np.pi * days_arr / 7.0)
                    noise = rng.normal(0.0, max(0.05, base_daily * 0.08), 300)
                    vals = np.clip(base_daily * seasonal + noise, 0.0, None).round(2)

                for d_idx in range(300):
                    c_date = ref_date - timedelta(days=(299 - d_idx))
                    dc_mappings.append(
                        {
                            "id": uuid.uuid4(),
                            "facility_id": fid,
                            "medicine_id": mid,
                            "consumption_date": c_date,
                            "quantity_consumed": float(vals[d_idx]),
                            "recorded_at": now_utc,
                            "is_demo_data": True,
                        }
                    )
                    if len(dc_mappings) >= dc_chunk_size:
                        db.execute(insert(DailyConsumption), dc_mappings)
                        dc_mappings.clear()
        if dc_mappings:
            db.execute(insert(DailyConsumption), dc_mappings)

        # 7. Redistribution Recommendations
        for p in demo.list_proposals():
            db.add(
                RedistributionRecommendation(
                    id=uuid.uuid5(uuid.NAMESPACE_DNS, f"medrelay.red.{p['id']}"),
                    recommendation_code=p["id"],
                    medicine_id=med_uuid_map[p["medicine_id"]],
                    source_facility_id=fac_uuid_map[p["source_facility_id"]],
                    destination_facility_id=fac_uuid_map[p["destination_facility_id"]],
                    source_batch_id=batch_uuid_map[p["batch_id"]],
                    proposed_quantity=int(p["proposed_quantity"]),
                    source_stock_before=int(p["source_stock_before"]),
                    source_stock_after=int(p["source_stock_after"]),
                    source_safety_stock=int(p["source_safety_stock"]),
                    destination_stock_before=int(p["destination_stock_before"]),
                    destination_stock_after=int(p["destination_stock_after"]),
                    destination_daily_demand=float(p["destination_daily_demand"]),
                    estimated_travel_hours=float(p["estimated_travel_hours"]),
                    distance_km=float(p["distance_km"]),
                    priority=p["priority"],
                    expected_benefit=p["expected_benefit"],
                    recommendation_reason=p["reason_for_recommendation"],
                    validation_results=p["safety_validation"],
                    explainability=p["explainability"],
                    alternatives=p.get("alternatives", []),
                    status=p["status"],
                    is_demo_data=True,
                )
            )

        # 8. Procurement Orders (map "Recommended" -> "Pending Approval" for strict DB status constraint)
        for pr in demo.list_procurement_plans():
            db_status = "Pending Approval" if pr["status"] == "Recommended" else pr["status"]
            db.add(
                ProcurementOrder(
                    id=uuid.uuid5(uuid.NAMESPACE_DNS, f"medrelay.proc.{pr['id']}"),
                    order_number=pr["id"],
                    facility_id=fac_uuid_map[pr["facility_id"]],
                    supplier_id=sup_uuid_map[pr["selected_supplier_id"]],
                    medicine_id=med_uuid_map[pr["medicine_id"]],
                    requested_quantity=int(pr["required_quantity"]),
                    approved_quantity=None,
                    current_usable_stock=int(pr["current_usable_stock"]),
                    safety_stock=int(pr["safety_stock"]),
                    forecasted_30d_demand=int(pr["forecasted_30d_demand"]),
                    lead_time_days=int(pr["lead_time_days"]),
                    urgency=pr["urgency"],
                    reason=pr["reason"],
                    covered_by_redistribution=bool(pr["covered_by_redistribution"]),
                    order_date=date.fromisoformat(pr["suggested_order_date"]),
                    expected_delivery_date=ref_date + timedelta(days=int(pr["lead_time_days"])),
                    actual_delivery_date=None,
                    estimated_stockout_date=pr["estimated_stockout_date"],
                    status=db_status,
                    is_demo_data=True,
                )
            )

        # 9. Decisions, Audit Logs, Notifications
        for d in demo.list_decisions():
            db.add(
                DecisionRecommendation(
                    id=uuid.uuid5(uuid.NAMESPACE_DNS, f"medrelay.dec.{d['id']}"),
                    decision_code=d["id"],
                    title=d["title"],
                    category=d["category"],
                    medicine_id=med_uuid_map[d["medicine_id"]],
                    source_facility_id=fac_uuid_map.get(d["source_facility_id"]) if d.get("source_facility_id") else None,
                    destination_facility_id=fac_uuid_map[d["destination_facility_id"]],
                    proposed_action=d["proposed_action"],
                    risk_level=d["risk_level"],
                    evidence_status=d["evidence_status"],
                    evidence_points=d["evidence_points"],
                    constraints_checked=d["constraints_checked"],
                    expected_operational_impact=d["expected_operational_impact"],
                    required_approval_role=d["required_approval_role"],
                    explainability=d.get("explainability"),
                    calculation_summary=d["calculation_summary"],
                    status=d["status"],
                    is_demo_data=True,
                )
            )

        for a in demo.list_audit_logs():
            db.add(
                AuditLog(
                    id=uuid.uuid5(uuid.NAMESPACE_DNS, f"medrelay.aud.{a['id']}"),
                    log_code=a["id"],
                    actor_name=a["actor_name"],
                    user_role=a["user_role"],
                    action=a["action"],
                    entity_type=a["entity_type"],
                    entity_id=a["entity_id"],
                    affected_facility=a["affected_facility"],
                    related_medicine=a["related_medicine"],
                    previous_values={"state": a["previous_state"]},
                    new_values={"state": a["new_state"]},
                    decision_reason=a["decision_reason"],
                    timestamp=datetime.fromisoformat(a["timestamp"].replace("Z", "+00:00")),
                    request_reference="SEED-DEMO-INIT",
                    is_demo_data=True,
                )
            )

        for n in demo.list_notifications():
            db.add(
                Notification(
                    id=uuid.uuid5(uuid.NAMESPACE_DNS, f"medrelay.notif.{n['id']}"),
                    notification_code=n["id"],
                    title=n["title"],
                    description=n["description"],
                    severity=n["severity"],
                    target_route=n["target_route"],
                    is_read=bool(n["read"]),
                    timestamp=datetime.fromisoformat(n["timestamp"].replace("Z", "+00:00")),
                    is_demo_data=True,
                )
            )

        db.commit()

    logger.info("Seeded PostgreSQL/SQLAlchemy database: 10 facilities, 30 medicines, 20 suppliers, 1000 batches, 90000 daily consumption rows.")
    return {
        "facilities": 10,
        "medicines": 30,
        "suppliers": 20,
        "inventory_batches": 1000,
        "daily_consumption": 90000,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed MedRelay AI PostgreSQL/Supabase database with synthetic demo data.")
    parser.add_argument("--reset", action="store_true", help="Clear existing demo records before seeding.")
    parser.add_argument("--database-url", type=str, default=None, help="Override DATABASE_URL from environment.")
    args = parser.parse_args()

    settings = get_settings()
    db_url = args.database_url or settings.DATABASE_URL
    engine = create_db_engine(db_url)
    summary = seed_database(engine, reset=args.reset, seed=settings.SYNTHETIC_RANDOM_SEED)
    print("Seed summary:", summary)


if __name__ == "__main__":
    main()

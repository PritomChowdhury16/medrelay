from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import os
from pathlib import Path
import uuid

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import numpy as np
import pytest
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.core.exceptions import BusinessValidationError, ConflictStateError
from app.data.seed_data import DEMO_REFERENCE_DATE
from app.db.models import (
    AuditLog,
    DailyConsumption,
    ExpiryAlert,
    Facility,
    InventoryBatch,
    Medicine,
    RedistributionRecommendation,
    RedistributionTransfer,
    SimulationRun,
    StockMovement,
    Supplier,
)
from app.db.seed_db import seed_database
from app.db.session import SessionLocal, check_database_connection, create_db_engine, get_engine
from app.dependencies import get_repository
from app.main import app
from app.repositories.sqlalchemy_repository import SqlAlchemyRepository
from app.schemas.redistribution import RedistributionCreateRequest
from app.schemas.operations import SimulationRequest
from app.services.audit_service import AuditService
from app.services.expiry_service import ExpiryService
from app.services.redistribution_service import RedistributionService
from app.services.simulation_service import SimulationService

BACKEND_DIR = Path(__file__).resolve().parents[1]
ALEMBIC_INI = BACKEND_DIR / "alembic.ini"

ADMIN_HEADERS = {"X-Demo-Role": "Admin", "X-Demo-User": "Dr. Elena Vance (Demo)"}
MANAGER_HEADERS = {"X-Demo-Role": "Facility Manager", "X-Demo-User": "Marcus Lin (Demo)"}
VIEWER_HEADERS = {"X-Demo-Role": "Viewer", "X-Demo-User": "Audit Viewer (Demo)"}


def _build_alembic_config(db_url: str) -> Config:
    cfg = Config(str(ALEMBIC_INI))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url.replace("%", "%%"))
    return cfg


@pytest.fixture()
def isolated_db_url(tmp_path: Path):
    """
    Uses TEST_DATABASE_URL if provided (e.g., PostgreSQL/Supabase test DB),
    otherwise creates an isolated temporary SQLite database migrated via Alembic.
    """
    override = os.getenv("TEST_DATABASE_URL", "").strip()
    if override:
        yield override
        return
    db_file = tmp_path / "medrelay_test.db"
    yield f"sqlite:///{db_file}"


@pytest.fixture()
def migrated_engine(isolated_db_url: str):
    cfg = _build_alembic_config(isolated_db_url)
    command.upgrade(cfg, "head")
    engine = create_db_engine(isolated_db_url)
    yield engine
    engine.dispose()


@pytest.fixture()
def seeded_repo_and_engine(migrated_engine):
    summary = seed_database(migrated_engine, reset=True, seed=20261206)
    repo = SqlAlchemyRepository(migrated_engine)
    return repo, migrated_engine, summary


# ---------------------------------------------------------------------------
# 1. Alembic migrations up & down
# ---------------------------------------------------------------------------
def test_alembic_migrations_upgrade_and_downgrade(isolated_db_url: str):
    cfg = _build_alembic_config(isolated_db_url)
    command.upgrade(cfg, "head")

    engine = create_db_engine(isolated_db_url)
    try:
        assert check_database_connection(engine) is True
        tables = set(inspect(engine).get_table_names())
        expected = {
            "facilities",
            "medicines",
            "inventory_batches",
            "stock_movements",
            "daily_consumption",
            "suppliers",
            "procurement_orders",
            "stockout_predictions",
            "expiry_alerts",
            "redistribution_recommendations",
            "redistribution_transfers",
            "simulation_runs",
            "profiles",
            "audit_logs",
            "decision_recommendations",
            "notifications",
            "alembic_version",
        }
        assert expected.issubset(tables)
    finally:
        engine.dispose()

    command.downgrade(cfg, "base")
    engine_after = create_db_engine(isolated_db_url)
    try:
        tables_after = set(inspect(engine_after).get_table_names())
        assert "facilities" not in tables_after
        assert "inventory_batches" not in tables_after
    finally:
        engine_after.dispose()


# ---------------------------------------------------------------------------
# 2. Creating catalog & inventory entities via ORM + SqlAlchemyRepository
# ---------------------------------------------------------------------------
def test_create_entities_and_repository_roundtrip(migrated_engine):
    with SessionLocal(engine=migrated_engine) as db:
        fac = Facility(
            facility_code="FAC-TST",
            facility_name="Test Regional Hospital",
            short_name="Test Regional",
            facility_type="Regional Hospital",
            region="North",
            address="100 Demo St",
            district="North",
            latitude=12.34,
            longitude=56.78,
            bed_capacity=200,
            cold_chain_capable=True,
            contact_information="Pharmacy Lead",
        )
        med = Medicine(
            medicine_code="MED-TST",
            medicine_name="Demo Amoxicillin 500mg",
            generic_name="Amoxicillin",
            category="Antibiotics",
            dosage_form="Capsule",
            strength="500mg",
            unit="capsules",
            storage_requirement="Room Temp",
            default_lead_time_days=5,
            safety_stock_days=10,
            minimum_shelf_life_days=7,
            unit_reference_cost=4.5,
            criticality="Essential",
            is_essential=True,
        )
        sup = Supplier(
            supplier_code="SUP-TST",
            supplier_name="Test Pharma Supply",
            region="North",
            contact_information="orders@test-pharma.invalid",
            address="Demo Industrial Zone",
            average_lead_time_days=5,
            reliability_score_pct=96,
            min_order_units=20,
            cold_chain_certified=True,
            contract_tier="Primary",
        )
        db.add_all([fac, med, sup])
        db.commit()

    repo = SqlAlchemyRepository(migrated_engine)
    assert repo.get_facility("FAC-TST")["name"] == "Test Regional Hospital"
    assert repo.get_medicine("MED-TST")["unit"] == "capsules"
    assert repo.get_supplier("SUP-TST")["reliability_score_pct"] == 96

    created = repo.add_batch(
        {
            "id": "BAT-TST-1",
            "batch_number": "LOT-TST-001",
            "medicine_id": "MED-TST",
            "facility_id": "FAC-TST",
            "available_quantity": 120,
            "manufacturing_date": "2026-06-01",
            "expiry_date": "2027-06-01",
            "received_date": "2026-12-01",
            "minimum_safety_stock": 25,
            "average_daily_consumption": 3.0,
            "lead_time_days": 5,
            "movements": [
                {
                    "id": "MOV-TST-1",
                    "date": "2026-12-01",
                    "type": "Received",
                    "quantity_delta": 120,
                    "note": "Initial receipt",
                }
            ],
        },
        np.full(90, 3.0, dtype=np.float32),
    )
    assert created["id"] == "BAT-TST-1"
    assert created["available_quantity"] == 120
    assert len(repo.get_consumption_series("BAT-TST-1")) == 90


# ---------------------------------------------------------------------------
# 3. Referential integrity, CHECK constraints, and UNIQUE constraints
# ---------------------------------------------------------------------------
def test_foreign_key_check_and_unique_constraints(migrated_engine):
    with SessionLocal(engine=migrated_engine) as db:
        fac = Facility(
            facility_code="FAC-1",
            facility_name="Facility One",
            short_name="Fac 1",
            facility_type="Clinic",
            region="Central",
            address="1 Road",
            district="Central",
            latitude=1.0,
            longitude=1.0,
            bed_capacity=50,
            cold_chain_capable=True,
            contact_information="Lead",
        )
        med = Medicine(
            medicine_code="MED-1",
            medicine_name="Demo Saline",
            generic_name="Sodium Chloride",
            category="IV Fluids",
            unit="bags",
            storage_requirement="Room Temp",
        )
        db.add_all([fac, med])
        db.commit()
        fac_id, med_id = fac.id, med.id

    # Invalid FK rejected
    with SessionLocal(engine=migrated_engine) as db:
        db.add(
            InventoryBatch(
                batch_code="BAT-BAD-FK",
                batch_number="LOT-BAD-FK",
                facility_id=uuid.uuid4(),
                medicine_id=med_id,
                quantity_received=10,
                available_quantity=10,
                manufacturing_date=date(2026, 1, 1),
                expiry_date=date(2027, 1, 1),
                minimum_safety_stock=2,
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

    # Negative available_quantity rejected
    with SessionLocal(engine=migrated_engine) as db:
        db.add(
            InventoryBatch(
                batch_code="BAT-NEG",
                batch_number="LOT-NEG",
                facility_id=fac_id,
                medicine_id=med_id,
                quantity_received=10,
                available_quantity=-5,
                manufacturing_date=date(2026, 1, 1),
                expiry_date=date(2027, 1, 1),
                minimum_safety_stock=2,
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

    # expiry_date <= manufacturing_date rejected
    with SessionLocal(engine=migrated_engine) as db:
        db.add(
            InventoryBatch(
                batch_code="BAT-BAD-DATE",
                batch_number="LOT-BAD-DATE",
                facility_id=fac_id,
                medicine_id=med_id,
                quantity_received=10,
                available_quantity=10,
                manufacturing_date=date(2026, 6, 1),
                expiry_date=date(2026, 6, 1),
                minimum_safety_stock=2,
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

    # Valid batch for unique index checks
    with SessionLocal(engine=migrated_engine) as db:
        batch = InventoryBatch(
            batch_code="BAT-OK",
            batch_number="LOT-OK",
            facility_id=fac_id,
            medicine_id=med_id,
            quantity_received=20,
            available_quantity=20,
            manufacturing_date=date(2026, 1, 1),
            expiry_date=date(2027, 1, 1),
            minimum_safety_stock=5,
        )
        db.add(batch)
        db.commit()
        batch_id = batch.id

        # Same source & destination facility rejected on redistribution_recommendations
        db.add(
            RedistributionRecommendation(
                recommendation_code="RED-BAD-SELF",
                medicine_id=med_id,
                source_facility_id=fac_id,
                destination_facility_id=fac_id,
                source_batch_id=batch_id,
                proposed_quantity=5,
                source_stock_before=20,
                source_stock_after=15,
                source_safety_stock=5,
                destination_stock_before=0,
                destination_stock_after=5,
                expected_benefit="Invalid",
                recommendation_reason="Invalid",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

    # Duplicate daily_consumption (facility_id, medicine_id, consumption_date) rejected
    with SessionLocal(engine=migrated_engine) as db:
        db.add(
            DailyConsumption(
                facility_id=fac_id,
                medicine_id=med_id,
                consumption_date=date(2026, 12, 1),
                quantity_consumed=4.0,
            )
        )
        db.commit()
        db.add(
            DailyConsumption(
                facility_id=fac_id,
                medicine_id=med_id,
                consumption_date=date(2026, 12, 1),
                quantity_consumed=7.0,
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

    # Duplicate active expiry_alert rejected, resolved alert allows new active alert
    with SessionLocal(engine=migrated_engine) as db:
        batch_id = db.scalar(select(InventoryBatch.id).where(InventoryBatch.batch_code == "BAT-OK"))
        assert batch_id is not None
        alert1 = ExpiryAlert(
            inventory_batch_id=batch_id,
            alert_type="CRITICAL_30D",
            days_until_expiry=15,
            quantity_at_risk=20,
            risk_status="Expiring Soon",
            resolved_at=None,
        )
        db.add(alert1)
        db.commit()

        db.add(
            ExpiryAlert(
                inventory_batch_id=batch_id,
                alert_type="CRITICAL_30D",
                days_until_expiry=14,
                quantity_at_risk=20,
                risk_status="Expiring Soon",
                resolved_at=None,
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        # Resolve first alert -> second active alert succeeds
        existing = db.scalar(select(ExpiryAlert).where(ExpiryAlert.inventory_batch_id == batch_id))
        assert existing is not None
        existing.resolved_at = datetime.now(timezone.utc)
        db.commit()

        db.add(
            ExpiryAlert(
                inventory_batch_id=batch_id,
                alert_type="CRITICAL_30D",
                days_until_expiry=14,
                quantity_at_risk=20,
                risk_status="Expiring Soon",
                resolved_at=None,
            )
        )
        db.commit()


# ---------------------------------------------------------------------------
# 4. Deterministic seeding scale (10 / 30 / 20 / 1,000 / 90,000) & Medicine X
# ---------------------------------------------------------------------------
def test_deterministic_seed_counts_and_medicine_x(seeded_repo_and_engine):
    repo, engine, summary = seeded_repo_and_engine
    assert summary == {
        "facilities": 10,
        "medicines": 30,
        "suppliers": 20,
        "inventory_batches": 1000,
        "daily_consumption": 90000,
    }

    with SessionLocal(engine=engine) as db:
        assert db.scalar(select(func.count(Facility.id))) == 10
        assert db.scalar(select(func.count(Medicine.id))) == 30
        assert db.scalar(select(func.count(Supplier.id))) == 20
        assert db.scalar(select(func.count(InventoryBatch.id))) == 1000
        assert db.scalar(select(func.count(DailyConsumption.id))) == 90000

    # Verify Medicine X scenario
    b1 = repo.get_batch("BAT-1001")
    b2 = repo.get_batch("BAT-1002")
    b3 = repo.get_batch("BAT-1003")
    assert b1 and b1["facility_id"] == "FAC-A" and b1["available_quantity"] == 5
    assert b2 and b2["facility_id"] == "FAC-B" and b2["available_quantity"] == 100
    assert b3 and b3["facility_id"] == "FAC-C" and b3["available_quantity"] == 20


# ---------------------------------------------------------------------------
# 5. Expired stock exclusion & FEFO ordering
# ---------------------------------------------------------------------------
def test_expired_stock_exclusion_and_fefo_ranking(seeded_repo_and_engine):
    repo, engine, _ = seeded_repo_and_engine
    expiry_svc = ExpiryService(repo)
    alerts = expiry_svc.list_expiry_alerts(within_days=60, limit=500)
    assert len(alerts) > 5
    assert [a["days_until_expiry"] for a in alerts] == sorted(a["days_until_expiry"] for a in alerts)

    expired = [a for a in alerts if a["days_until_expiry"] < 0]
    assert len(expired) >= 1
    assert all(a["transfer_eligible"] is False and a["fefo_priority_rank"] is None for a in expired)

    # SQL usable vs expired exclusion check
    ref_date = date.fromisoformat(DEMO_REFERENCE_DATE)
    with SessionLocal(engine=engine) as db:
        usable_sum = db.scalar(
            select(func.coalesce(func.sum(InventoryBatch.available_quantity), 0)).where(
                InventoryBatch.expiry_date >= ref_date
            )
        )
        expired_sum = db.scalar(
            select(func.coalesce(func.sum(InventoryBatch.available_quantity), 0)).where(
                InventoryBatch.expiry_date < ref_date
            )
        )
        total_sum = db.scalar(select(func.coalesce(func.sum(InventoryBatch.available_quantity), 0)))
        assert expired_sum > 0
        assert usable_sum + expired_sum == total_sum


# ---------------------------------------------------------------------------
# 6. Atomic 10-step redistribution transfer, duplicate block, & rollback
# ---------------------------------------------------------------------------
def test_redistribution_atomic_transfer_and_rollback(seeded_repo_and_engine, monkeypatch):
    repo, engine, _ = seeded_repo_and_engine
    audit = AuditService(repo)
    red_svc = RedistributionService(repo, audit)

    # Expired batch BAT-1019 must be blocked
    with pytest.raises(BusinessValidationError):
        red_svc.create_manual_proposal(
            RedistributionCreateRequest(
                medicine_id="MED-015",
                batch_id="BAT-1019",
                source_facility_id="FAC-F",
                destination_facility_id="FAC-A",
                proposed_quantity=5,
            ),
            actor=type("Actor", (), {"name": "Admin", "role": type("R", (), {"value": "Admin"})()})(),
        )

    actor = type("Actor", (), {"name": "Dr. Elena Vance (Demo)", "role": type("R", (), {"value": "Admin"})()})()

    # Step 1: Approve RED-2026-001 (stock does not move yet)
    approved = red_svc.approve_proposal("RED-2026-001", actor=actor, reason="Approved for dispatch")
    assert approved["status"] == "Approved"
    assert repo.get_batch("BAT-1002")["available_quantity"] == 100
    assert repo.get_batch("BAT-1001")["available_quantity"] == 5

    # Simulate mid-transaction failure right before commit -> full rollback verified
    import app.repositories.sqlalchemy_repository as sa_repo_mod

    def _fail_audit_log(*args, **kwargs):
        raise RuntimeError("Simulated DB crash before commit")

    monkeypatch.setattr(sa_repo_mod, "AuditLog", _fail_audit_log)
    with pytest.raises(RuntimeError, match="Simulated DB crash"):
        red_svc.complete_proposal("RED-2026-001", actor=actor, reason="Should roll back")

    monkeypatch.undo()

    # After rollback: quantities, proposal status, and transfer count must be untouched
    assert repo.get_batch("BAT-1002")["available_quantity"] == 100
    assert repo.get_batch("BAT-1001")["available_quantity"] == 5
    assert repo.get_proposal("RED-2026-001")["status"] == "Approved"
    with SessionLocal(engine=engine) as db:
        assert db.scalar(select(func.count(RedistributionTransfer.id))) == 0

    # Now execute real completion -> atomic update succeeds
    completed = red_svc.complete_proposal("RED-2026-001", actor=actor, reason="Courier verified")
    assert completed["status"] == "Completed"
    assert repo.get_batch("BAT-1002")["available_quantity"] == 65
    assert repo.get_batch("BAT-1001")["available_quantity"] == 40

    with SessionLocal(engine=engine) as db:
        assert db.scalar(select(func.count(RedistributionTransfer.id))) == 1
        movements = db.scalars(select(StockMovement).where(StockMovement.movement_type.in_(["Transfer Out", "Transfer In"]))).all()
        assert len(movements) == 2
        audit_row = db.scalar(select(AuditLog).where(AuditLog.entity_id == "RED-2026-001"))
        assert audit_row is not None

    # Duplicate completion blocked
    with pytest.raises(ConflictStateError):
        red_svc.complete_proposal("RED-2026-001", actor=actor, reason="Duplicate attempt")


# ---------------------------------------------------------------------------
# 7. Simulation isolation persists simulation_runs without mutating inventory
# ---------------------------------------------------------------------------
def test_simulation_isolation_persists_run_only(seeded_repo_and_engine):
    repo, engine, _ = seeded_repo_and_engine
    sim_svc = SimulationService(repo, AuditService(repo))
    actor = type("Actor", (), {"name": "Audit Viewer (Demo)", "role": type("R", (), {"value": "Viewer"})()})()

    before_src = repo.get_batch("BAT-1001")["available_quantity"]
    result = sim_svc.run_simulation(
        SimulationRequest(
            medicine_id="MED-X01",
            facility_id="FAC-A",
            demand_increase_pct=60,
            supplier_delay_days=5,
            consumption_multiplier=1.4,
            redistribution_enabled=True,
        ),
        actor=actor,
    )
    assert result["is_simulated"] is True
    assert result["inventory_modified"] is False
    assert repo.get_batch("BAT-1001")["available_quantity"] == before_src

    with SessionLocal(engine=engine) as db:
        assert db.scalar(select(func.count(SimulationRun.id))) == 1


# ---------------------------------------------------------------------------
# 8. Supabase SQL / RLS artifact verification
# ---------------------------------------------------------------------------
def test_supabase_rls_and_sql_artifacts_coverage():
    rls_sql = (BACKEND_DIR / "supabase" / "rls_policies.sql").read_text(encoding="utf-8")
    schema_sql = (BACKEND_DIR / "supabase" / "schema.sql").read_text(encoding="utf-8")
    views_sql = (BACKEND_DIR / "supabase" / "views.sql").read_text(encoding="utf-8")

    expected_tables = [
        "facilities",
        "medicines",
        "inventory_batches",
        "stock_movements",
        "daily_consumption",
        "suppliers",
        "procurement_orders",
        "stockout_predictions",
        "expiry_alerts",
        "redistribution_recommendations",
        "redistribution_transfers",
        "simulation_runs",
        "profiles",
        "audit_logs",
        "decision_recommendations",
        "notifications",
    ]
    for table in expected_tables:
        assert f"CREATE TABLE IF NOT EXISTS {table}" in schema_sql
        assert f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;" in rls_sql

    assert "prevent_profile_privilege_escalation" in rls_sql
    assert "CREATE POLICY audit_logs_select_all ON audit_logs" in rls_sql
    assert "FOR UPDATE ON audit_logs" not in rls_sql
    assert "FOR DELETE ON audit_logs" not in rls_sql
    assert "v_facility_usable_inventory" in views_sql
    assert "v_near_expiry_inventory" in views_sql


# ---------------------------------------------------------------------------
# 9. End-to-end FastAPI TestClient running in database repository mode
# ---------------------------------------------------------------------------
def test_fastapi_endpoints_with_sqlalchemy_repository(isolated_db_url: str, monkeypatch):
    cfg = _build_alembic_config(isolated_db_url)
    command.upgrade(cfg, "head")
    eng = create_db_engine(isolated_db_url)
    seed_database(eng, reset=True, seed=20261206)
    eng.dispose()

    monkeypatch.setenv("REPOSITORY_BACKEND", "database")
    monkeypatch.setenv("DATABASE_URL", isolated_db_url)
    monkeypatch.setenv("DEMO_AUTH_ENABLED", "true")
    monkeypatch.setenv("REQUIRE_AUTH", "false")
    get_settings.cache_clear()
    get_engine.cache_clear()
    get_repository.cache_clear()

    try:
        client = TestClient(app)

        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["repository_mode"].startswith("sqlalchemy-")

        summary = client.get("/api/v1/dashboard/summary", headers=VIEWER_HEADERS)
        assert summary.status_code == 200
        data = summary.json()["data"]
        assert data["total_facilities"] == 10
        assert data["total_medicines"] == 30
        assert data["total_batches"] == 1000

        inv = client.get("/api/v1/inventory?page=1&page_size=10", headers=VIEWER_HEADERS)
        assert inv.status_code == 200
        assert inv.json()["total"] == 1000
        assert len(inv.json()["items"]) == 10

        preds = client.get("/api/v1/predictions/stockout?medicine_id=MED-X01", headers=VIEWER_HEADERS)
        assert preds.status_code == 200
        assert len(preds.json()["data"]) >= 3

        exp = client.get("/api/v1/expiry/alerts?within_days=60", headers=VIEWER_HEADERS)
        assert exp.status_code == 200
        assert len(exp.json()["data"]) >= 5

        proc = client.get("/api/v1/procurement/recommendations", headers=VIEWER_HEADERS)
        assert proc.status_code == 200
        med_x_plan = next(p for p in proc.json()["data"] if p["medicine_id"] == "MED-X01" and p["facility_id"] == "FAC-A")
        assert med_x_plan["required_quantity"] == 60

        sim = client.post(
            "/api/v1/simulator/run",
            json={"medicine_id": "MED-X01", "facility_id": "FAC-A", "demand_increase_pct": 50},
            headers=VIEWER_HEADERS,
        )
        assert sim.status_code == 200
        assert sim.json()["data"]["inventory_modified"] is False

        # Approve & complete transfer via HTTP API against DB
        app_res = client.post("/api/v1/redistribution/RED-2026-001/approve", headers=ADMIN_HEADERS)
        assert app_res.status_code == 200
        comp_res = client.post("/api/v1/redistribution/RED-2026-001/complete", headers=MANAGER_HEADERS)
        assert comp_res.status_code == 200
        assert client.get("/api/v1/inventory/BAT-1002", headers=VIEWER_HEADERS).json()["data"]["available_quantity"] == 65
        assert client.get("/api/v1/inventory/BAT-1001", headers=VIEWER_HEADERS).json()["data"]["available_quantity"] == 40

        audit_res = client.get("/api/v1/audit/logs", headers=VIEWER_HEADERS)
        assert audit_res.status_code == 200
        assert any(log["entity_id"] == "RED-2026-001" for log in audit_res.json()["data"])
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
        get_engine.cache_clear()
        get_repository.cache_clear()


# ---------------------------------------------------------------------------
# 10. Supabase URI normalization & safe non-destructive setup verification
# ---------------------------------------------------------------------------
def test_supabase_url_normalization_and_setup_safety(isolated_db_url: str, monkeypatch):
    from app.db.session import normalize_database_url
    from app.db.supabase_setup import run_supabase_setup, verify_schema_objects

    # Never alter local sqlite URLs; normalize postgres:// / postgresql:// and enforce sslmode=require on Supabase
    assert normalize_database_url("sqlite:///test.db") == "sqlite:///test.db"
    norm = normalize_database_url("postgresql://postgres.ref:pw@aws-0-us-east-1.pooler.supabase.com:6543/postgres")
    assert norm == "postgresql+psycopg2://postgres.ref:pw@aws-0-us-east-1.pooler.supabase.com:6543/postgres?sslmode=require"
    assert normalize_database_url("postgres://user:pw@db.xyz.supabase.co:5432/postgres?sslmode=verify-full") == (
        "postgresql+psycopg2://user:pw@db.xyz.supabase.co:5432/postgres?sslmode=verify-full"
    )

    # Missing DATABASE_URL exits cleanly with code 1 without exposing secrets
    monkeypatch.setenv("DATABASE_URL", "")
    get_settings.cache_clear()
    try:
        assert run_supabase_setup() == 1
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()

    # Empty isolated DB runs migration + empty-only seed, and second run does NOT reset/overwrite
    monkeypatch.setenv("DATABASE_URL", isolated_db_url)
    get_settings.cache_clear()
    try:
        assert run_supabase_setup() == 0
        eng = create_db_engine(isolated_db_url)
        try:
            assert verify_schema_objects(eng)["missing_tables"] == []
            with SessionLocal(engine=eng) as db:
                assert db.scalar(select(func.count(Facility.id))) == 10
        finally:
            eng.dispose()

        # Second invocation skips seeding safely
        assert run_supabase_setup() == 0
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()

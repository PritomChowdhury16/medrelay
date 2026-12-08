from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import uuid

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest

from app.config import get_settings
from app.db.seed_db import seed_database
from app.db.session import create_db_engine
from app.dependencies import get_repository, reset_repository
from app.main import app

BACKEND_DIR = Path(__file__).resolve().parents[1]
ALEMBIC_INI = BACKEND_DIR / "alembic.ini"


def _build_alembic_config(db_url: str) -> Config:
    cfg = Config(str(ALEMBIC_INI))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url.replace("%", "%%"))
    return cfg


def _register_verify_login(client: TestClient, *, email: str, password: str, full_name: str):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )
    assert reg.status_code == 201, reg.text
    data = reg.json()["data"]
    token = data["preview_verification_token"]
    ver = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert ver.status_code == 200, ver.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    return data["user"]["id"], {"Authorization": f"Bearer {login.json()['data']['access_token']}"}


@pytest.fixture()
def qa_db_client(monkeypatch, tmp_path: Path):
    db_file = tmp_path / "medrelay_qa_regression.db"
    db_url = f"sqlite:///{db_file}"
    cfg = _build_alembic_config(db_url)
    command.upgrade(cfg, "head")
    engine = create_db_engine(db_url)
    seed_database(engine, reset=True, seed=20261206)
    engine.dispose()

    monkeypatch.setenv("REPOSITORY_BACKEND", "database")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("REQUIRE_AUTH", "true")
    monkeypatch.setenv("DEMO_AUTH_ENABLED", "false")
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("AUTH_JWT_SECRET", "qa-regression-test-signing-secret-32c")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    get_settings.cache_clear()
    reset_repository()
    with TestClient(app) as client:
        yield client
    get_repository.cache_clear()
    monkeypatch.undo()
    get_settings.cache_clear()


# ---------------------------------------------------------------------------
# BUG-1 Regression: Redistribution generate endpoint & facility scoping
# ---------------------------------------------------------------------------
def test_bug1_redistribution_generate_with_facility_id_and_scope(qa_db_client: TestClient):
    _, viewer_headers = _register_verify_login(
        qa_db_client, email="qa.viewer@clinic.invalid", password="StrongPassword1!", full_name="QA Viewer"
    )
    mgr_id, mgr_headers = _register_verify_login(
        qa_db_client, email="qa.mgr@clinic.invalid", password="StrongPassword1!", full_name="QA Manager"
    )
    admin_id, _ = _register_verify_login(
        qa_db_client, email="qa.admin@clinic.invalid", password="StrongPassword1!", full_name="QA Admin"
    )

    repo = get_repository()
    repo.update_profile_fields(admin_id, {"role": "Admin"})
    repo.update_profile_fields(mgr_id, {"role": "Facility Manager", "assigned_facility_id": "FAC-A"})

    # Viewer forbidden
    res_viewer = qa_db_client.post(
        "/api/v1/redistribution/recommendations/generate",
        json={"facility_id": "FAC-A", "min_remaining_shelf_life_days": 7},
        headers=viewer_headers,
    )
    assert res_viewer.status_code == 403

    # Scoped Facility Manager (FAC-A) blocked from generating for FAC-B
    res_wrong_fac = qa_db_client.post(
        "/api/v1/redistribution/recommendations/generate",
        json={"facility_id": "FAC-B", "min_remaining_shelf_life_days": 7},
        headers=mgr_headers,
    )
    assert res_wrong_fac.status_code == 403

    # Scoped Facility Manager (FAC-A) generating for FAC-A succeeds (previously crashed 500 AttributeError)
    res_ok = qa_db_client.post(
        "/api/v1/redistribution/recommendations/generate",
        json={"facility_id": "FAC-A", "min_remaining_shelf_life_days": 7},
        headers=mgr_headers,
    )
    assert res_ok.status_code == 200, res_ok.text
    data = res_ok.json()["data"]
    assert isinstance(data, list)
    for prop in data:
        assert "FAC-A" in (prop["source_facility_id"], prop["destination_facility_id"])

    # Invalid facility_id returns clean 404 (with admin login)
    admin_login = qa_db_client.post(
        "/api/v1/auth/login",
        json={"email": "qa.admin@clinic.invalid", "password": "StrongPassword1!"},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['data']['access_token']}"}
    res_404 = qa_db_client.post(
        "/api/v1/redistribution/recommendations/generate",
        json={"facility_id": "FAC-UNKNOWN", "min_remaining_shelf_life_days": 7},
        headers=admin_headers,
    )
    assert res_404.status_code == 404


# ---------------------------------------------------------------------------
# BUG-2 Regression: Inventory date validation vs CHECK (expiry_date > manufacturing_date)
# ---------------------------------------------------------------------------
def test_bug2_inventory_date_validation_prevents_500_integrity_error(qa_db_client: TestClient):
    admin_id, admin_headers = _register_verify_login(
        qa_db_client, email="inv.admin@clinic.invalid", password="StrongPassword1!", full_name="Inv Admin"
    )
    get_repository().update_profile_fields(admin_id, {"role": "Admin"})

    # Equal manufacturing_date and expiry_date must return clean 400 (never 500 IntegrityError)
    res_equal = qa_db_client.post(
        "/api/v1/inventory",
        headers=admin_headers,
        json={
            "medicine_id": "MED-X01",
            "facility_id": "FAC-A",
            "batch_number": "QA-EQ-DATE",
            "available_quantity": 25,
            "manufacturing_date": "2026-12-06",
            "expiry_date": "2026-12-06",
            "minimum_safety_stock": 10,
            "average_daily_consumption": 1.5,
            "lead_time_days": 5,
        },
    )
    assert res_equal.status_code == 400
    assert res_equal.json()["error_code"] == "VALIDATION_ERROR"

    # Create a valid batch, then try updating expiry_date <= manufacturing_date
    res_created = qa_db_client.post(
        "/api/v1/inventory",
        headers=admin_headers,
        json={
            "medicine_id": "MED-X01",
            "facility_id": "FAC-A",
            "batch_number": "QA-VALID-01",
            "available_quantity": 25,
            "manufacturing_date": "2026-10-01",
            "expiry_date": "2027-10-01",
            "minimum_safety_stock": 10,
            "average_daily_consumption": 1.5,
            "lead_time_days": 5,
        },
    )
    assert res_created.status_code == 201, res_created.text
    batch_id = res_created.json()["data"]["id"]

    res_patch_equal = qa_db_client.patch(
        f"/api/v1/inventory/{batch_id}",
        headers=admin_headers,
        json={"expiry_date": "2026-10-01"},
    )
    assert res_patch_equal.status_code == 400
    assert res_patch_equal.json()["error_code"] == "VALIDATION_ERROR"

    res_patch_before = qa_db_client.patch(
        f"/api/v1/inventory/{batch_id}",
        headers=admin_headers,
        json={"expiry_date": "2026-09-01"},
    )
    assert res_patch_before.status_code == 400


# ---------------------------------------------------------------------------
# BUG-3 Regression: Procurement status validation prevents 500 IntegrityError
# ---------------------------------------------------------------------------
def test_bug3_procurement_status_validation_prevents_500(qa_db_client: TestClient):
    admin_id, admin_headers = _register_verify_login(
        qa_db_client, email="proc.admin@clinic.invalid", password="StrongPassword1!", full_name="Proc Admin"
    )
    get_repository().update_profile_fields(admin_id, {"role": "Admin"})

    plans = qa_db_client.get("/api/v1/procurement/recommendations", headers=admin_headers).json()["data"]
    plan_id = plans[0]["id"]

    bad_status = qa_db_client.patch(
        f"/api/v1/procurement/recommendations/{plan_id}",
        headers=admin_headers,
        json={"status": "BogusInvalidStatus"},
    )
    assert bad_status.status_code == 400
    assert bad_status.json()["error_code"] == "INVALID_PROCUREMENT_STATUS"

    ok_draft = qa_db_client.patch(
        f"/api/v1/procurement/recommendations/{plan_id}",
        headers=admin_headers,
        json={"status": "Draft Order"},
    )
    assert ok_draft.status_code == 200
    assert ok_draft.json()["data"]["status"] == "Draft Order"

    ok_approve = qa_db_client.patch(
        f"/api/v1/procurement/recommendations/{plan_id}",
        headers=admin_headers,
        json={"status": "Approved"},
    )
    assert ok_approve.status_code == 200
    assert ok_approve.json()["data"]["status"] == "Approved"


# ---------------------------------------------------------------------------
# Comprehensive RBAC Matrix + Last Admin Guard + Disabled Account + Secret Redaction
# ---------------------------------------------------------------------------
def test_comprehensive_rbac_matrix_and_security_guards(qa_db_client: TestClient):
    viewer_id, viewer_headers = _register_verify_login(
        qa_db_client, email="matrix.viewer@clinic.invalid", password="StrongPassword1!", full_name="Matrix Viewer"
    )
    mgr_id, _ = _register_verify_login(
        qa_db_client, email="matrix.mgr@clinic.invalid", password="StrongPassword1!", full_name="Matrix Mgr"
    )
    admin_id, admin_headers = _register_verify_login(
        qa_db_client, email="matrix.admin@clinic.invalid", password="StrongPassword1!", full_name="Matrix Admin"
    )
    repo = get_repository()
    repo.update_profile_fields(admin_id, {"role": "Admin"})
    repo.update_profile_fields(mgr_id, {"role": "Facility Manager", "assigned_facility_id": "FAC-A"})

    mgr_login = qa_db_client.post(
        "/api/v1/auth/login",
        json={"email": "matrix.mgr@clinic.invalid", "password": "StrongPassword1!"},
    )
    mgr_headers = {"Authorization": f"Bearer {mgr_login.json()['data']['access_token']}"}

    # Viewer denied across all operational mutation routes
    viewer_blocked_calls = [
        ("POST", "/api/v1/inventory/BAT-1001/adjust", {"quantity_delta": 1, "reason": "Test"}),
        ("PATCH", "/api/v1/inventory/BAT-1001", {"available_quantity": 10}),
        ("DELETE", "/api/v1/inventory/BAT-1001", None),
        ("POST", "/api/v1/redistribution/RED-2026-001/approve", {}),
        ("POST", "/api/v1/redistribution/RED-2026-001/reject", {}),
        ("POST", "/api/v1/redistribution/RED-2026-001/complete", {}),
        ("PATCH", "/api/v1/procurement/recommendations/PROC-001", {"status": "Approved"}),
        ("POST", "/api/v1/decisions/DEC-2026-001/action", {"status": "Approved"}),
        ("POST", "/api/v1/notifications/read-all", None),
        ("POST", "/api/v1/demo/reset", None),
        ("GET", "/api/v1/admin/users", None),
    ]
    for method, path, body in viewer_blocked_calls:
        resp = qa_db_client.request(method, path, json=body, headers=viewer_headers)
        assert resp.status_code == 403, (method, path, resp.status_code, resp.text)

    # Scoped Facility Manager (FAC-A) denied mutations on FAC-B batch BAT-1002
    assert (
        qa_db_client.patch(
            "/api/v1/inventory/BAT-1002",
            headers=mgr_headers,
            json={"available_quantity": 95},
        ).status_code
        == 403
    )
    assert (
        qa_db_client.post(
            "/api/v1/inventory/BAT-1002/adjust",
            headers=mgr_headers,
            json={"quantity_delta": -1, "reason": "Cross facility test"},
        ).status_code
        == 403
    )

    # Admins cannot deactivate their own active account (409)
    self_deactivate = qa_db_client.patch(
        f"/api/v1/admin/users/{admin_id}/role",
        headers=admin_headers,
        json={"role": "Admin", "is_active": False},
    )
    assert self_deactivate.status_code == 409

    # Demote other seeded active Admin profiles so admin_id is the sole active Admin
    for profile in repo.list_profiles():
        if profile["id"] != admin_id and profile.get("role") == "Admin":
            repo.update_profile_fields(profile["id"], {"role": "Viewer"})

    # Last Admin self-demotion must be blocked with 409 Conflict
    last_admin_demote = qa_db_client.patch(
        f"/api/v1/admin/users/{admin_id}/role",
        headers=admin_headers,
        json={"role": "Viewer"},
    )
    assert last_admin_demote.status_code == 409
    assert last_admin_demote.json()["error_code"] == "LAST_ADMIN_PROTECTED"

    # Disabled account cannot access protected routes or log in
    repo.update_profile_fields(viewer_id, {"is_active": False})
    disabled_me = qa_db_client.get("/api/v1/auth/me", headers=viewer_headers)
    assert disabled_me.status_code == 403
    assert disabled_me.json()["error_code"] == "ACCOUNT_DISABLED"

    # Public config and health endpoints must never expose secrets or hashes
    cfg_text = qa_db_client.get("/api/v1/auth/config").text
    assert "qa-regression-test-signing-secret" not in cfg_text
    assert "service_role" not in cfg_text
    me_text = qa_db_client.get("/api/v1/auth/me", headers=admin_headers).text
    assert "password_hash" not in me_text
    assert "scrypt$" not in me_text


# ---------------------------------------------------------------------------
# Simulator extreme bounds & non-mutation check
# ---------------------------------------------------------------------------
def test_simulator_extreme_inputs_non_mutating(qa_db_client: TestClient):
    _, viewer_headers = _register_verify_login(
        qa_db_client, email="sim.viewer@clinic.invalid", password="StrongPassword1!", full_name="Sim Viewer"
    )
    before_summary = qa_db_client.get("/api/v1/dashboard/summary", headers=viewer_headers).json()["data"]

    extreme_sim = qa_db_client.post(
        "/api/v1/simulator/run",
        headers=viewer_headers,
        json={
            "medicine_id": "MED-X01",
            "facility_id": "FAC-A",
            "demand_increase_pct": 300.0,
            "supplier_delay_days": 60,
            "consumption_multiplier": 5.0,
            "incoming_supply_reduction_pct": 100.0,
            "starting_inventory_override": 0,
            "redistribution_enabled": False,
            "sudden_spike_day": 1,
        },
    )
    assert extreme_sim.status_code == 200, extreme_sim.text
    sim_data = extreme_sim.json()["data"]
    assert sim_data["is_simulated"] is True
    assert sim_data["inventory_modified"] is False
    assert sim_data["shortage_risk_without"] == "Critical"
    assert len(sim_data["timeline"]) == 31

    after_summary = qa_db_client.get("/api/v1/dashboard/summary", headers=viewer_headers).json()["data"]
    assert after_summary["total_available_stock"] == before_summary["total_available_stock"]
    assert after_summary["total_batches"] == before_summary["total_batches"]

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import uuid

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import jwt
import pytest

from app.config import get_settings
from app.core.security import verify_password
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


def _register_and_verify(client: TestClient, *, email: str, password: str, full_name: str):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )
    assert reg.status_code == 201, reg.text
    reg_body = reg.json()["data"]
    assert reg_body["user"]["role"] == "Viewer"
    assert reg_body["user"]["email_verified"] is False
    token = reg_body["preview_verification_token"]
    assert token

    ver = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert ver.status_code == 200, ver.text
    assert ver.json()["data"]["email_verified"] is True
    return reg_body["user"]["id"], token


def _login_bearer(client: TestClient, *, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def demo_auth_client(monkeypatch):
    monkeypatch.setenv("REPOSITORY_BACKEND", "demo")
    monkeypatch.setenv("REQUIRE_AUTH", "true")
    monkeypatch.setenv("DEMO_AUTH_ENABLED", "false")
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("AUTH_JWT_SECRET", "test-only-local-signing-secret-32-chars")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    get_settings.cache_clear()
    reset_repository()
    with TestClient(app) as client:
        yield client
    get_repository.cache_clear()
    monkeypatch.undo()
    get_settings.cache_clear()


@pytest.fixture()
def db_auth_client(monkeypatch, tmp_path: Path):
    db_file = tmp_path / "medrelay_auth_test.db"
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
    monkeypatch.setenv("AUTH_JWT_SECRET", "test-only-db-signing-secret-32-chars")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    get_settings.cache_clear()
    reset_repository()
    with TestClient(app) as client:
        yield client
    get_repository.cache_clear()
    monkeypatch.undo()
    get_settings.cache_clear()


def test_unauthenticated_and_spoofed_demo_headers_rejected(demo_auth_client: TestClient):
    for path in (
        "/api/v1/dashboard/summary",
        "/api/v1/inventory",
        "/api/v1/auth/me",
        "/api/v1/admin/users",
    ):
        res = demo_auth_client.get(path)
        assert res.status_code == 401, (path, res.text)

        # Spoofed legacy demo headers must be ignored and rejected when REQUIRE_AUTH=true
        spoofed = demo_auth_client.get(
            path,
            headers={"X-Demo-Role": "Admin", "X-Demo-User": "Attacker"},
        )
        assert spoofed.status_code == 401, (path, spoofed.text)

    # Forged / invalid JWT rejected
    bad_jwt = demo_auth_client.get(
        "/api/v1/dashboard/summary",
        headers={"Authorization": "Bearer not.a.valid.jwt"},
    )
    assert bad_jwt.status_code == 401

    # Expired JWT rejected
    now = datetime.now(timezone.utc)
    expired_token = jwt.encode(
        {
            "sub": "prof-admin-01",
            "email": "admin@medrelay.local",
            "type": "access",
            "iss": "medrelay-local",
            "aud": "medrelay-api",
            "iat": int((now - timedelta(hours=2)).timestamp()),
            "exp": int((now - timedelta(minutes=10)).timestamp()),
        },
        "test-only-local-signing-secret-32-chars",
        algorithm="HS256",
    )
    exp_res = demo_auth_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert exp_res.status_code == 401


def test_registration_viewer_default_and_privilege_escalation_blocked(db_auth_client: TestClient):
    # Attempting to self-assign Admin in registration payload is rejected (422 extra="forbid")
    evil_reg = db_auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@hospital.org",
            "password": "StrongPassword1!",
            "full_name": "Evil User",
            "role": "Admin",
        },
    )
    assert evil_reg.status_code == 422

    # Legitimate registration always produces Viewer and stores salted scrypt hash
    user_id, verify_token = _register_and_verify(
        db_auth_client,
        email="nurse.lee@hospital.org",
        password="StrongPassword1!",
        full_name="Nurse Lee",
    )

    repo = get_repository()
    stored = repo.get_profile_by_id(user_id)
    assert stored is not None
    assert stored["role"] == "Viewer"
    assert stored["password_hash"] is not None
    assert stored["password_hash"].startswith("scrypt$")
    assert stored["password_hash"] != "StrongPassword1!"
    assert verify_password("StrongPassword1!", stored["password_hash"])

    # Single-use verification token cannot be reused
    reused = db_auth_client.post("/api/v1/auth/verify-email", json={"token": verify_token})
    assert reused.status_code == 400


def test_email_verification_required_session_refresh_logout_and_password_reset(db_auth_client: TestClient):
    reg = db_auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "pharmacist@hospital.org",
            "password": "InitialPassword1!",
            "full_name": "Samira Khan",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["data"]["preview_verification_token"]

    # Unverified user cannot log in
    unverified_login = db_auth_client.post(
        "/api/v1/auth/login",
        json={"email": "pharmacist@hospital.org", "password": "InitialPassword1!"},
    )
    assert unverified_login.status_code == 403
    assert unverified_login.json()["error_code"] == "EMAIL_NOT_VERIFIED"

    # Verify email and sign in
    assert db_auth_client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    login_res = db_auth_client.post(
        "/api/v1/auth/login",
        json={"email": "pharmacist@hospital.org", "password": "InitialPassword1!"},
    )
    assert login_res.status_code == 200
    assert "medrelay_refresh" in db_auth_client.cookies

    # Session persistence via HttpOnly refresh cookie
    refresh_res = db_auth_client.post("/api/v1/auth/refresh")
    assert refresh_res.status_code == 200
    refreshed_token = refresh_res.json()["data"]["access_token"]
    me_res = db_auth_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {refreshed_token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["data"]["email"] == "pharmacist@hospital.org"

    # Logout clears refresh cookie -> subsequent refresh fails
    logout_res = db_auth_client.post("/api/v1/auth/logout")
    assert logout_res.status_code == 200
    after_logout = db_auth_client.post("/api/v1/auth/refresh")
    assert after_logout.status_code == 401

    # Forgot password -> reset password -> old password fails, new password works
    forgot = db_auth_client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "pharmacist@hospital.org"},
    )
    assert forgot.status_code == 200
    reset_token = forgot.json()["data"]["preview_token"]
    assert reset_token

    reset = db_auth_client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "UpdatedPassword2!"},
    )
    assert reset.status_code == 200

    # Reset token cannot be reused
    reuse_reset = db_auth_client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "UpdatedPassword3!"},
    )
    assert reuse_reset.status_code == 400

    # Old password fails; new password succeeds
    assert (
        db_auth_client.post(
            "/api/v1/auth/login",
            json={"email": "pharmacist@hospital.org", "password": "InitialPassword1!"},
        ).status_code
        == 401
    )
    assert (
        db_auth_client.post(
            "/api/v1/auth/login",
            json={"email": "pharmacist@hospital.org", "password": "UpdatedPassword2!"},
        ).status_code
        == 200
    )


def test_rbac_viewer_manager_facility_scope_and_admin_role_assignment(db_auth_client: TestClient):
    viewer_id, _ = _register_and_verify(
        db_auth_client,
        email="viewer.user@hospital.org",
        password="ViewerPassword1!",
        full_name="Viewer User",
    )
    manager_id, _ = _register_and_verify(
        db_auth_client,
        email="manager.a@hospital.org",
        password="ManagerPassword1!",
        full_name="Manager Facility A",
    )
    admin_id, _ = _register_and_verify(
        db_auth_client,
        email="root.admin@hospital.org",
        password="AdminPassword1!",
        full_name="Root Admin",
    )

    # Promote initial admin via repository (simulating CLI promote_admin / DB operator)
    repo = get_repository()
    repo.update_profile_fields(admin_id, {"role": "Admin"})

    viewer_headers = _login_bearer(db_auth_client, email="viewer.user@hospital.org", password="ViewerPassword1!")
    admin_headers = _login_bearer(db_auth_client, email="root.admin@hospital.org", password="AdminPassword1!")

    # Viewer can read dashboards, inventory, and run read-only simulator
    assert db_auth_client.get("/api/v1/dashboard/summary", headers=viewer_headers).status_code == 200
    assert db_auth_client.get("/api/v1/inventory", headers=viewer_headers).status_code == 200
    assert (
        db_auth_client.post(
            "/api/v1/simulator/run",
            headers=viewer_headers,
            json={
                "medicine_id": "MED-X01",
                "facility_id": "FAC-A",
                "demand_increase_pct": 20,
                "supplier_delay_days": 3,
                "consumption_multiplier": 1.0,
                "redistribution_enabled": True,
            },
        ).status_code
        == 200
    )

    # Viewer is denied all write / operational / admin routes (403)
    assert (
        db_auth_client.post(
            "/api/v1/inventory",
            headers=viewer_headers,
            json={
                "medicine_id": "MED-X01",
                "facility_id": "FAC-A",
                "batch_number": "BLOCKED-001",
                "available_quantity": 25,
                "expiry_date": "2027-05-01",
                "minimum_safety_stock": 10,
                "average_daily_consumption": 1.5,
                "lead_time_days": 5,
            },
        ).status_code
        == 403
    )
    assert db_auth_client.post("/api/v1/notifications/read-all", headers=viewer_headers).status_code == 403
    assert db_auth_client.post("/api/v1/demo/reset", headers=viewer_headers).status_code == 403
    assert db_auth_client.get("/api/v1/admin/users", headers=viewer_headers).status_code == 403
    assert (
        db_auth_client.patch(
            f"/api/v1/admin/users/{viewer_id}/role",
            headers=viewer_headers,
            json={"role": "Admin"},
        ).status_code
        == 403
    )

    # Self-service profile update allows full_name but rejects role injection
    assert (
        db_auth_client.patch(
            "/api/v1/auth/profile",
            headers=viewer_headers,
            json={"full_name": "Viewer User Renamed"},
        ).status_code
        == 200
    )
    assert (
        db_auth_client.patch(
            "/api/v1/auth/profile",
            headers=viewer_headers,
            json={"full_name": "Viewer User", "role": "Admin"},
        ).status_code
        == 422
    )

    # Admin lists users and assigns Facility Manager scoped to FAC-A
    users_res = db_auth_client.get("/api/v1/admin/users", headers=admin_headers)
    assert users_res.status_code == 200
    assert any(u["email"] == "manager.a@hospital.org" for u in users_res.json()["data"])

    promote_mgr = db_auth_client.patch(
        f"/api/v1/admin/users/{manager_id}/role",
        headers=admin_headers,
        json={
            "role": "Facility Manager",
            "assigned_facility_id": "FAC-A",
            "reason": "Assigning regional coordinator to Facility A",
        },
    )
    assert promote_mgr.status_code == 200
    assert promote_mgr.json()["data"]["role"] == "Facility Manager"
    assert promote_mgr.json()["data"]["assigned_facility_id"] == "FAC-A"

    manager_headers = _login_bearer(db_auth_client, email="manager.a@hospital.org", password="ManagerPassword1!")

    # Facility Manager can write to FAC-A, but is blocked from writing to FAC-B
    ok_fac_a = db_auth_client.post(
        "/api/v1/inventory",
        headers=manager_headers,
        json={
            "medicine_id": "MED-X01",
            "facility_id": "FAC-A",
            "batch_number": "MGR-FAC-A-01",
            "available_quantity": 20,
            "expiry_date": "2027-06-15",
            "minimum_safety_stock": 10,
            "average_daily_consumption": 1.0,
            "lead_time_days": 5,
        },
    )
    assert ok_fac_a.status_code == 201, ok_fac_a.text

    blocked_fac_b = db_auth_client.post(
        "/api/v1/inventory",
        headers=manager_headers,
        json={
            "medicine_id": "MED-001",
            "facility_id": "FAC-B",
            "batch_number": "MGR-FAC-B-01",
            "available_quantity": 20,
            "expiry_date": "2027-06-15",
            "minimum_safety_stock": 10,
            "average_daily_consumption": 1.0,
            "lead_time_days": 5,
        },
    )
    assert blocked_fac_b.status_code == 403

    # Facility Manager cannot access /admin/users or /demo/reset
    assert db_auth_client.get("/api/v1/admin/users", headers=manager_headers).status_code == 403
    assert db_auth_client.post("/api/v1/demo/reset", headers=manager_headers).status_code == 403

    # Audit log captures role promotion
    logs_res = db_auth_client.get("/api/v1/audit/logs?limit=25", headers=admin_headers)
    assert logs_res.status_code == 200
    assert any("Updated User Role (manager.a@hospital.org)" in entry["action"] for entry in logs_res.json()["data"])


def test_supabase_jwt_verification_forces_viewer_on_first_login_and_preserves_db_role(monkeypatch):
    supa_secret = "supabase-hs256-jwt-verification-test-secret-key"
    monkeypatch.setenv("REPOSITORY_BACKEND", "demo")
    monkeypatch.setenv("REQUIRE_AUTH", "true")
    monkeypatch.setenv("DEMO_AUTH_ENABLED", "false")
    monkeypatch.setenv("SUPABASE_URL", "https://exampleproject.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "anon-public-key")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", supa_secret)
    get_settings.cache_clear()
    reset_repository()

    supa_user_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    # Even if client user_metadata claims "Admin", backend MUST provision as Viewer
    supa_token = jwt.encode(
        {
            "sub": supa_user_id,
            "email": "oauth.user@clinic.org",
            "aud": "authenticated",
            "iss": "https://exampleproject.supabase.co/auth/v1",
            "role": "authenticated",
            "email_confirmed_at": now.isoformat(),
            "app_metadata": {"provider": "google"},
            "user_metadata": {"full_name": "Google User", "role": "Admin"},
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=30)).timestamp()),
        },
        supa_secret,
        algorithm="HS256",
    )

    try:
        with TestClient(app) as client:
            me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {supa_token}"})
            assert me.status_code == 200, me.text
            profile = me.json()["data"]
            assert profile["role"] == "Viewer"
            assert profile["auth_provider"] == "google"
            assert profile["email_verified"] is True

            # Verify admin route is still denied
            assert (
                client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {supa_token}"}).status_code
                == 403
            )

            # Promote in DB and re-verify subsequent login retains DB-assigned role
            repo = get_repository()
            repo.update_profile_fields(supa_user_id, {"role": "Admin"})

            me2 = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {supa_token}"})
            assert me2.status_code == 200
            assert me2.json()["data"]["role"] == "Admin"
            assert (
                client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {supa_token}"}).status_code
                == 200
            )
    finally:
        get_repository.cache_clear()
        monkeypatch.undo()
        get_settings.cache_clear()


def test_rls_and_schema_sql_include_auth_hardening():
    rls_sql = (BACKEND_DIR / "supabase" / "rls_policies.sql").read_text(encoding="utf-8")
    schema_sql = (BACKEND_DIR / "supabase" / "schema.sql").read_text(encoding="utf-8")

    assert "handle_new_auth_user" in rls_sql
    assert "on_auth_user_created_medrelay" in rls_sql
    assert "prevent_profile_privilege_escalation" in rls_sql
    assert "'Viewer'" in rls_sql

    for col in ("auth_provider", "email_verified", "password_hash", "verification_token_hash", "reset_token_hash"):
        assert col in schema_sql

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.dependencies import get_repository, reset_repository
from app.main import app
from app.services.expiry_service import ExpiryService
from app.services.forecasting_service import ForecastingService
from app.services.inventory_service import (
    classify_expiry_status,
    compute_days_of_stock,
)
from app.services.procurement_service import calculate_required_procurement
from app.services.stockout_service import StockoutService, classify_stockout_risk

ADMIN_HEADERS = {
    "X-Demo-Role": "Admin",
    "X-Demo-User": "Dr. Elena Vance (Demo)",
}
MANAGER_HEADERS = {
    "X-Demo-Role": "Facility Manager",
    "X-Demo-User": "Marcus Lin (Demo)",
}
VIEWER_HEADERS = {
    "X-Demo-Role": "Viewer",
    "X-Demo-User": "Audit Viewer (Demo)",
}


@pytest.fixture(autouse=True)
def fresh_demo_repo(monkeypatch):
    """Ensure every test starts with a clean deterministic in-memory synthetic repository."""
    monkeypatch.setenv("REPOSITORY_BACKEND", "demo")
    monkeypatch.setenv("DEMO_AUTH_ENABLED", "true")
    monkeypatch.setenv("REQUIRE_AUTH", "false")
    get_settings.cache_clear()
    reset_repository()
    yield
    get_repository.cache_clear()
    monkeypatch.undo()
    get_settings.cache_clear()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


# ---------------------------------------------------------------------------
# 1. Days of stock calculation
# ---------------------------------------------------------------------------
def test_days_of_stock_calculation():
    assert compute_days_of_stock(100, 2.5) == 40.0
    assert compute_days_of_stock(5, 2.5) == 2.0
    assert compute_days_of_stock(0, 4.0) == 0.0
    assert compute_days_of_stock(45, 0.0) == 999.0
    assert compute_days_of_stock(-3, 2.0) == 0.0


# ---------------------------------------------------------------------------
# 2. Stockout risk classification
# ---------------------------------------------------------------------------
def test_stockout_risk_classification():
    # Lead time = 9 -> critical threshold max(5, 6.3)=6.3, high threshold max(10, 11)=11
    assert classify_stockout_risk(2.0, 9) == "Critical"
    assert classify_stockout_risk(6.0, 9) == "Critical"
    assert classify_stockout_risk(9.0, 9) == "High"
    assert classify_stockout_risk(15.0, 9) == "Medium"
    assert classify_stockout_risk(30.0, 9) == "Low"


# ---------------------------------------------------------------------------
# 3. Zero-stock scenario
# ---------------------------------------------------------------------------
def test_zero_stock_scenario(client: TestClient):
    repo = get_repository()
    stockout_svc = StockoutService(repo, ForecastingService(repo))
    zero_batch = repo.get_batch("BAT-1020")
    assert zero_batch is not None
    assert zero_batch["available_quantity"] == 0

    pred = stockout_svc.predict_for_batch(zero_batch, horizon_days=14)
    assert pred["usable_stock"] == 0
    assert pred["days_of_stock_remaining"] == 0.0
    assert pred["risk_category"] == "Critical"
    assert "ZERO_INVENTORY" in pred["edge_case_flags"]

    res = client.get("/api/v1/predictions/stockout?medicine_id=MED-023", headers=VIEWER_HEADERS)
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert any("ZERO_INVENTORY" in item["edge_case_flags"] for item in body["data"])


# ---------------------------------------------------------------------------
# 4. Zero-consumption & missing-history edge cases
# ---------------------------------------------------------------------------
def test_zero_consumption_and_missing_history_scenarios():
    repo = get_repository()
    stockout_svc = StockoutService(repo, ForecastingService(repo))

    zero_usage_batch = repo.get_batch("BAT-1021")
    assert zero_usage_batch is not None
    assert zero_usage_batch["average_daily_consumption"] == 0.0

    pred = stockout_svc.predict_for_batch(zero_usage_batch, horizon_days=14)
    assert pred["days_of_stock_remaining"] == 999.0
    assert pred["risk_category"] == "Low"
    assert "ZERO_CONSUMPTION" in pred["edge_case_flags"]

    # Missing history synthetic batch check
    synthetic_no_hist = {
        **zero_usage_batch,
        "id": "BAT-NO-HIST-TEST",
        "available_quantity": 20,
        "average_daily_consumption": 2.0,
    }
    pred_no_hist = stockout_svc.predict_for_batch(synthetic_no_hist, horizon_days=14)
    assert "MISSING_HISTORY" in pred_no_hist["edge_case_flags"]
    assert pred_no_hist["days_of_stock_remaining"] == 10.0


# ---------------------------------------------------------------------------
# 5. Expiry classification
# ---------------------------------------------------------------------------
def test_expiry_classification():
    # Reference date is 2026-12-10
    assert classify_expiry_status("2026-12-01") == "Expired"
    assert classify_expiry_status("2026-12-28") == "Expiring Soon"
    assert classify_expiry_status("2027-01-20") == "Watch"
    assert classify_expiry_status("2027-06-15") == "Normal"


# ---------------------------------------------------------------------------
# 6. FEFO sorting & expired-lot transfer block
# ---------------------------------------------------------------------------
def test_fefo_sorting_and_expired_handling(client: TestClient):
    repo = get_repository()
    expiry_svc = ExpiryService(repo)
    alerts = expiry_svc.list_expiry_alerts(within_days=60, limit=500)
    assert len(alerts) > 5

    # Chronological ascending days_until_expiry
    days_list = [a["days_until_expiry"] for a in alerts]
    assert days_list == sorted(days_list)

    # Expired batches must never be eligible or receive a FEFO transfer rank
    expired = [a for a in alerts if a["days_until_expiry"] < 0]
    assert len(expired) >= 1
    for item in expired:
        assert item["expiry_status"] == "Expired"
        assert item["transfer_eligible"] is False
        assert item["fefo_priority_rank"] is None

    # Usable batches receive sequential FEFO ranks 1, 2, 3...
    eligible = [a for a in alerts if a["transfer_eligible"]]
    assert [e["fefo_priority_rank"] for e in eligible] == list(range(1, len(eligible) + 1))

    res = client.get("/api/v1/expiry/summary", headers=VIEWER_HEADERS)
    assert res.status_code == 200
    assert res.json()["data"]["already_expired_batches"] >= 1


# ---------------------------------------------------------------------------
# 7. Source safety stock validation
# ---------------------------------------------------------------------------
def test_source_safety_stock_validation(client: TestClient):
    # BAT-1002 is MED-X01 at FAC-B (qty=100, safety_stock=20)
    # First cancel/reject seeded RED-2026-001 so reserved qty doesn't confuse threshold check
    rej = client.post("/api/v1/redistribution/RED-2026-001/reject", headers=ADMIN_HEADERS)
    assert rej.status_code == 200

    # Requesting 85 leaves 15 < 20 safety stock -> must be rejected
    bad_payload = {
        "medicine_id": "MED-X01",
        "batch_id": "BAT-1002",
        "source_facility_id": "FAC-B",
        "destination_facility_id": "FAC-A",
        "proposed_quantity": 85,
    }
    res = client.post("/api/v1/redistribution/recommendations", json=bad_payload, headers=MANAGER_HEADERS)
    assert res.status_code == 400
    body = res.json()
    assert body["success"] is False
    assert body["error_code"] == "SOURCE_SAFETY_STOCK_VIOLATION"


# ---------------------------------------------------------------------------
# 8. Redistribution validation, expired block, conflict prevention & 2-step approval
# ---------------------------------------------------------------------------
def test_redistribution_constraints_and_two_step_workflow(client: TestClient):
    # Expired batch BAT-1019 (MED-015 at FAC-F, expired -17d) must be blocked
    expired_payload = {
        "medicine_id": "MED-015",
        "batch_id": "BAT-1019",
        "source_facility_id": "FAC-F",
        "destination_facility_id": "FAC-A",
        "proposed_quantity": 5,
    }
    res_exp = client.post("/api/v1/redistribution/recommendations", json=expired_payload, headers=ADMIN_HEADERS)
    assert res_exp.status_code == 400
    assert res_exp.json()["error_code"] == "EXPIRED_BATCH_TRANSFER_BLOCKED"

    # Duplicate active transfer for BAT-1002 -> FAC-A (already seeded as RED-2026-001) blocked with 409
    dup_payload = {
        "medicine_id": "MED-X01",
        "batch_id": "BAT-1002",
        "source_facility_id": "FAC-B",
        "destination_facility_id": "FAC-A",
        "proposed_quantity": 10,
    }
    res_dup = client.post("/api/v1/redistribution/recommendations", json=dup_payload, headers=ADMIN_HEADERS)
    assert res_dup.status_code == 409

    # Two-step workflow on RED-2026-001:
    # Step A: Approve -> status changes to Approved, inventory does NOT change yet
    before_src = client.get("/api/v1/inventory/BAT-1002", headers=VIEWER_HEADERS).json()["data"]["available_quantity"]
    before_dst = client.get("/api/v1/inventory/BAT-1001", headers=VIEWER_HEADERS).json()["data"]["available_quantity"]

    app_res = client.post(
        "/api/v1/redistribution/RED-2026-001/approve",
        json={"reason": "Approved by regional pharmacist"},
        headers=ADMIN_HEADERS,
    )
    assert app_res.status_code == 200
    assert app_res.json()["data"]["status"] == "Approved"

    mid_src = client.get("/api/v1/inventory/BAT-1002", headers=VIEWER_HEADERS).json()["data"]["available_quantity"]
    mid_dst = client.get("/api/v1/inventory/BAT-1001", headers=VIEWER_HEADERS).json()["data"]["available_quantity"]
    assert mid_src == before_src
    assert mid_dst == before_dst

    # Step B: Complete -> transfers 35 units (FAC-B: 100->65, FAC-A: 5->40)
    comp_res = client.post(
        "/api/v1/redistribution/RED-2026-001/complete",
        json={"reason": "Courier verified delivery"},
        headers=MANAGER_HEADERS,
    )
    assert comp_res.status_code == 200
    assert comp_res.json()["data"]["status"] == "Completed"

    after_src = client.get("/api/v1/inventory/BAT-1002", headers=VIEWER_HEADERS).json()["data"]["available_quantity"]
    after_dst = client.get("/api/v1/inventory/BAT-1001", headers=VIEWER_HEADERS).json()["data"]["available_quantity"]
    assert after_src == before_src - 35
    assert after_dst == before_dst + 35


# ---------------------------------------------------------------------------
# 9. Procurement quantity calculation & redistribution offset
# ---------------------------------------------------------------------------
def test_procurement_quantity_calculation(client: TestClient):
    # Base formula: max(0, (forecasted_30d + safety_stock) - (usable + pending_proc + covered_transfer))
    assert (
        calculate_required_procurement(
            forecasted_30d_demand=75,
            safety_stock=25,
            current_usable_stock=5,
            pending_procurement_units=0,
            covered_by_redistribution_units=35,
        )
        == 60
    )
    assert (
        calculate_required_procurement(
            forecasted_30d_demand=40,
            safety_stock=10,
            current_usable_stock=80,
        )
        == 0
    )

    res = client.get("/api/v1/procurement/recommendations", headers=VIEWER_HEADERS)
    assert res.status_code == 200
    items = res.json()["data"]
    med_x_plan = next(p for p in items if p["medicine_id"] == "MED-X01" and p["facility_id"] == "FAC-A")
    assert med_x_plan["covered_by_redistribution"] is True
    assert med_x_plan["required_quantity"] == 60


# ---------------------------------------------------------------------------
# 10. Simulation isolation (never mutates repository inventory)
# ---------------------------------------------------------------------------
def test_simulation_isolation(client: TestClient):
    inv_before = client.get("/api/v1/dashboard/summary", headers=VIEWER_HEADERS).json()["data"]
    batch_before = client.get("/api/v1/inventory/BAT-1001", headers=VIEWER_HEADERS).json()["data"]["available_quantity"]

    sim_res = client.post(
        "/api/v1/simulator/run",
        json={
            "medicine_id": "MED-X01",
            "facility_id": "FAC-A",
            "demand_increase_pct": 80,
            "supplier_delay_days": 7,
            "consumption_multiplier": 1.5,
            "starting_inventory_override": 12,
            "redistribution_enabled": True,
            "incoming_supply_reduction_pct": 25,
        },
        headers=VIEWER_HEADERS,
    )
    assert sim_res.status_code == 200
    sim_data = sim_res.json()["data"]
    assert sim_data["is_simulated"] is True
    assert sim_data["inventory_modified"] is False
    assert len(sim_data["timeline"]) == 31

    inv_after = client.get("/api/v1/dashboard/summary", headers=VIEWER_HEADERS).json()["data"]
    batch_after = client.get("/api/v1/inventory/BAT-1001", headers=VIEWER_HEADERS).json()["data"]["available_quantity"]
    assert batch_after == batch_before
    assert inv_after["total_available_stock"] == inv_before["total_available_stock"]
    assert inv_after["total_batches"] == inv_before["total_batches"]


# ---------------------------------------------------------------------------
# 11. Invalid inventory updates, 404 handling, and Role-based access control
# ---------------------------------------------------------------------------
def test_invalid_inventory_updates_and_rbac(client: TestClient):
    # Negative stock adjustment rejected (never allow negative inventory)
    neg_adj = client.post(
        "/api/v1/inventory/BAT-1001/adjust",
        json={"quantity_delta": -50, "reason": "Test negative"},
        headers=ADMIN_HEADERS,
    )
    assert neg_adj.status_code == 400
    assert neg_adj.json()["error_code"] == "NEGATIVE_INVENTORY_PREVENTED"

    # Negative PATCH quantity rejected by Pydantic validation (422)
    neg_patch = client.patch(
        "/api/v1/inventory/BAT-1001",
        json={"available_quantity": -10},
        headers=ADMIN_HEADERS,
    )
    assert neg_patch.status_code == 422

    # Missing batch returns 404
    not_found = client.get("/api/v1/inventory/BAT-DOES-NOT-EXIST", headers=VIEWER_HEADERS)
    assert not_found.status_code == 404

    # Viewer role is forbidden from mutating inventory or approving proposals
    viewer_create = client.post(
        "/api/v1/inventory",
        json={
            "medicine_id": "MED-X01",
            "facility_id": "FAC-A",
            "batch_number": "TEST-999",
            "available_quantity": 10,
            "expiry_date": "2027-05-01",
            "minimum_safety_stock": 5,
            "average_daily_consumption": 1.0,
            "lead_time_days": 7,
        },
        headers=VIEWER_HEADERS,
    )
    assert viewer_create.status_code == 403
    assert viewer_create.json()["error_code"] == "INSUFFICIENT_ROLE_PERMISSIONS"

    # Health check & dataset size verification
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    summary = client.get("/api/v1/dashboard/summary", headers=VIEWER_HEADERS).json()["data"]
    assert summary["total_facilities"] == 10
    assert summary["total_medicines"] == 30
    assert summary["total_batches"] == 1000

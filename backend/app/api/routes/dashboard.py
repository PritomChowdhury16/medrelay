from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, Query

from app.core.security import DemoActor, get_current_actor
from app.dependencies import (
    get_audit_service,
    get_expiry_service,
    get_inventory_service,
    get_procurement_service,
    get_redistribution_service,
    get_repository,
    get_stockout_service,
)
from app.repositories.demo_repository import SeededDemoRepository
from app.schemas.common import ApiResponse
from app.schemas.dashboard import DashboardSummaryOut, DashboardTrendsOut, InventoryHealthOut
from app.services.audit_service import AuditService
from app.services.expiry_service import ExpiryService
from app.services.inventory_service import (
    InventoryService,
    classify_expiry_status,
    classify_stock_status,
    compute_days_until_expiry,
)
from app.services.procurement_service import ProcurementService
from app.services.redistribution_service import RedistributionService
from app.services.stockout_service import StockoutService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=ApiResponse[DashboardSummaryOut])
def get_dashboard_summary(
    _: DemoActor = Depends(get_current_actor),
    repo: SeededDemoRepository = Depends(get_repository),
    inv_service: InventoryService = Depends(get_inventory_service),
    expiry_service: ExpiryService = Depends(get_expiry_service),
    redis_service: RedistributionService = Depends(get_redistribution_service),
    proc_service: ProcurementService = Depends(get_procurement_service),
    audit_service: AuditService = Depends(get_audit_service),
) -> ApiResponse[DashboardSummaryOut]:
    facilities = repo.list_facilities()
    medicines = repo.list_medicines()
    batches = repo.list_batches()

    healthy = low = critical = surplus = expiring = 0
    total_available_stock = 0
    surplus_units = 0

    for b in batches:
        qty = int(b["available_quantity"])
        daily = float(b["average_daily_consumption"])
        safety = int(b["minimum_safety_stock"])
        total_available_stock += qty

        s_status = classify_stock_status(qty, daily, safety)
        if s_status == "Critical":
            critical += 1
        elif s_status == "Low Stock":
            low += 1
        elif s_status == "Surplus":
            surplus += 1
            healthy += 1
        else:
            healthy += 1

        exp_status = classify_expiry_status(b["expiry_date"])
        if exp_status in ("Expiring Soon", "Expired"):
            expiring += 1

        if compute_days_until_expiry(b["expiry_date"]) >= 0:
            excess = qty - int(round(safety * 1.5))
            if excess > 0:
                surplus_units += excess

    pending_proposals = sum(
        1 for p in redis_service.list_recommendations() if p["status"] == "Pending Approval"
    )
    pending_proc = sum(
        1 for p in proc_service.list_recommendations() if p["status"] == "Recommended"
    )

    exp_summary = expiry_service.get_summary()
    summary = DashboardSummaryOut(
        total_facilities=len(facilities),
        total_medicines=len(medicines),
        total_batches=len(batches),
        total_available_stock=total_available_stock,
        medicines_at_high_stockout_risk=critical,
        medicines_nearing_expiry=exp_summary["expiring_within_30_days"]
        + exp_summary["already_expired_batches"],
        available_surplus_units=surplus_units,
        pending_redistribution_proposals=pending_proposals,
        pending_procurement_recommendations=pending_proc,
        inventory_health=InventoryHealthOut(
            total_batches=len(batches),
            healthy_batches=healthy,
            low_stock_batches=low,
            critical_batches=critical,
            surplus_batches=surplus,
            expiring_or_expired_batches=expiring,
        ),
        recent_activities=audit_service.list_logs(limit=8),
    )
    return ApiResponse(data=summary)


@router.get("/trends", response_model=ApiResponse[DashboardTrendsOut])
def get_dashboard_trends(
    medicine_id: str = Query(default="MED-X01"),
    granularity: str = Query(default="daily", pattern="^(daily|weekly)$"),
    _: DemoActor = Depends(get_current_actor),
    repo: SeededDemoRepository = Depends(get_repository),
    stockout_service: StockoutService = Depends(get_stockout_service),
) -> ApiResponse[DashboardTrendsOut]:
    med = repo.get_medicine(medicine_id)
    med_name = med["name"] if med else medicine_id
    unit = med["unit"] if med else "units"

    batches = [b for b in repo.list_batches() if b["medicine_id"] == medicine_id][:4]
    fac_lookup = {f["id"]: f for f in repo.list_facilities()}
    series_points = []

    if granularity == "daily":
        for idx in range(14):
            offset = idx - 13
            label = "Today" if offset == 0 else f"Day {offset}"
            fac_map: Dict[str, float] = {}
            total = 0.0
            for b in batches:
                fac = fac_lookup.get(b["facility_id"])
                fname = fac["short_name"] if fac else b["facility_id"]
                hist = b.get("recent_consumption_history", [])
                val = float(hist[idx]) if idx < len(hist) else float(b["average_daily_consumption"])
                fac_map[fname] = round(val, 1)
                total += val
            series_points.append(
                {
                    "period": label,
                    "total_consumption": round(total, 1),
                    "facilities": fac_map,
                }
            )
    else:
        for w_idx, label in enumerate(["Week -3", "Week -2", "Week -1", "Current Wk"]):
            fac_map = {}
            total = 0.0
            for b in batches:
                fac = fac_lookup.get(b["facility_id"])
                fname = fac["short_name"] if fac else b["facility_id"]
                arr = repo.get_consumption_series(b["id"])
                chunk = arr[max(0, len(arr) - (4 - w_idx) * 7) : len(arr) - (3 - w_idx) * 7]
                val = float(chunk.sum()) if len(chunk) > 0 else float(b["average_daily_consumption"]) * 7
                fac_map[fname] = round(val, 1)
                total += val
            series_points.append(
                {
                    "period": label,
                    "total_consumption": round(total, 1),
                    "facilities": fac_map,
                }
            )

    top_risks = stockout_service.list_predictions(limit=6)
    risk_summary = [
        {
            "batch_id": r["batch_id"],
            "medicine_name": r["medicine_name"],
            "facility_name": r["facility_name"],
            "usable_stock": r["usable_stock"],
            "days_remaining": r["days_of_stock_remaining"],
            "risk_category": r["risk_category"],
            "stockout_date": r["estimated_stockout_date"],
        }
        for r in top_risks
    ]

    return ApiResponse(
        data=DashboardTrendsOut(
            medicine_id=medicine_id,
            medicine_name=med_name,
            unit=unit,
            granularity=granularity,
            series=series_points,
            stockout_risk_summary=risk_summary,
        )
    )

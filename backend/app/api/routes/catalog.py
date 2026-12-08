from typing import List
from fastapi import APIRouter, Depends

from app.core.exceptions import ResourceNotFoundError
from app.core.security import DemoActor, get_current_actor
from app.dependencies import get_repository
from app.repositories.demo_repository import SeededDemoRepository
from app.schemas.catalog import FacilitySummaryOut, MedicineOut
from app.schemas.common import ApiResponse
from app.services.inventory_service import (
    classify_expiry_status,
    classify_stock_status,
    compute_days_until_expiry,
)

facilities_router = APIRouter(prefix="/facilities", tags=["Facilities"])
medicines_router = APIRouter(prefix="/medicines", tags=["Medicines"])


def _build_facility_summary(fac: dict, batches: list) -> FacilitySummaryOut:
    fac_batches = [b for b in batches if b["facility_id"] == fac["id"]]
    shortage_count = 0
    critical_count = 0
    expiring_count = 0
    surplus_count = 0
    total_units = 0

    for b in fac_batches:
        qty = int(b["available_quantity"])
        daily = float(b["average_daily_consumption"])
        safety = int(b["minimum_safety_stock"])
        total_units += qty
        s_status = classify_stock_status(qty, daily, safety)
        if s_status == "Critical":
            critical_count += 1
            shortage_count += 1
        elif s_status == "Low Stock":
            shortage_count += 1

        if classify_expiry_status(b["expiry_date"]) in ("Expiring Soon", "Expired"):
            expiring_count += 1

        if qty > int(round(safety * 1.5)) and compute_days_until_expiry(b["expiry_date"]) >= 0:
            surplus_count += 1

    if critical_count > 0:
        risk_status = "Critical"
        map_class = "Critical Shortage"
    elif shortage_count > 0:
        risk_status = "High"
        map_class = "High-Risk Shortage"
    elif surplus_count > 0:
        risk_status = "Low"
        map_class = "Surplus Available"
    else:
        risk_status = "Low"
        map_class = "Normal Inventory"

    return FacilitySummaryOut(
        **fac,
        total_batches=len(fac_batches),
        total_units=total_units,
        shortage_alerts=shortage_count,
        expiring_batches=expiring_count,
        surplus_pools=surplus_count,
        risk_status=risk_status,
        map_classification=map_class,
    )


@facilities_router.get("", response_model=ApiResponse[List[FacilitySummaryOut]])
def list_facilities(
    _: DemoActor = Depends(get_current_actor),
    repo: SeededDemoRepository = Depends(get_repository),
) -> ApiResponse[List[FacilitySummaryOut]]:
    batches = repo.list_batches()
    items = [_build_facility_summary(f, batches) for f in repo.list_facilities()]
    return ApiResponse(data=items)


@facilities_router.get("/{facility_id}", response_model=ApiResponse[FacilitySummaryOut])
def get_facility(
    facility_id: str,
    _: DemoActor = Depends(get_current_actor),
    repo: SeededDemoRepository = Depends(get_repository),
) -> ApiResponse[FacilitySummaryOut]:
    fac = repo.get_facility(facility_id)
    if not fac:
        raise ResourceNotFoundError("Facility", facility_id)
    return ApiResponse(data=_build_facility_summary(fac, repo.list_batches()))


@medicines_router.get("", response_model=ApiResponse[List[MedicineOut]])
def list_medicines(
    _: DemoActor = Depends(get_current_actor),
    repo: SeededDemoRepository = Depends(get_repository),
) -> ApiResponse[List[MedicineOut]]:
    return ApiResponse(data=[MedicineOut(**m) for m in repo.list_medicines()])


@medicines_router.get("/{medicine_id}", response_model=ApiResponse[MedicineOut])
def get_medicine(
    medicine_id: str,
    _: DemoActor = Depends(get_current_actor),
    repo: SeededDemoRepository = Depends(get_repository),
) -> ApiResponse[MedicineOut]:
    med = repo.get_medicine(medicine_id)
    if not med:
        raise ResourceNotFoundError("Medicine", medicine_id)
    return ApiResponse(data=MedicineOut(**med))

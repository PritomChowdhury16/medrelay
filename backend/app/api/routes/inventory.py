from typing import Optional
from fastapi import APIRouter, Depends, Query

from app.core.security import (
    DemoActor,
    UserRole,
    assert_facility_scope,
    get_current_actor,
    require_roles,
)
from app.dependencies import get_inventory_service
from app.schemas.common import ApiResponse, PaginatedResponse
from app.schemas.inventory import (
    InventoryBatchCreate,
    InventoryBatchOut,
    InventoryBatchUpdate,
    StockAdjustmentRequest,
)
from app.services.inventory_service import InventoryService

router = APIRouter(prefix="/inventory", tags=["Inventory"])


@router.get("", response_model=PaginatedResponse[InventoryBatchOut])
def list_inventory(
    search: Optional[str] = Query(default=None),
    facility_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    stock_status: Optional[str] = Query(default=None),
    expiry_status: Optional[str] = Query(default=None),
    sort_by: str = Query(default="days_of_stock"),
    sort_asc: bool = Query(default=True),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=1000),
    _: DemoActor = Depends(get_current_actor),
    service: InventoryService = Depends(get_inventory_service),
) -> PaginatedResponse[InventoryBatchOut]:
    items, total, total_pages = service.list_inventory(
        search=search,
        facility_id=facility_id,
        category=category,
        stock_status=stock_status,
        expiry_status=expiry_status,
        sort_by=sort_by,
        sort_asc=sort_asc,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=[InventoryBatchOut(**b) for b in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("", response_model=ApiResponse[InventoryBatchOut], status_code=201)
def create_inventory_batch(
    payload: InventoryBatchCreate,
    actor: DemoActor = Depends(require_roles(UserRole.ADMIN, UserRole.FACILITY_MANAGER)),
    service: InventoryService = Depends(get_inventory_service),
) -> ApiResponse[InventoryBatchOut]:
    assert_facility_scope(actor, payload.facility_id)
    created = service.create_batch(payload, actor)
    return ApiResponse(data=InventoryBatchOut(**created), message="Demo batch created.")


@router.get("/{inventory_id}", response_model=ApiResponse[InventoryBatchOut])
def get_inventory_batch(
    inventory_id: str,
    _: DemoActor = Depends(get_current_actor),
    service: InventoryService = Depends(get_inventory_service),
) -> ApiResponse[InventoryBatchOut]:
    batch = service.get_batch_detail(inventory_id)
    return ApiResponse(data=InventoryBatchOut(**batch))


@router.patch("/{inventory_id}", response_model=ApiResponse[InventoryBatchOut])
def update_inventory_batch(
    inventory_id: str,
    payload: InventoryBatchUpdate,
    actor: DemoActor = Depends(require_roles(UserRole.ADMIN, UserRole.FACILITY_MANAGER)),
    service: InventoryService = Depends(get_inventory_service),
) -> ApiResponse[InventoryBatchOut]:
    existing = service.get_batch_detail(inventory_id)
    assert_facility_scope(actor, existing.get("facility_id"))
    updated = service.update_batch(inventory_id, payload, actor)
    return ApiResponse(data=InventoryBatchOut(**updated), message="Demo batch updated.")


@router.post("/{inventory_id}/adjust", response_model=ApiResponse[InventoryBatchOut])
def adjust_inventory_stock(
    inventory_id: str,
    payload: StockAdjustmentRequest,
    actor: DemoActor = Depends(require_roles(UserRole.ADMIN, UserRole.FACILITY_MANAGER)),
    service: InventoryService = Depends(get_inventory_service),
) -> ApiResponse[InventoryBatchOut]:
    existing = service.get_batch_detail(inventory_id)
    assert_facility_scope(actor, existing.get("facility_id"))
    updated = service.adjust_stock(inventory_id, payload, actor)
    return ApiResponse(data=InventoryBatchOut(**updated), message="Stock adjusted.")


@router.delete("/{inventory_id}", response_model=ApiResponse[dict])
def delete_inventory_batch(
    inventory_id: str,
    actor: DemoActor = Depends(require_roles(UserRole.ADMIN, UserRole.FACILITY_MANAGER)),
    service: InventoryService = Depends(get_inventory_service),
) -> ApiResponse[dict]:
    existing = service.get_batch_detail(inventory_id)
    assert_facility_scope(actor, existing.get("facility_id"))
    service.delete_batch(inventory_id, actor)
    return ApiResponse(data={"deleted_id": inventory_id}, message="Demo batch deleted.")

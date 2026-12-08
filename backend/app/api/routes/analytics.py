from typing import List, Optional
from fastapi import APIRouter, Depends, Query

from app.core.security import DemoActor, get_current_actor
from app.dependencies import get_expiry_service, get_stockout_service
from app.schemas.analytics import ExpiryAlertOut, ExpirySummaryOut, StockoutPredictionOut
from app.schemas.common import ApiResponse
from app.services.expiry_service import ExpiryService
from app.services.stockout_service import StockoutService

predictions_router = APIRouter(prefix="/predictions", tags=["Stockout Predictions"])
expiry_router = APIRouter(prefix="/expiry", tags=["Expiry Intelligence"])


@predictions_router.get("/stockout", response_model=ApiResponse[List[StockoutPredictionOut]])
def get_stockout_predictions(
    medicine_id: Optional[str] = Query(default=None),
    facility_id: Optional[str] = Query(default=None),
    risk_category: Optional[str] = Query(default=None),
    horizon_days: int = Query(default=14, ge=7, le=30),
    limit: int = Query(default=60, ge=1, le=500),
    _: DemoActor = Depends(get_current_actor),
    service: StockoutService = Depends(get_stockout_service),
) -> ApiResponse[List[StockoutPredictionOut]]:
    results = service.list_predictions(
        medicine_id=medicine_id,
        facility_id=facility_id,
        risk_category=risk_category,
        horizon_days=horizon_days,
        limit=limit,
    )
    return ApiResponse(data=[StockoutPredictionOut(**r) for r in results])


@predictions_router.get("/stockout/{medicine_id}", response_model=ApiResponse[List[StockoutPredictionOut]])
def get_stockout_prediction_by_medicine(
    medicine_id: str,
    facility_id: Optional[str] = Query(default=None),
    horizon_days: int = Query(default=14, ge=7, le=30),
    _: DemoActor = Depends(get_current_actor),
    service: StockoutService = Depends(get_stockout_service),
) -> ApiResponse[List[StockoutPredictionOut]]:
    results = service.list_predictions(
        medicine_id=medicine_id,
        facility_id=facility_id,
        horizon_days=horizon_days,
        limit=100,
    )
    return ApiResponse(data=[StockoutPredictionOut(**r) for r in results])


@expiry_router.get("/alerts", response_model=ApiResponse[List[ExpiryAlertOut]])
def get_expiry_alerts(
    within_days: Optional[int] = Query(default=60, ge=1, le=365),
    expired_only: bool = Query(default=False),
    facility_id: Optional[str] = Query(default=None),
    medicine_id: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
    _: DemoActor = Depends(get_current_actor),
    service: ExpiryService = Depends(get_expiry_service),
) -> ApiResponse[List[ExpiryAlertOut]]:
    alerts = service.list_expiry_alerts(
        within_days=within_days,
        expired_only=expired_only,
        facility_id=facility_id,
        medicine_id=medicine_id,
        limit=limit,
    )
    return ApiResponse(data=[ExpiryAlertOut(**a) for a in alerts])


@expiry_router.get("/summary", response_model=ApiResponse[ExpirySummaryOut])
def get_expiry_summary(
    _: DemoActor = Depends(get_current_actor),
    service: ExpiryService = Depends(get_expiry_service),
) -> ApiResponse[ExpirySummaryOut]:
    return ApiResponse(data=ExpirySummaryOut(**service.get_summary()))

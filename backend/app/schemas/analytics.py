from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ForecastPointOut(BaseModel):
    day_label: str
    day_offset: int
    historical_stock: Optional[float] = None
    forecasted_stock: Optional[float] = None
    safety_stock: int
    daily_demand: float


class StockoutPredictionOut(BaseModel):
    batch_id: str
    medicine_id: str
    medicine_name: str
    facility_id: str
    facility_name: str
    unit: str
    usable_stock: int
    safety_stock: int
    lead_time_days: int
    average_daily_consumption: float
    estimated_daily_consumption: float
    recent_trend_pct: float
    days_of_stock_remaining: float
    estimated_stockout_date: str
    risk_7d: str
    risk_14d: str
    risk_30d: str
    risk_category: str
    prediction_method: str
    ml_comparison_note: str
    supporting_evidence: List[str]
    edge_case_flags: List[str] = Field(default_factory=list)
    forecast_series: List[ForecastPointOut] = Field(default_factory=list)
    is_demo_data: bool = True


class ExpiryAlertOut(BaseModel):
    batch_id: str
    batch_number: str
    medicine_id: str
    medicine_name: str
    facility_id: str
    facility_name: str
    available_quantity: int
    unit: str
    expiry_date: str
    days_until_expiry: int
    expiry_status: str
    fefo_priority_rank: Optional[int] = None
    transfer_eligible: bool
    projected_consumed_before_expiry: int
    potential_wastage_units: int
    estimated_wastage_value: float
    wastage_explanation: str
    is_demo_data: bool = True


class ExpirySummaryOut(BaseModel):
    already_expired_batches: int
    expiring_within_7_days: int
    expiring_within_30_days: int
    expiring_within_60_days: int
    potentially_recoverable_units: int
    estimated_wastage_exposure_usd: float
    fefo_policy_note: str
    is_demo_data: bool = True

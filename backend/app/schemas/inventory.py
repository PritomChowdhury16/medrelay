from typing import List, Optional
from pydantic import BaseModel, Field, field_validator
from app.core.security import sanitize_text


class StockMovementOut(BaseModel):
    id: str
    date: str
    type: str
    quantity_delta: int
    note: str


class InventoryBatchOut(BaseModel):
    id: str
    batch_number: str
    medicine_id: str
    medicine_name: str
    medicine_category: str
    facility_id: str
    facility_name: str
    available_quantity: int
    unit: str
    manufacturing_date: str
    expiry_date: str
    received_date: str
    minimum_safety_stock: int
    average_daily_consumption: float
    lead_time_days: int
    days_of_stock: float
    days_until_expiry: int
    stock_status: str
    expiry_status: str
    last_updated: str
    recent_consumption_history: List[float] = Field(default_factory=list)
    movements: List[StockMovementOut] = Field(default_factory=list)
    is_demo_data: bool = True


class InventoryBatchCreate(BaseModel):
    medicine_id: str
    facility_id: str
    batch_number: str = Field(..., min_length=2, max_length=60)
    available_quantity: int = Field(..., ge=0, le=1_000_000)
    manufacturing_date: Optional[str] = None
    expiry_date: str
    minimum_safety_stock: int = Field(..., ge=0, le=100_000)
    average_daily_consumption: float = Field(..., ge=0.0, le=100_000.0)
    lead_time_days: int = Field(default=7, ge=1, le=120)

    @field_validator("batch_number", "medicine_id", "facility_id")
    @classmethod
    def clean_strings(cls, v: str) -> str:
        return sanitize_text(v, 80)


class InventoryBatchUpdate(BaseModel):
    available_quantity: Optional[int] = Field(default=None, ge=0, le=1_000_000)
    minimum_safety_stock: Optional[int] = Field(default=None, ge=0, le=100_000)
    average_daily_consumption: Optional[float] = Field(default=None, ge=0.0, le=100_000.0)
    lead_time_days: Optional[int] = Field(default=None, ge=1, le=120)
    expiry_date: Optional[str] = None
    adjustment_reason: Optional[str] = Field(default=None, max_length=250)


class StockAdjustmentRequest(BaseModel):
    quantity_delta: int = Field(..., ge=-500_000, le=500_000)
    reason: str = Field(..., min_length=3, max_length=250)

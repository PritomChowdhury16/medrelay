from typing import Dict, List, Optional
from pydantic import BaseModel


class AuditLogOut(BaseModel):
    id: str
    timestamp: str
    action: str
    entity_type: str
    entity_id: str
    user_role: str
    actor_name: str
    affected_facility: str
    related_medicine: str
    previous_state: str
    new_state: str
    decision_reason: str
    is_demo_data: bool = True


class NotificationOut(BaseModel):
    id: str
    title: str
    description: str
    severity: str
    timestamp: str
    read: bool
    target_route: str
    is_demo_data: bool = True


class InventoryHealthOut(BaseModel):
    total_batches: int
    healthy_batches: int
    low_stock_batches: int
    critical_batches: int
    surplus_batches: int
    expiring_or_expired_batches: int


class DashboardSummaryOut(BaseModel):
    total_facilities: int
    total_medicines: int
    total_batches: int
    total_available_stock: int
    medicines_at_high_stockout_risk: int
    medicines_nearing_expiry: int
    available_surplus_units: int
    pending_redistribution_proposals: int
    pending_procurement_recommendations: int
    inventory_health: InventoryHealthOut
    recent_activities: List[AuditLogOut]
    is_demo_data: bool = True


class TrendSeriesPoint(BaseModel):
    period: str
    total_consumption: float
    facilities: Dict[str, float]


class DashboardTrendsOut(BaseModel):
    medicine_id: str
    medicine_name: str
    unit: str
    granularity: str
    series: List[TrendSeriesPoint]
    stockout_risk_summary: List[Dict[str, str | int | float]]
    is_demo_data: bool = True

from typing import List, Optional
from pydantic import BaseModel, Field


class FacilityOut(BaseModel):
    id: str
    name: str
    short_name: str
    type: str
    region: str
    address: str
    latitude: float
    longitude: float
    bed_capacity: int
    cold_chain_capable: bool
    contact_role: str
    is_demo_data: bool = True


class FacilitySummaryOut(FacilityOut):
    total_batches: int = 0
    total_units: int = 0
    shortage_alerts: int = 0
    expiring_batches: int = 0
    surplus_pools: int = 0
    risk_status: str = "Low"
    map_classification: str = "Normal Inventory"


class MedicineOut(BaseModel):
    id: str
    name: str
    generic_code: str
    category: str
    unit: str
    storage_requirement: str
    default_lead_time_days: int
    safety_stock_days: int
    unit_reference_cost: float
    criticality: str
    is_demo_data: bool = True


class SupplierOut(BaseModel):
    id: str
    name: str
    region: str
    lead_time_days: int
    reliability_score_pct: int
    min_order_units: int
    cold_chain_certified: bool
    contract_tier: str
    is_demo_data: bool = True

from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class SafetyValidationOut(BaseModel):
    passed: bool
    source_safety_stock_preserved: bool
    batch_non_expired: bool
    sufficient_shelf_life: bool
    destination_at_risk: bool
    no_conflicting_transfer: bool
    checks: List[str]
    verification_conditions: List[str]


class AlternativeSourceOut(BaseModel):
    facility_id: str
    facility_name: str
    available_quantity: int
    distance_km: float
    travel_hours: float
    note: str


class RedistributionExplainabilityOut(BaseModel):
    problem_detected: str
    supporting_data_points: List[str]
    why_recommended: str
    alternatives_considered: List[str]
    possible_risks: List[str]
    if_ignored_impact: str


class RedistributionProposalOut(BaseModel):
    id: str
    medicine_id: str
    medicine_name: str
    unit: str
    batch_id: str
    batch_number: str
    expiry_date: str
    source_facility_id: str
    source_facility_name: str
    destination_facility_id: str
    destination_facility_name: str
    proposed_quantity: int
    source_stock_before: int
    source_stock_after: int
    source_safety_stock: int
    destination_stock_before: int
    destination_stock_after: int
    destination_daily_demand: float
    estimated_travel_hours: float
    distance_km: float
    priority: str
    status: str
    reason_for_recommendation: str
    expected_benefit: str
    safety_validation: SafetyValidationOut
    explainability: RedistributionExplainabilityOut
    alternatives: List[AlternativeSourceOut] = Field(default_factory=list)
    created_at: str
    updated_at: str
    is_demo_data: bool = True


class RedistributionCreateRequest(BaseModel):
    medicine_id: str
    batch_id: str
    source_facility_id: str
    destination_facility_id: str
    proposed_quantity: int = Field(..., ge=1, le=500_000)


class RedistributionActionRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=300)


class RedistributionGenerateRequest(BaseModel):
    medicine_id: Optional[str] = None
    facility_id: Optional[str] = None
    min_remaining_shelf_life_days: int = Field(default=7, ge=1, le=180)

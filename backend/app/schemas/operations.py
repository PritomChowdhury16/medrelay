from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from app.schemas.redistribution import RedistributionExplainabilityOut


class ProcurementRecommendationOut(BaseModel):
    id: str
    medicine_id: str
    medicine_name: str
    unit: str
    facility_id: str
    facility_name: str
    current_usable_stock: int
    safety_stock: int
    forecasted_30d_demand: int
    pending_procurement_units: int
    lead_time_days: int
    required_quantity: int
    suggested_order_date: str
    estimated_stockout_date: str
    urgency: str
    selected_supplier_id: str
    selected_supplier_name: str
    status: str
    reason: str
    covered_by_redistribution: bool = False
    is_demo_data: bool = True


class ProcurementUpdateRequest(BaseModel):
    selected_supplier_id: Optional[str] = None
    required_quantity: Optional[int] = Field(default=None, ge=0, le=1_000_000)
    status: Optional[str] = None


class SimulationRequest(BaseModel):
    medicine_id: str
    facility_id: str
    demand_increase_pct: float = Field(default=0.0, ge=-50.0, le=300.0)
    supplier_delay_days: int = Field(default=0, ge=0, le=60)
    consumption_multiplier: float = Field(default=1.0, ge=0.2, le=5.0)
    incoming_supply_reduction_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    starting_inventory_override: Optional[int] = Field(default=None, ge=0, le=1_000_000)
    redistribution_enabled: bool = True
    sudden_spike_day: Optional[int] = Field(default=None, ge=1, le=30)


class SimulationTimelinePointOut(BaseModel):
    day: str
    without_intervention: float
    with_intervention: float
    safety_stock: int


class SimulationResultOut(BaseModel):
    medicine_id: str
    medicine_name: str
    facility_id: str
    facility_name: str
    baseline_days_of_stock: float
    simulated_days_without_intervention: float
    simulated_days_with_intervention: float
    projected_stock_day14_without: float
    projected_stock_day14_with: float
    shortage_risk_without: str
    shortage_risk_with: str
    recommended_transfer_units: int
    recommended_procurement_units: int
    expiry_outcome_note: str
    redistribution_feasibility: str
    procurement_implication: str
    timeline: List[SimulationTimelinePointOut]
    is_simulated: bool = True
    inventory_modified: bool = False


class DecisionCalculationSummary(BaseModel):
    formula: str
    inputs: List[Dict[str, str]]
    output: str


class DecisionRecommendationOut(BaseModel):
    id: str
    title: str
    category: str
    medicine_id: str
    medicine_name: str
    source_facility_id: Optional[str] = None
    source_facility_name: Optional[str] = None
    destination_facility_id: str
    destination_facility_name: str
    proposed_action: str
    risk_level: str
    evidence_status: str
    evidence_points: List[str]
    constraints_checked: List[str]
    expected_operational_impact: str
    required_approval_role: str
    explainability: Optional[RedistributionExplainabilityOut] = None
    calculation_summary: DecisionCalculationSummary
    status: str
    created_at: str
    is_demo_data: bool = True


class DecisionActionRequest(BaseModel):
    status: str
    reason: Optional[str] = Field(default=None, max_length=300)

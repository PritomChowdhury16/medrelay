from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

JsonType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Facility(Base):
    __tablename__ = "facilities"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    facility_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    facility_name: Mapped[str] = mapped_column(String(200), nullable=False)
    short_name: Mapped[str] = mapped_column(String(80), nullable=False)
    facility_type: Mapped[str] = mapped_column(String(80), nullable=False)
    region: Mapped[str] = mapped_column(String(100), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    district: Mapped[str] = mapped_column(String(100), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    bed_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cold_chain_capable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    contact_information: Mapped[str] = mapped_column(String(200), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    batches: Mapped[List[InventoryBatch]] = relationship(back_populates="facility")


class Medicine(Base):
    __tablename__ = "medicines"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    medicine_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    medicine_name: Mapped[str] = mapped_column(String(200), nullable=False)
    generic_name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    dosage_form: Mapped[str] = mapped_column(String(80), nullable=False, default="Unit")
    strength: Mapped[str] = mapped_column(String(80), nullable=False, default="Standard")
    unit: Mapped[str] = mapped_column(String(40), nullable=False)
    storage_requirement: Mapped[str] = mapped_column(String(80), nullable=False)
    default_lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    safety_stock_days: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    minimum_shelf_life_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    unit_reference_cost: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    criticality: Mapped[str] = mapped_column(String(40), nullable=False, default="Essential")
    is_essential: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    batches: Mapped[List[InventoryBatch]] = relationship(back_populates="medicine")


class InventoryBatch(Base):
    __tablename__ = "inventory_batches"
    __table_args__ = (
        CheckConstraint("quantity_received >= 0", name="qty_received_non_negative"),
        CheckConstraint("available_quantity >= 0", name="available_qty_non_negative"),
        CheckConstraint("minimum_safety_stock >= 0", name="safety_stock_non_negative"),
        CheckConstraint("average_daily_consumption >= 0", name="avg_daily_non_negative"),
        CheckConstraint("lead_time_days >= 1", name="lead_time_positive"),
        CheckConstraint("expiry_date > manufacturing_date", name="expiry_after_manufacturing"),
        Index("ix_inventory_batches_fac_med", "facility_id", "medicine_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    batch_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    batch_number: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("facilities.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity_received: Mapped[int] = mapped_column(Integer, nullable=False)
    available_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    manufacturing_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    minimum_safety_stock: Mapped[int] = mapped_column(Integer, nullable=False)
    average_daily_consumption: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    last_updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    facility: Mapped[Facility] = relationship(back_populates="batches")
    medicine: Mapped[Medicine] = relationship(back_populates="batches")
    movements: Mapped[List[StockMovement]] = relationship(
        back_populates="batch", cascade="all, delete-orphan", order_by="desc(StockMovement.created_at)"
    )


class StockMovement(Base):
    __tablename__ = "stock_movements"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    movement_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    inventory_batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inventory_batches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    movement_date: Mapped[date] = mapped_column(Date, nullable=False)
    movement_type: Mapped[str] = mapped_column(String(40), nullable=False)
    quantity_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str] = mapped_column(String(300), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    batch: Mapped[InventoryBatch] = relationship(back_populates="movements")


class DailyConsumption(Base):
    __tablename__ = "daily_consumption"
    __table_args__ = (
        UniqueConstraint(
            "facility_id",
            "medicine_id",
            "consumption_date",
            name="uq_daily_consumption_fac_med_date",
        ),
        CheckConstraint("quantity_consumed >= 0", name="qty_consumed_non_negative"),
        Index(
            "ix_daily_consumption_fac_med_date",
            "facility_id",
            "medicine_id",
            "consumption_date",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("facilities.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    consumption_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    quantity_consumed: Mapped[float] = mapped_column(Float, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Supplier(Base):
    __tablename__ = "suppliers"
    __table_args__ = (
        CheckConstraint("average_lead_time_days >= 1", name="supplier_lead_time_positive"),
        CheckConstraint("min_order_units >= 1", name="supplier_min_order_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supplier_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    supplier_name: Mapped[str] = mapped_column(String(200), nullable=False)
    region: Mapped[str] = mapped_column(String(100), nullable=False)
    contact_information: Mapped[str] = mapped_column(String(200), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    average_lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False)
    reliability_score_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=90)
    min_order_units: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    cold_chain_certified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    contract_tier: Mapped[str] = mapped_column(String(40), nullable=False, default="Primary")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class ProcurementOrder(Base):
    __tablename__ = "procurement_orders"
    __table_args__ = (
        CheckConstraint("requested_quantity >= 0", name="requested_qty_non_negative"),
        CheckConstraint(
            "approved_quantity IS NULL OR approved_quantity >= 0",
            name="approved_qty_non_negative",
        ),
        CheckConstraint(
            "status IN ('Draft', 'Pending Approval', 'Approved', 'Ordered', 'Partially Delivered', 'Delivered', 'Cancelled')",
            name="valid_procurement_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("facilities.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    supplier_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    requested_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    approved_quantity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    current_usable_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    safety_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    forecasted_30d_demand: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    urgency: Mapped[str] = mapped_column(String(30), nullable=False, default="High")
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    covered_by_redistribution: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_delivery_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    actual_delivery_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    estimated_stockout_date: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="Pending Approval", index=True
    )
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class StockoutPrediction(Base):
    __tablename__ = "stockout_predictions"
    __table_args__ = (
        CheckConstraint("forecast_horizon_days >= 1", name="horizon_positive"),
        CheckConstraint("available_usable_stock >= 0", name="usable_stock_non_negative"),
        Index("ix_stockout_predictions_fac_med", "facility_id", "medicine_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("facilities.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    inventory_batch_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inventory_batches.id", ondelete="SET NULL"), nullable=True
    )
    prediction_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    forecast_horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_daily_consumption: Mapped[float] = mapped_column(Float, nullable=False)
    available_usable_stock: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_days_remaining: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_stockout_date: Mapped[str] = mapped_column(String(40), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    prediction_method: Mapped[str] = mapped_column(String(140), nullable=False)
    evidence: Mapped[List[str]] = mapped_column(JsonType, nullable=False, default=list)
    model_version: Mapped[str] = mapped_column(String(60), nullable=False, default="ridge-ma-v1-demo")
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class ExpiryAlert(Base):
    __tablename__ = "expiry_alerts"
    __table_args__ = (
        CheckConstraint("quantity_at_risk >= 0", name="qty_at_risk_non_negative"),
        Index(
            "uq_expiry_alerts_active_batch_type",
            "inventory_batch_id",
            "alert_type",
            unique=True,
            postgresql_where=text("resolved_at IS NULL"),
            sqlite_where=text("resolved_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    inventory_batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inventory_batches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    alert_type: Mapped[str] = mapped_column(String(40), nullable=False)
    days_until_expiry: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_at_risk: Mapped[int] = mapped_column(Integer, nullable=False)
    risk_status: Mapped[str] = mapped_column(String(40), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class RedistributionRecommendation(Base):
    __tablename__ = "redistribution_recommendations"
    __table_args__ = (
        CheckConstraint(
            "source_facility_id <> destination_facility_id",
            name="source_dest_distinct",
        ),
        CheckConstraint("proposed_quantity > 0", name="proposed_qty_positive"),
        CheckConstraint(
            "status IN ('Pending Approval', 'Approved', 'Rejected', 'Completed', 'Cancelled')",
            name="valid_recommendation_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    recommendation_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    source_facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("facilities.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    destination_facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("facilities.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    source_batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inventory_batches.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    proposed_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    source_stock_before: Mapped[int] = mapped_column(Integer, nullable=False)
    source_stock_after: Mapped[int] = mapped_column(Integer, nullable=False)
    source_safety_stock: Mapped[int] = mapped_column(Integer, nullable=False)
    destination_stock_before: Mapped[int] = mapped_column(Integer, nullable=False)
    destination_stock_after: Mapped[int] = mapped_column(Integer, nullable=False)
    destination_daily_demand: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    estimated_travel_hours: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    priority: Mapped[str] = mapped_column(String(30), nullable=False, default="High")
    expected_benefit: Mapped[str] = mapped_column(Text, nullable=False)
    recommendation_reason: Mapped[str] = mapped_column(Text, nullable=False)
    validation_results: Mapped[Dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    explainability: Mapped[Dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    alternatives: Mapped[List[Dict[str, Any]]] = mapped_column(JsonType, nullable=False, default=list)
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="Pending Approval", index=True
    )
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class RedistributionTransfer(Base):
    __tablename__ = "redistribution_transfers"
    __table_args__ = (
        CheckConstraint(
            "source_facility_id <> destination_facility_id",
            name="transfer_source_dest_distinct",
        ),
        CheckConstraint("quantity_transferred > 0", name="transfer_qty_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("redistribution_recommendations.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    source_facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("facilities.id", ondelete="RESTRICT"), nullable=False
    )
    destination_facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("facilities.id", ondelete="RESTRICT"), nullable=False
    )
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False
    )
    source_batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inventory_batches.id", ondelete="RESTRICT"), nullable=False
    )
    quantity_transferred: Mapped[int] = mapped_column(Integer, nullable=False)
    transfer_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    received_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="Completed")
    handover_reference: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class SimulationRun(Base):
    __tablename__ = "simulation_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    simulation_name: Mapped[str] = mapped_column(String(160), nullable=False)
    facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("facilities.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    scenario_type: Mapped[str] = mapped_column(String(80), nullable=False)
    input_parameters: Mapped[Dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    projected_results: Mapped[Dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False)


class Profile(Base):
    __tablename__ = "profiles"
    __table_args__ = (
        CheckConstraint(
            "role IN ('Admin', 'Facility Manager', 'Viewer')",
            name="valid_profile_role",
        ),
    )

    # Linked to Supabase auth.users(id) when deployed with Supabase Auth
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False, default="Viewer")
    assigned_facility_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("facilities.id", ondelete="SET NULL"), nullable=True
    )
    auth_provider: Mapped[str] = mapped_column(String(40), nullable=False, default="email")
    email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    verification_token_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    verification_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reset_token_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    reset_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sign_in_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    log_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True
    )
    actor_name: Mapped[str] = mapped_column(String(120), nullable=False)
    user_role: Mapped[str] = mapped_column(String(60), nullable=False)
    action: Mapped[str] = mapped_column(String(160), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(80), nullable=False)
    affected_facility: Mapped[str] = mapped_column(String(160), nullable=False)
    related_medicine: Mapped[str] = mapped_column(String(160), nullable=False)
    previous_values: Mapped[Dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    new_values: Mapped[Dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    decision_reason: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
    request_reference: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class DecisionRecommendation(Base):
    __tablename__ = "decision_recommendations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    decision_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False
    )
    source_facility_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("facilities.id", ondelete="RESTRICT"), nullable=True
    )
    destination_facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("facilities.id", ondelete="RESTRICT"), nullable=False
    )
    proposed_action: Mapped[str] = mapped_column(Text, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(30), nullable=False)
    evidence_status: Mapped[str] = mapped_column(String(60), nullable=False)
    evidence_points: Mapped[List[str]] = mapped_column(JsonType, nullable=False, default=list)
    constraints_checked: Mapped[List[str]] = mapped_column(JsonType, nullable=False, default=list)
    expected_operational_impact: Mapped[str] = mapped_column(Text, nullable=False)
    required_approval_role: Mapped[str] = mapped_column(String(80), nullable=False)
    explainability: Mapped[Optional[Dict[str, Any]]] = mapped_column(JsonType, nullable=True)
    calculation_summary: Mapped[Dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="Pending Approval")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    notification_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(30), nullable=False)
    target_route: Mapped[str] = mapped_column(String(120), nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

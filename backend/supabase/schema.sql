-- ============================================================================
-- MedRelay AI — PostgreSQL / Supabase Database Schema
-- Tagline: Predict Shortages. Prevent Waste. Save Lives.
-- Note: Synthetic Demo Data Ready; No real patient PII is stored.
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Facilities
CREATE TABLE IF NOT EXISTS facilities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    facility_code VARCHAR(32) NOT NULL UNIQUE,
    facility_name VARCHAR(200) NOT NULL,
    short_name VARCHAR(80) NOT NULL,
    facility_type VARCHAR(80) NOT NULL,
    region VARCHAR(100) NOT NULL,
    address VARCHAR(255) NOT NULL,
    district VARCHAR(100) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    bed_capacity INTEGER NOT NULL DEFAULT 0 CHECK (bed_capacity >= 0),
    cold_chain_capable BOOLEAN NOT NULL DEFAULT FALSE,
    contact_information VARCHAR(200) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_demo_data BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Medicines
CREATE TABLE IF NOT EXISTS medicines (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    medicine_code VARCHAR(32) NOT NULL UNIQUE,
    medicine_name VARCHAR(200) NOT NULL,
    generic_name VARCHAR(200) NOT NULL,
    category VARCHAR(100) NOT NULL,
    dosage_form VARCHAR(80) NOT NULL DEFAULT 'Unit',
    strength VARCHAR(80) NOT NULL DEFAULT 'Standard',
    unit VARCHAR(40) NOT NULL,
    storage_requirement VARCHAR(80) NOT NULL,
    default_lead_time_days INTEGER NOT NULL DEFAULT 7 CHECK (default_lead_time_days >= 1),
    safety_stock_days INTEGER NOT NULL DEFAULT 10 CHECK (safety_stock_days >= 0),
    minimum_shelf_life_days INTEGER NOT NULL DEFAULT 7 CHECK (minimum_shelf_life_days >= 0),
    unit_reference_cost DOUBLE PRECISION NOT NULL DEFAULT 10.0 CHECK (unit_reference_cost >= 0),
    criticality VARCHAR(40) NOT NULL DEFAULT 'Essential',
    is_essential BOOLEAN NOT NULL DEFAULT TRUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_demo_data BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_medicines_category ON medicines (category);

-- 3. Inventory Batches (Batch-level tracking; expired stock excluded in views/queries)
CREATE TABLE IF NOT EXISTS inventory_batches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    batch_code VARCHAR(40) NOT NULL UNIQUE,
    batch_number VARCHAR(60) NOT NULL,
    facility_id UUID NOT NULL REFERENCES facilities(id) ON DELETE RESTRICT,
    medicine_id UUID NOT NULL REFERENCES medicines(id) ON DELETE RESTRICT,
    quantity_received INTEGER NOT NULL CHECK (quantity_received >= 0),
    available_quantity INTEGER NOT NULL CHECK (available_quantity >= 0),
    manufacturing_date DATE NOT NULL,
    expiry_date DATE NOT NULL,
    minimum_safety_stock INTEGER NOT NULL CHECK (minimum_safety_stock >= 0),
    average_daily_consumption DOUBLE PRECISION NOT NULL DEFAULT 0.0 CHECK (average_daily_consumption >= 0),
    lead_time_days INTEGER NOT NULL DEFAULT 7 CHECK (lead_time_days >= 1),
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_demo_data BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT ck_inventory_batches_expiry_after_mfg CHECK (expiry_date > manufacturing_date)
);
CREATE INDEX IF NOT EXISTS ix_inventory_batches_facility_id ON inventory_batches (facility_id);
CREATE INDEX IF NOT EXISTS ix_inventory_batches_medicine_id ON inventory_batches (medicine_id);
CREATE INDEX IF NOT EXISTS ix_inventory_batches_expiry_date ON inventory_batches (expiry_date);
CREATE INDEX IF NOT EXISTS ix_inventory_batches_fac_med ON inventory_batches (facility_id, medicine_id);

-- 4. Stock Movements (Batch audit trail)
CREATE TABLE IF NOT EXISTS stock_movements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    movement_code VARCHAR(40) NOT NULL UNIQUE,
    inventory_batch_id UUID NOT NULL REFERENCES inventory_batches(id) ON DELETE CASCADE,
    movement_date DATE NOT NULL,
    movement_type VARCHAR(40) NOT NULL,
    quantity_delta INTEGER NOT NULL,
    note VARCHAR(300) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_stock_movements_batch_id ON stock_movements (inventory_batch_id);

-- 5. Daily Consumption (Unique per facility, medicine, and consumption_date)
CREATE TABLE IF NOT EXISTS daily_consumption (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    facility_id UUID NOT NULL REFERENCES facilities(id) ON DELETE RESTRICT,
    medicine_id UUID NOT NULL REFERENCES medicines(id) ON DELETE RESTRICT,
    consumption_date DATE NOT NULL,
    quantity_consumed DOUBLE PRECISION NOT NULL CHECK (quantity_consumed >= 0),
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_demo_data BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT uq_daily_consumption_fac_med_date UNIQUE (facility_id, medicine_id, consumption_date)
);
CREATE INDEX IF NOT EXISTS ix_daily_consumption_facility_id ON daily_consumption (facility_id);
CREATE INDEX IF NOT EXISTS ix_daily_consumption_medicine_id ON daily_consumption (medicine_id);
CREATE INDEX IF NOT EXISTS ix_daily_consumption_date ON daily_consumption (consumption_date);
CREATE INDEX IF NOT EXISTS ix_daily_consumption_fac_med_date ON daily_consumption (facility_id, medicine_id, consumption_date);

-- 6. Suppliers
CREATE TABLE IF NOT EXISTS suppliers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    supplier_code VARCHAR(32) NOT NULL UNIQUE,
    supplier_name VARCHAR(200) NOT NULL,
    region VARCHAR(100) NOT NULL,
    contact_information VARCHAR(200) NOT NULL,
    address VARCHAR(255) NOT NULL,
    average_lead_time_days INTEGER NOT NULL CHECK (average_lead_time_days >= 1),
    reliability_score_pct INTEGER NOT NULL DEFAULT 90,
    min_order_units INTEGER NOT NULL DEFAULT 20 CHECK (min_order_units >= 1),
    cold_chain_certified BOOLEAN NOT NULL DEFAULT FALSE,
    contract_tier VARCHAR(40) NOT NULL DEFAULT 'Primary',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_demo_data BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 7. Procurement Orders
CREATE TABLE IF NOT EXISTS procurement_orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_number VARCHAR(40) NOT NULL UNIQUE,
    facility_id UUID NOT NULL REFERENCES facilities(id) ON DELETE RESTRICT,
    supplier_id UUID NOT NULL REFERENCES suppliers(id) ON DELETE RESTRICT,
    medicine_id UUID NOT NULL REFERENCES medicines(id) ON DELETE RESTRICT,
    requested_quantity INTEGER NOT NULL CHECK (requested_quantity >= 0),
    approved_quantity INTEGER NULL CHECK (approved_quantity IS NULL OR approved_quantity >= 0),
    current_usable_stock INTEGER NOT NULL DEFAULT 0,
    safety_stock INTEGER NOT NULL DEFAULT 0,
    forecasted_30d_demand INTEGER NOT NULL DEFAULT 0,
    lead_time_days INTEGER NOT NULL DEFAULT 7,
    urgency VARCHAR(30) NOT NULL DEFAULT 'High',
    reason TEXT NOT NULL DEFAULT '',
    covered_by_redistribution BOOLEAN NOT NULL DEFAULT FALSE,
    order_date DATE NOT NULL,
    expected_delivery_date DATE NULL,
    actual_delivery_date DATE NULL,
    estimated_stockout_date VARCHAR(40) NOT NULL DEFAULT '',
    status VARCHAR(40) NOT NULL DEFAULT 'Pending Approval'
        CHECK (status IN ('Draft', 'Pending Approval', 'Approved', 'Ordered', 'Partially Delivered', 'Delivered', 'Cancelled')),
    is_demo_data BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_procurement_orders_status ON procurement_orders (status);
CREATE INDEX IF NOT EXISTS ix_procurement_orders_facility_id ON procurement_orders (facility_id);

-- 8. Stockout Predictions
CREATE TABLE IF NOT EXISTS stockout_predictions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    facility_id UUID NOT NULL REFERENCES facilities(id) ON DELETE RESTRICT,
    medicine_id UUID NOT NULL REFERENCES medicines(id) ON DELETE RESTRICT,
    inventory_batch_id UUID NULL REFERENCES inventory_batches(id) ON DELETE SET NULL,
    prediction_date DATE NOT NULL,
    forecast_horizon_days INTEGER NOT NULL CHECK (forecast_horizon_days >= 1),
    estimated_daily_consumption DOUBLE PRECISION NOT NULL,
    available_usable_stock INTEGER NOT NULL CHECK (available_usable_stock >= 0),
    estimated_days_remaining DOUBLE PRECISION NOT NULL,
    estimated_stockout_date VARCHAR(40) NOT NULL,
    risk_level VARCHAR(30) NOT NULL,
    prediction_method VARCHAR(140) NOT NULL,
    evidence JSONB NOT NULL DEFAULT '[]'::jsonb,
    model_version VARCHAR(60) NOT NULL DEFAULT 'ridge-ma-v1-demo',
    is_demo_data BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_stockout_predictions_prediction_date ON stockout_predictions (prediction_date);
CREATE INDEX IF NOT EXISTS ix_stockout_predictions_fac_med ON stockout_predictions (facility_id, medicine_id);

-- 9. Expiry Alerts (Prevents duplicate active alerts for same batch & alert_type)
CREATE TABLE IF NOT EXISTS expiry_alerts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    inventory_batch_id UUID NOT NULL REFERENCES inventory_batches(id) ON DELETE CASCADE,
    alert_type VARCHAR(40) NOT NULL,
    days_until_expiry INTEGER NOT NULL,
    quantity_at_risk INTEGER NOT NULL CHECK (quantity_at_risk >= 0),
    risk_status VARCHAR(40) NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ NULL,
    is_demo_data BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_expiry_alerts_active_batch_type
    ON expiry_alerts (inventory_batch_id, alert_type)
    WHERE resolved_at IS NULL;

-- 10. Redistribution Recommendations
CREATE TABLE IF NOT EXISTS redistribution_recommendations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    recommendation_code VARCHAR(40) NOT NULL UNIQUE,
    medicine_id UUID NOT NULL REFERENCES medicines(id) ON DELETE RESTRICT,
    source_facility_id UUID NOT NULL REFERENCES facilities(id) ON DELETE RESTRICT,
    destination_facility_id UUID NOT NULL REFERENCES facilities(id) ON DELETE RESTRICT,
    source_batch_id UUID NOT NULL REFERENCES inventory_batches(id) ON DELETE RESTRICT,
    proposed_quantity INTEGER NOT NULL CHECK (proposed_quantity > 0),
    source_stock_before INTEGER NOT NULL,
    source_stock_after INTEGER NOT NULL,
    source_safety_stock INTEGER NOT NULL,
    destination_stock_before INTEGER NOT NULL,
    destination_stock_after INTEGER NOT NULL,
    destination_daily_demand DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    estimated_travel_hours DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    distance_km DOUBLE PRECISION NOT NULL DEFAULT 10.0,
    priority VARCHAR(30) NOT NULL DEFAULT 'High',
    expected_benefit TEXT NOT NULL,
    recommendation_reason TEXT NOT NULL,
    validation_results JSONB NOT NULL DEFAULT '{}'::jsonb,
    explainability JSONB NOT NULL DEFAULT '{}'::jsonb,
    alternatives JSONB NOT NULL DEFAULT '[]'::jsonb,
    status VARCHAR(40) NOT NULL DEFAULT 'Pending Approval'
        CHECK (status IN ('Pending Approval', 'Approved', 'Rejected', 'Completed', 'Cancelled')),
    is_demo_data BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    approved_at TIMESTAMPTZ NULL,
    completed_at TIMESTAMPTZ NULL,
    CONSTRAINT ck_redistribution_source_dest_distinct CHECK (source_facility_id <> destination_facility_id)
);
CREATE INDEX IF NOT EXISTS ix_redistribution_recommendations_status ON redistribution_recommendations (status);
CREATE INDEX IF NOT EXISTS ix_redistribution_recommendations_source_batch ON redistribution_recommendations (source_batch_id);

-- 11. Redistribution Transfers (Unique recommendation_id prevents duplicate execution)
CREATE TABLE IF NOT EXISTS redistribution_transfers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    recommendation_id UUID NOT NULL UNIQUE REFERENCES redistribution_recommendations(id) ON DELETE RESTRICT,
    source_facility_id UUID NOT NULL REFERENCES facilities(id) ON DELETE RESTRICT,
    destination_facility_id UUID NOT NULL REFERENCES facilities(id) ON DELETE RESTRICT,
    medicine_id UUID NOT NULL REFERENCES medicines(id) ON DELETE RESTRICT,
    source_batch_id UUID NOT NULL REFERENCES inventory_batches(id) ON DELETE RESTRICT,
    quantity_transferred INTEGER NOT NULL CHECK (quantity_transferred > 0),
    transfer_date TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    received_date TIMESTAMPTZ NULL,
    status VARCHAR(40) NOT NULL DEFAULT 'Completed',
    handover_reference VARCHAR(80) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_transfer_source_dest_distinct CHECK (source_facility_id <> destination_facility_id)
);

-- 12. Simulation Runs (Isolated from inventory_batches)
CREATE TABLE IF NOT EXISTS simulation_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    simulation_name VARCHAR(160) NOT NULL,
    facility_id UUID NOT NULL REFERENCES facilities(id) ON DELETE RESTRICT,
    medicine_id UUID NOT NULL REFERENCES medicines(id) ON DELETE RESTRICT,
    scenario_type VARCHAR(80) NOT NULL,
    input_parameters JSONB NOT NULL DEFAULT '{}'::jsonb,
    projected_results JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_by VARCHAR(120) NOT NULL
);

-- 13. Users & Roles (Linked to Supabase auth.users when enabled)
CREATE TABLE IF NOT EXISTS profiles (
    id UUID PRIMARY KEY,
    email VARCHAR(255) UNIQUE NULL,
    full_name VARCHAR(160) NOT NULL,
    role VARCHAR(40) NOT NULL DEFAULT 'Viewer' CHECK (role IN ('Admin', 'Facility Manager', 'Viewer')),
    assigned_facility_id UUID NULL REFERENCES facilities(id) ON DELETE SET NULL,
    auth_provider VARCHAR(40) NOT NULL DEFAULT 'email',
    email_verified BOOLEAN NOT NULL DEFAULT FALSE,
    password_hash VARCHAR(255) NULL,
    verification_token_hash VARCHAR(128) NULL,
    verification_expires_at TIMESTAMPTZ NULL,
    reset_token_hash VARCHAR(128) NULL,
    reset_expires_at TIMESTAMPTZ NULL,
    last_sign_in_at TIMESTAMPTZ NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 14. Audit Logs
CREATE TABLE IF NOT EXISTS audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    log_code VARCHAR(40) NOT NULL UNIQUE,
    actor_id UUID NULL REFERENCES profiles(id) ON DELETE SET NULL,
    actor_name VARCHAR(120) NOT NULL,
    user_role VARCHAR(60) NOT NULL,
    action VARCHAR(160) NOT NULL,
    entity_type VARCHAR(80) NOT NULL,
    entity_id VARCHAR(80) NOT NULL,
    affected_facility VARCHAR(160) NOT NULL,
    related_medicine VARCHAR(160) NOT NULL,
    previous_values JSONB NOT NULL DEFAULT '{}'::jsonb,
    new_values JSONB NOT NULL DEFAULT '{}'::jsonb,
    decision_reason TEXT NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    request_reference VARCHAR(80) NOT NULL DEFAULT '',
    is_demo_data BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE INDEX IF NOT EXISTS ix_audit_logs_timestamp ON audit_logs (timestamp DESC);
CREATE INDEX IF NOT EXISTS ix_audit_logs_entity_type ON audit_logs (entity_type);

-- 15. Decision Recommendations (Supporting explainable decision queue)
CREATE TABLE IF NOT EXISTS decision_recommendations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    decision_code VARCHAR(40) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL,
    category VARCHAR(60) NOT NULL,
    medicine_id UUID NOT NULL REFERENCES medicines(id) ON DELETE RESTRICT,
    source_facility_id UUID NULL REFERENCES facilities(id) ON DELETE RESTRICT,
    destination_facility_id UUID NOT NULL REFERENCES facilities(id) ON DELETE RESTRICT,
    proposed_action TEXT NOT NULL,
    risk_level VARCHAR(30) NOT NULL,
    evidence_status VARCHAR(60) NOT NULL,
    evidence_points JSONB NOT NULL DEFAULT '[]'::jsonb,
    constraints_checked JSONB NOT NULL DEFAULT '[]'::jsonb,
    expected_operational_impact TEXT NOT NULL,
    required_approval_role VARCHAR(80) NOT NULL,
    explainability JSONB NULL,
    calculation_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    status VARCHAR(40) NOT NULL DEFAULT 'Pending Approval',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_demo_data BOOLEAN NOT NULL DEFAULT TRUE
);

-- 16. Notifications
CREATE TABLE IF NOT EXISTS notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    notification_code VARCHAR(40) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    severity VARCHAR(30) NOT NULL,
    target_route VARCHAR(120) NOT NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_demo_data BOOLEAN NOT NULL DEFAULT TRUE
);

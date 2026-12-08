-- ============================================================================
-- MedRelay AI — PostgreSQL / Supabase Analytical & Operational Views
-- Note: Expired batches (expiry_date < CURRENT_DATE) are ALWAYS excluded from
-- usable inventory totals.
-- ============================================================================

-- 1. Facility-wise usable inventory
CREATE OR REPLACE VIEW v_facility_usable_inventory AS
SELECT
    f.id AS facility_id,
    f.facility_code,
    f.facility_name,
    f.facility_type,
    f.district,
    COUNT(ib.id) FILTER (WHERE ib.expiry_date >= CURRENT_DATE) AS usable_batch_count,
    COALESCE(SUM(ib.available_quantity) FILTER (WHERE ib.expiry_date >= CURRENT_DATE), 0) AS total_usable_units,
    COALESCE(SUM(ib.available_quantity) FILTER (WHERE ib.expiry_date < CURRENT_DATE), 0) AS expired_quarantined_units,
    COUNT(ib.id) FILTER (
        WHERE ib.expiry_date >= CURRENT_DATE
          AND ib.available_quantity <= ib.minimum_safety_stock
    ) AS batches_at_or_below_safety
FROM facilities f
LEFT JOIN inventory_batches ib ON ib.facility_id = f.id
GROUP BY f.id, f.facility_code, f.facility_name, f.facility_type, f.district;

-- 2. Medicine-wise total usable inventory
CREATE OR REPLACE VIEW v_medicine_total_usable_inventory AS
SELECT
    m.id AS medicine_id,
    m.medicine_code,
    m.medicine_name,
    m.category,
    m.unit,
    m.is_essential,
    COUNT(ib.id) FILTER (WHERE ib.expiry_date >= CURRENT_DATE) AS active_batches,
    COALESCE(SUM(ib.available_quantity) FILTER (WHERE ib.expiry_date >= CURRENT_DATE), 0) AS total_usable_units,
    COALESCE(SUM(ib.available_quantity) FILTER (WHERE ib.expiry_date < CURRENT_DATE), 0) AS total_expired_units,
    ROUND(COALESCE(AVG(ib.average_daily_consumption) FILTER (WHERE ib.expiry_date >= CURRENT_DATE), 0)::numeric, 2) AS avg_daily_consumption
FROM medicines m
LEFT JOIN inventory_batches ib ON ib.medicine_id = m.id
GROUP BY m.id, m.medicine_code, m.medicine_name, m.category, m.unit, m.is_essential;

-- 3. Near-expiry inventory (FEFO ordered; expired batches marked ineligible)
CREATE OR REPLACE VIEW v_near_expiry_inventory AS
SELECT
    ib.id AS batch_id,
    ib.batch_code,
    ib.batch_number,
    f.facility_code,
    f.facility_name,
    m.medicine_code,
    m.medicine_name,
    m.unit,
    ib.available_quantity,
    ib.expiry_date,
    (ib.expiry_date - CURRENT_DATE) AS days_until_expiry,
    CASE
        WHEN ib.expiry_date < CURRENT_DATE THEN 'Expired'
        WHEN (ib.expiry_date - CURRENT_DATE) <= 30 THEN 'Expiring Soon'
        WHEN (ib.expiry_date - CURRENT_DATE) <= 60 THEN 'Watch'
        ELSE 'Normal'
    END AS expiry_status,
    (ib.expiry_date >= CURRENT_DATE AND ib.available_quantity > 0) AS transfer_eligible
FROM inventory_batches ib
JOIN facilities f ON f.id = ib.facility_id
JOIN medicines m ON m.id = ib.medicine_id
WHERE (ib.expiry_date - CURRENT_DATE) <= 60
ORDER BY ib.expiry_date ASC;

-- 4. Facility-wise daily consumption summary (last 30 days)
CREATE OR REPLACE VIEW v_facility_daily_consumption AS
SELECT
    dc.facility_id,
    f.facility_code,
    f.facility_name,
    dc.medicine_id,
    m.medicine_code,
    m.medicine_name,
    COUNT(dc.id) AS logged_days,
    ROUND(AVG(dc.quantity_consumed)::numeric, 2) AS avg_daily_consumption,
    ROUND(SUM(dc.quantity_consumed)::numeric, 2) AS total_consumed_units,
    MAX(dc.consumption_date) AS latest_consumption_date
FROM daily_consumption dc
JOIN facilities f ON f.id = dc.facility_id
JOIN medicines m ON m.id = dc.medicine_id
GROUP BY dc.facility_id, f.facility_code, f.facility_name, dc.medicine_id, m.medicine_code, m.medicine_name;

-- 5. Stockout monitoring view (usable stock only; zero-consumption safe)
CREATE OR REPLACE VIEW v_stockout_monitoring AS
SELECT
    ib.id AS batch_id,
    ib.batch_code,
    f.facility_code,
    f.facility_name,
    m.medicine_code,
    m.medicine_name,
    CASE WHEN ib.expiry_date < CURRENT_DATE THEN 0 ELSE ib.available_quantity END AS usable_quantity,
    ib.minimum_safety_stock,
    ib.average_daily_consumption,
    ib.lead_time_days,
    CASE
        WHEN ib.expiry_date < CURRENT_DATE OR ib.available_quantity = 0 THEN 0.0
        WHEN ib.average_daily_consumption <= 0 THEN 999.0
        ELSE ROUND((ib.available_quantity / ib.average_daily_consumption)::numeric, 1)
    END AS estimated_days_remaining,
    CASE
        WHEN ib.expiry_date < CURRENT_DATE OR ib.available_quantity = 0 THEN 'Critical'
        WHEN ib.average_daily_consumption <= 0 THEN 'Low'
        WHEN (ib.available_quantity / ib.average_daily_consumption) <= GREATEST(5.0, ib.lead_time_days * 0.7) THEN 'Critical'
        WHEN (ib.available_quantity / ib.average_daily_consumption) <= GREATEST(10.0, ib.lead_time_days + 2.0) THEN 'High'
        WHEN (ib.available_quantity / ib.average_daily_consumption) <= 21.0 THEN 'Medium'
        ELSE 'Low'
    END AS risk_level
FROM inventory_batches ib
JOIN facilities f ON f.id = ib.facility_id
JOIN medicines m ON m.id = ib.medicine_id;

-- 6. Pending redistribution proposals
CREATE OR REPLACE VIEW v_pending_redistribution_proposals AS
SELECT
    rr.id,
    rr.recommendation_code,
    m.medicine_code,
    m.medicine_name,
    sf.facility_code AS source_facility_code,
    sf.facility_name AS source_facility_name,
    df.facility_code AS destination_facility_code,
    df.facility_name AS destination_facility_name,
    ib.batch_number,
    ib.expiry_date,
    rr.proposed_quantity,
    rr.source_stock_before,
    rr.source_safety_stock,
    rr.destination_stock_before,
    rr.priority,
    rr.status,
    rr.created_at
FROM redistribution_recommendations rr
JOIN medicines m ON m.id = rr.medicine_id
JOIN facilities sf ON sf.id = rr.source_facility_id
JOIN facilities df ON df.id = rr.destination_facility_id
JOIN inventory_batches ib ON ib.id = rr.source_batch_id
WHERE rr.status IN ('Pending Approval', 'Approved')
ORDER BY rr.created_at DESC;

-- 7. Procurement status summaries
CREATE OR REPLACE VIEW v_procurement_status_summary AS
SELECT
    po.status,
    po.urgency,
    COUNT(po.id) AS order_count,
    COALESCE(SUM(po.requested_quantity), 0) AS total_requested_units,
    COALESCE(SUM(po.approved_quantity), 0) AS total_approved_units,
    COUNT(po.id) FILTER (WHERE po.covered_by_redistribution) AS offset_by_redistribution_count
FROM procurement_orders po
GROUP BY po.status, po.urgency
ORDER BY po.status, po.urgency;

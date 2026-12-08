# MedRelay AI — Entity Relationship Diagram, Constraints & RLS Architecture

**Platform:** MedRelay AI (*Predict Shortages. Prevent Waste. Save Lives.*)  
**Scope:** PostgreSQL 15+ / Supabase relational schema, constraints, analytical views, and Row Level Security (RLS).  
> **Demonstration Notice:** All seeded datasets represent synthetic demonstration records (`is_demo_data = true`). No real patient data is modeled or stored.

---

## 1. Entity Relationship Diagram (Mermaid)

```mermaid
erDiagram
    facilities {
        uuid id PK
        varchar facility_code UK
        varchar facility_name
        varchar short_name
        varchar facility_type
        varchar region
        varchar district
        float latitude
        float longitude
        int bed_capacity
        boolean cold_chain_capable
        boolean is_active
        boolean is_demo_data
    }

    medicines {
        uuid id PK
        varchar medicine_code UK
        varchar medicine_name
        varchar generic_name
        varchar category
        varchar unit
        varchar storage_requirement
        int default_lead_time_days
        int safety_stock_days
        int minimum_shelf_life_days
        boolean is_essential
        boolean is_active
        boolean is_demo_data
    }

    suppliers {
        uuid id PK
        varchar supplier_code UK
        varchar supplier_name
        varchar region
        int average_lead_time_days
        int reliability_score_pct
        int min_order_units
        boolean cold_chain_certified
        varchar contract_tier
        boolean is_active
        boolean is_demo_data
    }

    profiles {
        uuid id PK
        varchar email UK
        varchar full_name
        varchar role
        uuid assigned_facility_id FK
        boolean is_active
    }

    inventory_batches {
        uuid id PK
        varchar batch_code UK
        varchar batch_number
        uuid facility_id FK
        uuid medicine_id FK
        int quantity_received
        int available_quantity
        date manufacturing_date
        date expiry_date
        int minimum_safety_stock
        float average_daily_consumption
        int lead_time_days
        boolean is_demo_data
    }

    stock_movements {
        uuid id PK
        varchar movement_code UK
        uuid inventory_batch_id FK
        date movement_date
        varchar movement_type
        int quantity_delta
        varchar note
    }

    daily_consumption {
        uuid id PK
        uuid facility_id FK
        uuid medicine_id FK
        date consumption_date
        float quantity_consumed
        boolean is_demo_data
    }

    procurement_orders {
        uuid id PK
        varchar order_number UK
        uuid facility_id FK
        uuid supplier_id FK
        uuid medicine_id FK
        int requested_quantity
        int approved_quantity
        int lead_time_days
        varchar urgency
        boolean covered_by_redistribution
        date order_date
        varchar status
        boolean is_demo_data
    }

    stockout_predictions {
        uuid id PK
        uuid facility_id FK
        uuid medicine_id FK
        uuid inventory_batch_id FK
        date prediction_date
        int forecast_horizon_days
        float estimated_daily_consumption
        int available_usable_stock
        float estimated_days_remaining
        varchar risk_level
        jsonb evidence
        boolean is_demo_data
    }

    expiry_alerts {
        uuid id PK
        uuid inventory_batch_id FK
        varchar alert_type
        int days_until_expiry
        int quantity_at_risk
        varchar risk_status
        timestamptz resolved_at
        boolean is_demo_data
    }

    redistribution_recommendations {
        uuid id PK
        varchar recommendation_code UK
        uuid medicine_id FK
        uuid source_facility_id FK
        uuid destination_facility_id FK
        uuid source_batch_id FK
        int proposed_quantity
        int source_stock_before
        int source_safety_stock
        int destination_stock_before
        varchar status
        jsonb validation_results
        jsonb explainability
        boolean is_demo_data
    }

    redistribution_transfers {
        uuid id PK
        uuid recommendation_id FK
        uuid source_facility_id FK
        uuid destination_facility_id FK
        uuid medicine_id FK
        uuid source_batch_id FK
        int quantity_transferred
        timestamptz transfer_date
        varchar status
        varchar handover_reference
    }

    simulation_runs {
        uuid id PK
        varchar simulation_name
        uuid facility_id FK
        uuid medicine_id FK
        varchar scenario_type
        jsonb input_parameters
        jsonb projected_results
        varchar created_by
    }

    decision_recommendations {
        uuid id PK
        varchar decision_code UK
        uuid medicine_id FK
        uuid source_facility_id FK
        uuid destination_facility_id FK
        varchar category
        varchar risk_level
        varchar status
        boolean is_demo_data
    }

    audit_logs {
        uuid id PK
        varchar log_code UK
        uuid actor_id FK
        varchar actor_name
        varchar user_role
        varchar action
        varchar entity_type
        varchar entity_id
        jsonb previous_values
        jsonb new_values
        timestamptz timestamp
        boolean is_demo_data
    }

    notifications {
        uuid id PK
        varchar notification_code UK
        varchar title
        varchar severity
        varchar target_route
        boolean is_read
        boolean is_demo_data
    }

    facilities ||--o{ inventory_batches : "holds"
    medicines ||--o{ inventory_batches : "stocked as"
    inventory_batches ||--o{ stock_movements : "logs"
    inventory_batches ||--o{ expiry_alerts : "triggers"
    inventory_batches ||--o{ stockout_predictions : "evaluates"
    facilities ||--o{ daily_consumption : "records"
    medicines ||--o{ daily_consumption : "consumed at"
    facilities ||--o{ procurement_orders : "orders"
    suppliers ||--o{ procurement_orders : "supplies"
    medicines ||--o{ procurement_orders : "ordered"
    facilities ||--o{ redistribution_recommendations : "source/destination"
    medicines ||--o{ redistribution_recommendations : "reallocated"
    inventory_batches ||--o{ redistribution_recommendations : "sourced from"
    redistribution_recommendations ||--o| redistribution_transfers : "executed via"
    facilities ||--o{ simulation_runs : "simulates"
    medicines ||--o{ simulation_runs : "modeled"
    facilities ||--o{ profiles : "assigned facility"
    profiles ||--o{ audit_logs : "performs"
    facilities ||--o{ decision_recommendations : "targets"
    medicines ||--o{ decision_recommendations : "concerns"
```

---

## 2. Core Relationships & Referential Integrity Rules

| Parent Table | Child Table | Foreign Key(s) | Delete Rule | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `facilities` | `inventory_batches` | `facility_id` | `RESTRICT` | Prevents deleting facilities with active stock lots |
| `medicines` | `inventory_batches` | `medicine_id` | `RESTRICT` | Preserves catalog lineage for batches |
| `inventory_batches` | `stock_movements` | `inventory_batch_id` | `CASCADE` | Cleans up child movement lines only when a demo batch is explicitly deleted |
| `inventory_batches` | `expiry_alerts` | `inventory_batch_id` | `CASCADE` | Ties expiry risk alerts directly to their physical batch |
| `inventory_batches` | `stockout_predictions` | `inventory_batch_id` | `SET NULL` | Preserves historical prediction logs even if an unreferenced batch is removed |
| `facilities`, `medicines` | `daily_consumption` | `facility_id`, `medicine_id` | `RESTRICT` | Maintains continuous historical demand series |
| `facilities`, `suppliers`, `medicines` | `procurement_orders` | `facility_id`, `supplier_id`, `medicine_id` | `RESTRICT` | Protects procurement records from orphaned references |
| `facilities`, `medicines`, `inventory_batches` | `redistribution_recommendations` | `source_facility_id`, `destination_facility_id`, `medicine_id`, `source_batch_id` | `RESTRICT` | Guarantees every proposal resolves to valid facilities, medicine, and source lot |
| `redistribution_recommendations` | `redistribution_transfers` | `recommendation_id` (`UNIQUE`) | `RESTRICT` | Enforces 1:1 maximum execution per approved recommendation |
| `facilities` | `profiles` | `assigned_facility_id` | `SET NULL` | Allows facility deactivation without breaking auth profile records |
| `profiles` | `audit_logs` | `actor_id` | `SET NULL` | Preserves immutable audit history even if an account is retired |

---

## 3. Data Integrity & Domain Constraints

### `inventory_batches`
- `available_quantity >= 0` & `quantity_received >= 0` — prevents negative inventory at the SQL engine layer.
- `minimum_safety_stock >= 0` & `average_daily_consumption >= 0` & `lead_time_days >= 1`.
- `expiry_date > manufacturing_date` — guarantees valid lot shelf-life dates.
- Composite index `ix_inventory_batches_fac_med (facility_id, medicine_id)` and `ix_inventory_batches_expiry_date` accelerate FEFO and stockout scans.

### `daily_consumption`
- `UNIQUE (facility_id, medicine_id, consumption_date)` (`uq_daily_consumption_fac_med_date`) — prevents duplicate daily entries per facility/medicine/date.
- `quantity_consumed >= 0` — prevents negative usage numbers.
- Composite index `ix_daily_consumption_fac_med_date (facility_id, medicine_id, consumption_date)` supports fast bounded 90-day / 14-day forecasting window queries.

### `expiry_alerts`
- Partial unique index `uq_expiry_alerts_active_batch_type` on `(inventory_batch_id, alert_type) WHERE resolved_at IS NULL` — ensures only one open alert of a given severity exists per batch at a time while preserving resolved historical alerts.

### `redistribution_recommendations` & `redistribution_transfers`
- `source_facility_id <> destination_facility_id` — prevents same-facility self-transfers.
- `proposed_quantity > 0` / `quantity_transferred > 0` — blocks zero/negative transfer quantities.
- `status IN ('Pending Approval', 'Approved', 'Rejected', 'Completed', 'Cancelled')` — restricts lifecycle transitions.
- `redistribution_transfers.recommendation_id UNIQUE` — database-level protection against double-completing the same transfer proposal.

### `procurement_orders`
- `requested_quantity >= 0`, `approved_quantity IS NULL OR approved_quantity >= 0`.
- `status IN ('Draft', 'Pending Approval', 'Approved', 'Ordered', 'Partially Delivered', 'Delivered', 'Cancelled')`.
  - Repository status mapping preserves frontend/service compatibility (`Pending Approval` ↔ `Recommended`, `Draft` ↔ `Draft Order`).

### `profiles`
- `role IN ('Admin', 'Facility Manager', 'Viewer')`.
- Trigger `trg_prevent_profile_privilege_escalation` blocks non-Admin `authenticated` / `anon` updates to `role` or `assigned_facility_id`.

---

## 4. Analytical & Operational Views (`backend/supabase/views.sql`)

| View | Purpose | Critical Safety Rule |
| :--- | :--- | :--- |
| `v_facility_usable_inventory` | Per-facility usable vs expired quarantined stock totals | Excludes `expiry_date < CURRENT_DATE` from `total_usable_units` |
| `v_medicine_total_usable_inventory` | Network-wide usable stock per medicine | Excludes expired stock from usable counts |
| `v_near_expiry_inventory` | FEFO-ordered batches expiring within 60 days | Flags `transfer_eligible = FALSE` for expired or zero-qty batches |
| `v_facility_daily_consumption` | Aggregated daily consumption stats per facility & medicine | Joins `daily_consumption` with facility/medicine metadata |
| `v_stockout_monitoring` | Days remaining and risk tier per batch | Treats expired batches as `0` usable stock and `0.0` consumption as `999.0` days (`Low`) |
| `v_pending_redistribution_proposals` | Active `Pending Approval` and `Approved` route queue | Joins source/dest facilities and source batch expiry |
| `v_procurement_status_summary` | Order counts, requested/approved units, redistribution offset counts | Summarizes `procurement_orders` by status & urgency |

---

## 5. Supabase Row Level Security (RLS) Matrix (`backend/supabase/rls_policies.sql`)

RLS is enabled on all 16 application tables:

| Table Group | `Viewer` | `Facility Manager` | `Admin` |
| :--- | :--- | :--- | :--- |
| `facilities`, `medicines`, `suppliers` | Read (`SELECT`) | Read (`SELECT`) | Full (`SELECT`, `INSERT`, `UPDATE`, `DELETE`) |
| `inventory_batches`, `daily_consumption`, `procurement_orders` | Read (`SELECT`) | Read all + Write where `facility_id = medrelay_user_facility_id()` | Full |
| `stock_movements` | Read (`SELECT`) | Read all + `INSERT` for assigned facility batches | Full |
| `redistribution_recommendations`, `redistribution_transfers` | Read (`SELECT`) | Read all + Write/Insert where `source_facility_id` or `destination_facility_id` matches assigned facility | Full |
| `stockout_predictions`, `expiry_alerts` | Read (`SELECT`) | Read (`SELECT`) | Full |
| `simulation_runs` | Read + `INSERT` (isolated) | Read + `INSERT` (isolated) | Full |
| `decision_recommendations` | Read (`SELECT`) | Read all + Write for assigned destination facility | Full |
| `profiles` | Read/Update own name only (trigger blocks role/facility escalation) | Read/Update own name only | Full |
| `audit_logs` | Read (`SELECT`) — no `UPDATE` or `DELETE` | Read (`SELECT`) — no `UPDATE` or `DELETE` | Read + `INSERT` only (immutable log) |
| `notifications` | Read + mark read (`UPDATE`) | Read + mark read (`UPDATE`) | Full |

> **Security Rule:** `SUPABASE_SERVICE_ROLE_KEY` bypasses RLS and is strictly confined to backend server environments. It must never be exposed in frontend `VITE_*` variables or client bundles.

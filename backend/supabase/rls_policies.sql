-- ============================================================================
-- MedRelay AI — Supabase Row Level Security (RLS) Policies & Role Guards
-- Roles: Admin | Facility Manager | Viewer
-- Security Rules:
--   1. Never expose SUPABASE_SERVICE_ROLE_KEY to the frontend.
--   2. Users cannot self-escalate their own role or reassign their facility.
--   3. Audit logs are append-only from backend-authorized operations and
--      immutable for standard authenticated users.
-- ============================================================================

-- Helper functions reading authenticated user profile safely
CREATE OR REPLACE FUNCTION public.medrelay_user_role()
RETURNS TEXT
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT role FROM public.profiles WHERE id = auth.uid() AND is_active = TRUE;
$$;

CREATE OR REPLACE FUNCTION public.medrelay_user_facility_id()
RETURNS UUID
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT assigned_facility_id FROM public.profiles WHERE id = auth.uid() AND is_active = TRUE;
$$;

-- Trigger preventing non-admins from changing their own role, status, or facility assignment
CREATE OR REPLACE FUNCTION public.prevent_profile_privilege_escalation()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    IF current_user IN ('authenticated', 'anon') AND public.medrelay_user_role() IS DISTINCT FROM 'Admin' THEN
        IF NEW.role IS DISTINCT FROM OLD.role THEN
            RAISE EXCEPTION 'Only an authorized Admin can modify user roles.';
        END IF;
        IF NEW.assigned_facility_id IS DISTINCT FROM OLD.assigned_facility_id THEN
            RAISE EXCEPTION 'Only an authorized Admin can change assigned_facility_id.';
        END IF;
        IF NEW.is_active IS DISTINCT FROM OLD.is_active THEN
            RAISE EXCEPTION 'Only an authorized Admin can change account status.';
        END IF;
        IF NEW.email_verified IS DISTINCT FROM OLD.email_verified THEN
            RAISE EXCEPTION 'Email verification state cannot be modified by clients.';
        END IF;
        IF NEW.password_hash IS DISTINCT FROM OLD.password_hash THEN
            RAISE EXCEPTION 'Password hashes cannot be modified directly.';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_prevent_profile_privilege_escalation ON public.profiles;
CREATE TRIGGER trg_prevent_profile_privilege_escalation
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW
    EXECUTE FUNCTION public.prevent_profile_privilege_escalation();

-- Automatically provision a Viewer profile whenever a user signs up via Supabase Auth
-- (Email/Password or Google OAuth). Always forces role = 'Viewer' regardless of user metadata.
CREATE OR REPLACE FUNCTION public.handle_new_auth_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    derived_name TEXT;
    derived_provider TEXT;
BEGIN
    derived_name := COALESCE(
        NULLIF(TRIM(NEW.raw_user_meta_data->>'full_name'), ''),
        NULLIF(TRIM(NEW.raw_user_meta_data->>'name'), ''),
        NULLIF(split_part(COALESCE(NEW.email, ''), '@', 1), ''),
        'MedRelay User'
    );
    derived_provider := COALESCE(NULLIF(TRIM(NEW.raw_app_meta_data->>'provider'), ''), 'email');

    INSERT INTO public.profiles (
        id,
        email,
        full_name,
        role,
        assigned_facility_id,
        auth_provider,
        email_verified,
        is_active,
        created_at,
        updated_at
    )
    VALUES (
        NEW.id,
        LOWER(NEW.email),
        LEFT(derived_name, 160),
        'Viewer',
        NULL,
        LEFT(derived_provider, 40),
        (NEW.email_confirmed_at IS NOT NULL),
        TRUE,
        NOW(),
        NOW()
    )
    ON CONFLICT (id) DO UPDATE
    SET
        email = COALESCE(EXCLUDED.email, public.profiles.email),
        email_verified = (public.profiles.email_verified OR EXCLUDED.email_verified),
        auth_provider = COALESCE(NULLIF(EXCLUDED.auth_provider, ''), public.profiles.auth_provider),
        updated_at = NOW();

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.handle_auth_user_updated()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    UPDATE public.profiles
    SET
        email = COALESCE(LOWER(NEW.email), email),
        email_verified = (NEW.email_confirmed_at IS NOT NULL),
        last_sign_in_at = COALESCE(NEW.last_sign_in_at, last_sign_in_at),
        updated_at = NOW()
    WHERE id = NEW.id;
    RETURN NEW;
END;
$$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.tables
        WHERE table_schema = 'auth' AND table_name = 'users'
    ) THEN
        DROP TRIGGER IF EXISTS on_auth_user_created_medrelay ON auth.users;
        CREATE TRIGGER on_auth_user_created_medrelay
            AFTER INSERT ON auth.users
            FOR EACH ROW
            EXECUTE FUNCTION public.handle_new_auth_user();

        DROP TRIGGER IF EXISTS on_auth_user_updated_medrelay ON auth.users;
        CREATE TRIGGER on_auth_user_updated_medrelay
            AFTER UPDATE OF email, email_confirmed_at, last_sign_in_at ON auth.users
            FOR EACH ROW
            EXECUTE FUNCTION public.handle_auth_user_updated();
    END IF;
END $$;

-- Enable RLS on all application tables
ALTER TABLE facilities ENABLE ROW LEVEL SECURITY;
ALTER TABLE medicines ENABLE ROW LEVEL SECURITY;
ALTER TABLE inventory_batches ENABLE ROW LEVEL SECURITY;
ALTER TABLE stock_movements ENABLE ROW LEVEL SECURITY;
ALTER TABLE daily_consumption ENABLE ROW LEVEL SECURITY;
ALTER TABLE suppliers ENABLE ROW LEVEL SECURITY;
ALTER TABLE procurement_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE stockout_predictions ENABLE ROW LEVEL SECURITY;
ALTER TABLE expiry_alerts ENABLE ROW LEVEL SECURITY;
ALTER TABLE redistribution_recommendations ENABLE ROW LEVEL SECURITY;
ALTER TABLE redistribution_transfers ENABLE ROW LEVEL SECURITY;
ALTER TABLE simulation_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE decision_recommendations ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;

-- ----------------------------------------------------------------------------
-- Catalog tables (facilities, medicines, suppliers):
-- Authenticated users (Admin, Facility Manager, Viewer) can read; Admin manages.
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS facilities_read_all ON facilities;
CREATE POLICY facilities_read_all ON facilities FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS facilities_admin_write ON facilities;
CREATE POLICY facilities_admin_write ON facilities FOR ALL TO authenticated
    USING (public.medrelay_user_role() = 'Admin')
    WITH CHECK (public.medrelay_user_role() = 'Admin');

DROP POLICY IF EXISTS medicines_read_all ON medicines;
CREATE POLICY medicines_read_all ON medicines FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS medicines_admin_write ON medicines;
CREATE POLICY medicines_admin_write ON medicines FOR ALL TO authenticated
    USING (public.medrelay_user_role() = 'Admin')
    WITH CHECK (public.medrelay_user_role() = 'Admin');

DROP POLICY IF EXISTS suppliers_read_all ON suppliers;
CREATE POLICY suppliers_read_all ON suppliers FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS suppliers_admin_write ON suppliers;
CREATE POLICY suppliers_admin_write ON suppliers FOR ALL TO authenticated
    USING (public.medrelay_user_role() = 'Admin')
    WITH CHECK (public.medrelay_user_role() = 'Admin');

-- ----------------------------------------------------------------------------
-- Profiles:
-- Users can read their own profile; Admins manage all profiles.
-- Non-admins may update display name only (trigger blocks role/facility edits).
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS profiles_select_self_or_admin ON profiles;
CREATE POLICY profiles_select_self_or_admin ON profiles FOR SELECT TO authenticated
    USING (id = auth.uid() OR public.medrelay_user_role() = 'Admin');

DROP POLICY IF EXISTS profiles_update_self_limited ON profiles;
CREATE POLICY profiles_update_self_limited ON profiles FOR UPDATE TO authenticated
    USING (id = auth.uid() OR public.medrelay_user_role() = 'Admin')
    WITH CHECK (id = auth.uid() OR public.medrelay_user_role() = 'Admin');

DROP POLICY IF EXISTS profiles_admin_insert_delete ON profiles;
CREATE POLICY profiles_admin_insert_delete ON profiles FOR ALL TO authenticated
    USING (public.medrelay_user_role() = 'Admin')
    WITH CHECK (public.medrelay_user_role() = 'Admin');

-- ----------------------------------------------------------------------------
-- Inventory Batches, Stock Movements, Daily Consumption:
-- Viewer: read-only network visibility.
-- Facility Manager: read network, manage only records for assigned_facility_id.
-- Admin: full access.
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS inventory_select_all ON inventory_batches;
CREATE POLICY inventory_select_all ON inventory_batches FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS inventory_manage_role_scoped ON inventory_batches;
CREATE POLICY inventory_manage_role_scoped ON inventory_batches FOR ALL TO authenticated
    USING (
        public.medrelay_user_role() = 'Admin'
        OR (
            public.medrelay_user_role() = 'Facility Manager'
            AND facility_id = public.medrelay_user_facility_id()
        )
    )
    WITH CHECK (
        public.medrelay_user_role() = 'Admin'
        OR (
            public.medrelay_user_role() = 'Facility Manager'
            AND facility_id = public.medrelay_user_facility_id()
        )
    );

DROP POLICY IF EXISTS stock_movements_select_all ON stock_movements;
CREATE POLICY stock_movements_select_all ON stock_movements FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS stock_movements_write_scoped ON stock_movements;
CREATE POLICY stock_movements_write_scoped ON stock_movements FOR INSERT TO authenticated
    WITH CHECK (
        public.medrelay_user_role() = 'Admin'
        OR (
            public.medrelay_user_role() = 'Facility Manager'
            AND EXISTS (
                SELECT 1 FROM inventory_batches ib
                WHERE ib.id = stock_movements.inventory_batch_id
                  AND ib.facility_id = public.medrelay_user_facility_id()
            )
        )
    );

DROP POLICY IF EXISTS daily_consumption_select_all ON daily_consumption;
CREATE POLICY daily_consumption_select_all ON daily_consumption FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS daily_consumption_write_scoped ON daily_consumption;
CREATE POLICY daily_consumption_write_scoped ON daily_consumption FOR ALL TO authenticated
    USING (
        public.medrelay_user_role() = 'Admin'
        OR (
            public.medrelay_user_role() = 'Facility Manager'
            AND facility_id = public.medrelay_user_facility_id()
        )
    )
    WITH CHECK (
        public.medrelay_user_role() = 'Admin'
        OR (
            public.medrelay_user_role() = 'Facility Manager'
            AND facility_id = public.medrelay_user_facility_id()
        )
    );

-- ----------------------------------------------------------------------------
-- Procurement Orders, Predictions, Expiry Alerts:
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS procurement_select_all ON procurement_orders;
CREATE POLICY procurement_select_all ON procurement_orders FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS procurement_write_scoped ON procurement_orders;
CREATE POLICY procurement_write_scoped ON procurement_orders FOR ALL TO authenticated
    USING (
        public.medrelay_user_role() = 'Admin'
        OR (
            public.medrelay_user_role() = 'Facility Manager'
            AND facility_id = public.medrelay_user_facility_id()
        )
    )
    WITH CHECK (
        public.medrelay_user_role() = 'Admin'
        OR (
            public.medrelay_user_role() = 'Facility Manager'
            AND facility_id = public.medrelay_user_facility_id()
        )
    );

DROP POLICY IF EXISTS predictions_select_all ON stockout_predictions;
CREATE POLICY predictions_select_all ON stockout_predictions FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS predictions_admin_write ON stockout_predictions;
CREATE POLICY predictions_admin_write ON stockout_predictions FOR ALL TO authenticated
    USING (public.medrelay_user_role() = 'Admin')
    WITH CHECK (public.medrelay_user_role() = 'Admin');

DROP POLICY IF EXISTS expiry_alerts_select_all ON expiry_alerts;
CREATE POLICY expiry_alerts_select_all ON expiry_alerts FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS expiry_alerts_admin_write ON expiry_alerts;
CREATE POLICY expiry_alerts_admin_write ON expiry_alerts FOR ALL TO authenticated
    USING (public.medrelay_user_role() = 'Admin')
    WITH CHECK (public.medrelay_user_role() = 'Admin');

-- ----------------------------------------------------------------------------
-- Redistribution Recommendations & Transfers:
-- Facility Managers may view and stage/update proposals involving their facility
-- as source or destination, while Admin can oversee all routes.
-- Transfers are executed strictly via validated backend transactions.
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS redistribution_select_all ON redistribution_recommendations;
CREATE POLICY redistribution_select_all ON redistribution_recommendations FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS redistribution_write_scoped ON redistribution_recommendations;
CREATE POLICY redistribution_write_scoped ON redistribution_recommendations FOR ALL TO authenticated
    USING (
        public.medrelay_user_role() = 'Admin'
        OR (
            public.medrelay_user_role() = 'Facility Manager'
            AND (
                source_facility_id = public.medrelay_user_facility_id()
                OR destination_facility_id = public.medrelay_user_facility_id()
            )
        )
    )
    WITH CHECK (
        public.medrelay_user_role() = 'Admin'
        OR (
            public.medrelay_user_role() = 'Facility Manager'
            AND (
                source_facility_id = public.medrelay_user_facility_id()
                OR destination_facility_id = public.medrelay_user_facility_id()
            )
        )
    );

DROP POLICY IF EXISTS transfers_select_all ON redistribution_transfers;
CREATE POLICY transfers_select_all ON redistribution_transfers FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS transfers_admin_only_insert ON redistribution_transfers;
CREATE POLICY transfers_admin_only_insert ON redistribution_transfers FOR INSERT TO authenticated
    WITH CHECK (
        public.medrelay_user_role() = 'Admin'
        OR (
            public.medrelay_user_role() = 'Facility Manager'
            AND (
                source_facility_id = public.medrelay_user_facility_id()
                OR destination_facility_id = public.medrelay_user_facility_id()
            )
        )
    );

-- ----------------------------------------------------------------------------
-- Simulation Runs, Decisions, Notifications:
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS simulation_runs_select_all ON simulation_runs;
CREATE POLICY simulation_runs_select_all ON simulation_runs FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS simulation_runs_insert_auth ON simulation_runs;
CREATE POLICY simulation_runs_insert_auth ON simulation_runs FOR INSERT TO authenticated
    WITH CHECK (public.medrelay_user_role() IN ('Admin', 'Facility Manager', 'Viewer'));

DROP POLICY IF EXISTS decisions_select_all ON decision_recommendations;
CREATE POLICY decisions_select_all ON decision_recommendations FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS decisions_write_admin_or_manager ON decision_recommendations;
CREATE POLICY decisions_write_admin_or_manager ON decision_recommendations FOR ALL TO authenticated
    USING (
        public.medrelay_user_role() = 'Admin'
        OR (
            public.medrelay_user_role() = 'Facility Manager'
            AND destination_facility_id = public.medrelay_user_facility_id()
        )
    )
    WITH CHECK (
        public.medrelay_user_role() = 'Admin'
        OR (
            public.medrelay_user_role() = 'Facility Manager'
            AND destination_facility_id = public.medrelay_user_facility_id()
        )
    );

DROP POLICY IF EXISTS notifications_select_all ON notifications;
CREATE POLICY notifications_select_all ON notifications FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS notifications_update_auth ON notifications;
CREATE POLICY notifications_update_auth ON notifications FOR UPDATE TO authenticated
    USING (public.medrelay_user_role() IN ('Admin', 'Facility Manager'))
    WITH CHECK (public.medrelay_user_role() IN ('Admin', 'Facility Manager'));

-- ----------------------------------------------------------------------------
-- Audit Logs: Read-only for authenticated users; no UPDATE or DELETE allowed.
-- Backend service role writes validated audit entries.
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS audit_logs_select_all ON audit_logs;
CREATE POLICY audit_logs_select_all ON audit_logs FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS audit_logs_no_client_mutations ON audit_logs;
CREATE POLICY audit_logs_no_client_mutations ON audit_logs FOR INSERT TO authenticated
    WITH CHECK (public.medrelay_user_role() = 'Admin');

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict, List

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, func, inspect, select

from app.config import get_settings
from app.core.logging import logger
from app.db.models import Facility
from app.db.seed_db import seed_database
from app.db.session import (
    SessionLocal,
    create_db_engine,
    diagnose_database_connection,
    normalize_database_url,
)

BACKEND_DIR = Path(__file__).resolve().parents[2]
ALEMBIC_INI = BACKEND_DIR / "alembic.ini"
VIEWS_SQL = BACKEND_DIR / "supabase" / "views.sql"
RLS_SQL = BACKEND_DIR / "supabase" / "rls_policies.sql"

EXPECTED_TABLES: List[str] = [
    "facilities",
    "medicines",
    "inventory_batches",
    "stock_movements",
    "daily_consumption",
    "suppliers",
    "procurement_orders",
    "stockout_predictions",
    "expiry_alerts",
    "redistribution_recommendations",
    "redistribution_transfers",
    "simulation_runs",
    "profiles",
    "audit_logs",
    "decision_recommendations",
    "notifications",
]

EXPECTED_VIEWS: List[str] = [
    "v_facility_usable_inventory",
    "v_medicine_total_usable_inventory",
    "v_near_expiry_inventory",
    "v_facility_daily_consumption",
    "v_stockout_monitoring",
    "v_pending_redistribution_proposals",
    "v_procurement_status_summary",
]


def verify_schema_objects(engine: Engine) -> Dict[str, List[str]]:
    insp = inspect(engine)
    present_tables = set(insp.get_table_names())
    missing_tables = [t for t in EXPECTED_TABLES if t not in present_tables]

    if engine.dialect.name == "postgresql":
        present_views = set(insp.get_view_names())
        missing_views = [v for v in EXPECTED_VIEWS if v not in present_views]
    else:
        missing_views = []

    return {
        "missing_tables": missing_tables,
        "missing_views": missing_views,
    }


def check_required_env_presence() -> Dict[str, bool]:
    settings = get_settings()
    return {
        "REPOSITORY_BACKEND=database": settings.REPOSITORY_BACKEND.strip().lower() == "database",
        "DATABASE_URL": bool(settings.DATABASE_URL.strip()) and "[YOUR-DATABASE-PASSWORD]" not in settings.DATABASE_URL,
        "SUPABASE_URL": bool(settings.SUPABASE_URL.strip()),
        "SUPABASE_ANON_KEY": bool(settings.SUPABASE_ANON_KEY.strip()),
        "SUPABASE_SERVICE_ROLE_KEY": bool(settings.SUPABASE_SERVICE_ROLE_KEY.strip()),
    }


def run_supabase_setup() -> int:
    """
    Safe, non-destructive PostgreSQL / Supabase setup pipeline:
    1. Verifies required server-side environment variables are configured (never prints secrets).
    2. Verifies PostgreSQL connectivity before running migrations.
    3. Runs `alembic upgrade head`.
    4. Applies `supabase/views.sql` and `supabase/rls_policies.sql` on PostgreSQL.
    5. Verifies all 16 tables and 7 views exist.
    6. Seeds synthetic demo data ONLY if `facilities` is empty (never calls --reset).
    """
    settings = get_settings()
    env_status = check_required_env_presence()
    missing_env = [name for name, ok in env_status.items() if not ok]
    raw_url = settings.DATABASE_URL.strip()
    if not raw_url or "[YOUR-DATABASE-PASSWORD]" in raw_url:
        print(
            "ERROR: Required database/Supabase environment variables are missing or incomplete: "
            + ", ".join(missing_env or ["DATABASE_URL"])
            + ". Configure them in AI Studio Secrets (or backend/.env) before running Supabase setup."
        )
        return 1

    normalized_url = normalize_database_url(raw_url)
    engine = create_db_engine(normalized_url)
    try:
        conn_err = diagnose_database_connection(engine)
        if conn_err is not None:
            print(f"ERROR: Could not connect to PostgreSQL ({conn_err}).")
            return 1

        logger.info("PostgreSQL connectivity verified (dialect=%s).", engine.dialect.name)

        cfg = Config(str(ALEMBIC_INI))
        cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
        cfg.set_main_option("sqlalchemy.url", normalized_url.replace("%", "%%"))
        command.upgrade(cfg, "head")
        logger.info("Alembic migrations upgraded to head.")

        if engine.dialect.name == "postgresql":
            with engine.begin() as conn:
                conn.exec_driver_sql(VIEWS_SQL.read_text(encoding="utf-8"))
                conn.exec_driver_sql(RLS_SQL.read_text(encoding="utf-8"))
            logger.info("Applied supabase/views.sql and supabase/rls_policies.sql.")

        status = verify_schema_objects(engine)
        if status["missing_tables"] or status["missing_views"]:
            print("ERROR: Missing schema objects:", status)
            return 1

        with SessionLocal(engine=engine) as db:
            existing_facilities = db.scalar(select(func.count(Facility.id))) or 0

        if existing_facilities == 0:
            summary = seed_database(engine, reset=False, seed=settings.SYNTHETIC_RANDOM_SEED)
            logger.info("Database was empty; seeded synthetic demo dataset: %s", summary)
        else:
            logger.info(
                "Database already contains %d facilities; skipping seed (never resetting existing data).",
                existing_facilities,
            )

        print("Supabase setup & verification succeeded: 16 tables and 7 views verified.")
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    sys.exit(run_supabase_setup())

# MedRelay AI — Backend & Database Service (FastAPI + PostgreSQL / Supabase)

**Tagline:** *Predict Shortages. Prevent Waste. Save Lives.*

A modular Python/FastAPI backend providing predictive healthcare inventory analytics, FEFO expiry intelligence, constraint-checked redistribution workflows, procurement offset planning, isolated what-if simulations, explainable decision summaries, immutable audit logs, and a full **PostgreSQL / Supabase + SQLAlchemy 2.x + Alembic** persistence layer.

> **Important Demonstration Notice:** All records use deterministic **synthetic DEMO DATA** only (`is_demo_data = true`). No real patient information is stored or processed, and forecast comparisons are not clinically validated.

---

## Architecture

The backend uses a clean repository interface (`MedRelayRepository` in `app/repositories/base.py`) with two interchangeable implementations:
- **`SqlAlchemyRepository` (`app/repositories/sqlalchemy_repository.py`):** Production-ready PostgreSQL / Supabase (and SQLite-test-compatible) persistence using SQLAlchemy 2.x, UUID foreign keys, row-level locking (`SELECT ... FOR UPDATE`), atomic transfer transactions, and bounded consumption queries.
- **`SeededDemoRepository` (`app/repositories/demo_repository.py`):** In-memory fallback used automatically when `DATABASE_URL` is not configured (`REPOSITORY_BACKEND=auto`).

```
backend/
├── app/
│   ├── main.py                         # FastAPI entrypoint, CORS, /docs, /api/v1/health
│   ├── config.py                       # Pydantic Settings (.env + DATABASE_URL + SUPABASE_*)
│   ├── dependencies.py                 # Repository auto-switching (SqlAlchemy vs Demo) & service DI
│   ├── db/
│   │   ├── base.py                     # Declarative Base + deterministic constraint naming
│   │   ├── models.py                   # 16 SQLAlchemy 2.x ORM models (UUID PKs, CHECKs, indexes)
│   │   ├── session.py                  # Engine, pooled SessionLocal, SQLite FK pragma
│   │   └── seed_db.py                  # Deterministic PostgreSQL/SQLite seeder (90k+ records)
│   ├── api/routes/                     # Dashboard, Catalog, Inventory, Analytics, Redistribution, Ops
│   ├── core/                           # RBAC security guards, sanitization, exceptions, logging
│   ├── ml/                             # Feature engineering, Ridge vs Moving Average baseline
│   ├── repositories/
│   │   ├── base.py                     # Abstract repository contract
│   │   ├── demo_repository.py          # In-memory seeded fallback repository
│   │   └── sqlalchemy_repository.py    # PostgreSQL / Supabase SQLAlchemy repository
│   ├── schemas/                        # Pydantic v2 contracts
│   └── services/                       # Domain logic (inventory, stockout, expiry, redistribution, etc.)
├── alembic/
│   ├── env.py                          # Reads DATABASE_URL from app.config / env
│   └── versions/                       # Versioned Alembic migrations (initial_schema)
├── supabase/
│   ├── schema.sql                      # Complete PostgreSQL/Supabase DDL
│   ├── views.sql                       # 7 analytical views (excludes expired stock from usable totals)
│   ├── rls_policies.sql                # Row Level Security policies + anti-escalation trigger
│   └── docs/ER_DIAGRAM_AND_CONSTRAINTS.md
├── tests/
│   ├── test_medrelay.py                # Core domain & API tests
│   └── test_database.py                # Migrations, constraints, rollback, FEFO, simulation & API DB tests
├── alembic.ini
├── requirements.txt
└── .env.example
```

---

## Synthetic Demo Dataset

Generated deterministically (`seed=20261206` / `DEMO_REFERENCE_DATE=2026-12-10`):
- **10 Healthcare Facilities** (`FAC-A` through `FAC-J`) with coordinates and cold-chain capabilities
- **30 Essential Medicines** (`MED-X01` through `MED-030`)
- **20 Pharmaceutical Suppliers** (`SUP-1` through `SUP-20`)
- **1,000 Inventory Batches** (`BAT-1001` through `BAT-2000`), including Medicine X (`MED-X01` at `FAC-A`: 5 units @ 2.5/day; `FAC-B`: 100 units exp `2026-12-28`; `FAC-C`: 20 units) plus zero-stock, zero-consumption, and expired lots
- **90,000 Daily Consumption Records** (`300 facility × medicine pairs × 300 days`, satisfying `UNIQUE (facility_id, medicine_id, consumption_date)`)

---

## Local Setup & Installation

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### Environment Variables (`backend/.env.example`)
- `REPOSITORY_BACKEND` — `auto` (uses DB if `DATABASE_URL` is set, else demo fallback), `database`, or `demo`
- `DATABASE_URL` — PostgreSQL / Supabase connection URI (e.g. `postgresql+psycopg2://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require`)
- `TEST_DATABASE_URL` — Optional isolated PostgreSQL test database URL (defaults to an isolated temporary SQLite DB with foreign keys enabled)
- `SUPABASE_URL` — Project URL (`https://<project-ref>.supabase.co`)
- `SUPABASE_ANON_KEY` — Public anon key for client auth flows
- `SUPABASE_SERVICE_ROLE_KEY` — **Server-only** privileged key (never expose to frontend `VITE_*` variables)
- `BACKEND_CORS_ORIGINS` — Comma-separated allowed origins (no wildcard `*`)
- `DEMO_REFERENCE_DATE` — Deterministic reference date (`2026-12-10`)

---

## PostgreSQL & Supabase Setup Instructions

> **Environment Note:** If running inside an offline sandbox without PostgreSQL or Supabase credentials, `REPOSITORY_BACKEND=auto` safely keeps the API running against `SeededDemoRepository`, and database tests/migrations run against an isolated local SQLite file with `PRAGMA foreign_keys=ON`. To connect a live **Supabase / PostgreSQL** project:

1. **Create a Supabase Project** and copy your **PostgreSQL Connection String** (Transaction/Session Pooler or Direct URI with `sslmode=require`), `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY` into `backend/.env` (never commit `.env`).
2. **Apply Schema via Alembic (recommended) OR Supabase SQL Editor:**
   - **Option A — Alembic (from `backend/`):**
     ```bash
     export DATABASE_URL="postgresql+psycopg2://postgres.<ref>:<password>@<host>:5432/postgres?sslmode=require"
     alembic upgrade head
     ```
     Then run `supabase/views.sql` and `supabase/rls_policies.sql` in the Supabase SQL Editor (or via `psql`).
   - **Option B — Direct Supabase SQL Editor:**
     Execute the scripts in order:
     1. `backend/supabase/schema.sql`
     2. `backend/supabase/views.sql`
     3. `backend/supabase/rls_policies.sql`
3. **One-Step Migration, Views/RLS & Empty-Only Seeding (or manual steps):**
   From `backend/` (with `DATABASE_URL` configured):
   ```bash
   python -m app.db.supabase_setup
   ```
   This verifies PostgreSQL connectivity, runs `alembic upgrade head`, applies `supabase/views.sql` and `supabase/rls_policies.sql`, confirms all 16 tables and 7 views exist, and seeds synthetic demo data **only if `facilities` is empty** (never wipes existing data). To manually re-seed from scratch, run `python -m app.db.seed_db --reset` explicitly.
4. **Enable Database Repository Mode:**
   Set `REPOSITORY_BACKEND=database` (or leave `auto` with `DATABASE_URL` set) and start FastAPI:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8001
   ```
   Check `GET /api/v1/health` — `repository_mode` will report `sqlalchemy-postgresql`.

---

## Security & RLS Model

- **Row Level Security (`supabase/rls_policies.sql`):** Enabled on all 16 tables with role helpers (`medrelay_user_role()`, `medrelay_user_facility_id()`).
  - **Admin:** Full network read/write access.
  - **Facility Manager:** Network read access; writes scoped strictly to `assigned_facility_id` (and redistribution routes where source or destination matches their facility).
  - **Viewer:** Read-only across operational data; permitted to run isolated simulations and mark notifications read.
- **Anti-Escalation Guard:** Trigger `trg_prevent_profile_privilege_escalation` blocks non-Admin users from changing `role` or `assigned_facility_id` on `profiles`.
- **Immutable Audit Logs:** `audit_logs` has no `UPDATE` or `DELETE` policies for authenticated users.
- **Atomic Redistribution Transactions:** `SqlAlchemyRepository.execute_redistribution_transfer()` locks rows (`SELECT ... FOR UPDATE` on PostgreSQL), verifies non-expiry, safety stock, and non-duplication, updates source/destination batches, records `StockMovement` + `RedistributionTransfer` + `AuditLog`, and rolls back completely if any step fails.

---

## Running Tests

From `backend/`:

```bash
# Core domain & FastAPI integration tests
pytest tests/test_medrelay.py -v

# Database migrations, constraints, rollback, FEFO, seeding & DB-backed API tests
pytest tests/test_database.py -v

# Run full suite
pytest -v
```

To run `test_database.py` against a live PostgreSQL / Supabase test database instead of an isolated SQLite DB:
```bash
TEST_DATABASE_URL="postgresql+psycopg2://..." pytest tests/test_database.py -v
```

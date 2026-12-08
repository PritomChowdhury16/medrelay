from __future__ import annotations

import argparse
import sys

from app.config import get_settings
from app.core.security import UserRole
from app.db.session import SessionLocal, create_db_engine, normalize_database_url
from app.repositories.sqlalchemy_repository import SqlAlchemyRepository


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Promote an existing MedRelay AI user profile to Admin or Facility Manager."
    )
    parser.add_argument("--email", required=True, help="Registered user email address")
    parser.add_argument(
        "--role",
        default=UserRole.ADMIN.value,
        choices=[r.value for r in UserRole],
        help="Target role to assign (default: Admin)",
    )
    parser.add_argument(
        "--facility",
        default=None,
        help="Optional facility code (e.g. FAC-A) when assigning Facility Manager",
    )
    args = parser.parse_args()

    settings = get_settings()
    if not settings.DATABASE_URL.strip():
        print("ERROR: DATABASE_URL is not configured.")
        return 1

    engine = create_db_engine(normalize_database_url(settings.DATABASE_URL))
    try:
        repo = SqlAlchemyRepository(engine)
        profile = repo.get_profile_by_email(args.email)
        if not profile:
            print(f"ERROR: No profile found for email '{args.email}'. Sign up first.")
            return 1
        updated = repo.update_profile_fields(
            profile["id"],
            {
                "role": args.role,
                "assigned_facility_id": args.facility if args.role == UserRole.FACILITY_MANAGER.value else None,
                "email_verified": True,
                "is_active": True,
            },
        )
        assert updated is not None
        print(f"Updated '{updated['email']}' -> role='{updated['role']}' (id={updated['id']}).")
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    sys.exit(main())

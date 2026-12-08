from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache
from typing import Generator, Optional

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


def normalize_database_url(raw_url: str) -> str:
    """
    Normalizes standard PostgreSQL / Supabase URIs for SQLAlchemy 2.x + psycopg2
    and ensures sslmode=require for hosted Supabase connections.
    """
    url = raw_url.strip()
    if not url:
        return url
    if url.startswith("postgres://"):
        url = "postgresql+psycopg2://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://") :]

    if (".supabase.co" in url or ".pooler.supabase.com" in url) and "sslmode=" not in url:
        separator = "&" if "?" in url else "?"
        url = f"{url}{separator}sslmode=require"
    return url


def _configure_sqlite_foreign_keys(engine: Engine) -> None:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def create_db_engine(database_url: Optional[str] = None, echo: Optional[bool] = None) -> Engine:
    settings = get_settings()
    url = normalize_database_url(database_url or settings.DATABASE_URL)
    if not url:
        raise RuntimeError(
            "DATABASE_URL is not configured. Set DATABASE_URL in environment or use REPOSITORY_BACKEND=demo."
        )
    if "[YOUR-DATABASE-PASSWORD]" in url:
        raise RuntimeError(
            "DATABASE_URL still contains the '[YOUR-DATABASE-PASSWORD]' placeholder. "
            "Replace it with your actual Supabase database password in environment secrets or backend/.env."
        )

    use_echo = settings.DB_ECHO if echo is None else echo
    is_sqlite = url.startswith("sqlite")

    if is_sqlite:
        engine = create_engine(
            url,
            echo=use_echo,
            connect_args={"check_same_thread": False},
            future=True,
        )
        _configure_sqlite_foreign_keys(engine)
        return engine

    # PostgreSQL / Supabase connection pooling
    engine = create_engine(
        url,
        echo=use_echo,
        pool_pre_ping=True,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        future=True,
    )
    return engine


@lru_cache
def get_engine() -> Engine:
    return create_db_engine()


def SessionLocal(engine: Optional[Engine] = None) -> Session:
    bind = engine or get_engine()
    factory = sessionmaker(bind=bind, autoflush=False, autocommit=False, expire_on_commit=False)
    return factory()


@contextmanager
def get_db_session(engine: Optional[Engine] = None) -> Generator[Session, None, None]:
    session = SessionLocal(engine=engine)
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_database_connection(engine: Optional[Engine] = None) -> bool:
    try:
        target = engine or get_engine()
        with target.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def diagnose_database_connection(engine: Optional[Engine] = None) -> Optional[str]:
    """Returns None if PostgreSQL SELECT 1 succeeds, or a credential-redacted error summary."""
    import re

    try:
        target = engine or get_engine()
        with target.connect() as conn:
            conn.execute(text("SELECT 1"))
        return None
    except Exception as exc:
        msg = re.sub(r"://([^:@/\s]+):([^@/\s]+)@", r"://\1:***@", str(exc))
        return f"{exc.__class__.__name__}: {msg}"

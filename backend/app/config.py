from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    APP_NAME: str = "MedRelay AI Backend"
    APP_VERSION: str = "0.1.0-demo"
    ENVIRONMENT: str = "demo"
    API_V1_PREFIX: str = "/api/v1"

    # Comma-separated allowed frontend origins; wildcard '*' intentionally avoided
    BACKEND_CORS_ORIGINS: str = (
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173"
    )

    # Auth & RBAC settings (JWT required on protected routes by default)
    REQUIRE_AUTH: bool = True
    DEMO_AUTH_ENABLED: bool = False
    DEFAULT_DEMO_ROLE: str = "Admin"
    DEFAULT_DEMO_ACTOR: str = "Dr. Elena Vance (Demo)"

    SYNTHETIC_RANDOM_SEED: int = 20261206
    DEMO_REFERENCE_DATE: str = "2026-12-06"

    # Repository mode: "auto" (uses DATABASE_URL if set, else demo), "database", or "demo"
    REPOSITORY_BACKEND: str = "auto"

    # PostgreSQL / Supabase connection settings (all credentials loaded from env)
    DATABASE_URL: str = ""
    TEST_DATABASE_URL: str = ""
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_ECHO: bool = False

    # Supabase Auth / Project settings (NEVER expose SUPABASE_SERVICE_ROLE_KEY or SUPABASE_JWT_SECRET)
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_JWT_SECRET: str = ""

    # Local preview JWT signing secret (falls back to secure in-memory random secret per process)
    AUTH_JWT_SECRET: str = ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    model_config = SettingsConfigDict(
        env_file=(
            ".env",
            str(_BACKEND_DIR / ".env"),
            str(_ROOT_DIR / ".env"),
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        return [
            origin.strip()
            for origin in self.BACKEND_CORS_ORIGINS.split(",")
            if origin.strip() and origin.strip() != "*"
        ]

    @property
    def use_database_repository(self) -> bool:
        mode = self.REPOSITORY_BACKEND.strip().lower()
        if mode == "database":
            return True
        if mode == "demo":
            return False
        return bool(self.DATABASE_URL.strip())

    @property
    def supabase_auth_configured(self) -> bool:
        return bool(self.SUPABASE_URL.strip() and self.SUPABASE_ANON_KEY.strip())

    @property
    def auth_mode(self) -> str:
        return "supabase" if self.supabase_auth_configured else "local_preview"


@lru_cache
def get_settings() -> Settings:
    return Settings()

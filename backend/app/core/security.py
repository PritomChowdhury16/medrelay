from __future__ import annotations

from datetime import datetime, timedelta, timezone
from enum import Enum
import hashlib
import hmac
import re
import secrets
from typing import Any, Callable, Dict, Optional

from fastapi import Depends, Header
import httpx
import jwt
from jwt import PyJWKClient
from pydantic import BaseModel

from app.config import get_settings
from app.core.exceptions import AuthenticationError, BusinessValidationError, PermissionDeniedError
from app.repositories.base import MedRelayRepository


class UserRole(str, Enum):
    ADMIN = "Admin"
    FACILITY_MANAGER = "Facility Manager"
    VIEWER = "Viewer"


class AuthenticatedActor(BaseModel):
    id: Optional[str] = None
    email: Optional[str] = None
    name: str
    role: UserRole
    assigned_facility_id: Optional[str] = None
    email_verified: bool = True
    auth_provider: str = "email"
    is_demo_auth: bool = False


# Preserve legacy import alias across service modules
DemoActor = AuthenticatedActor

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_PROCESS_FALLBACK_JWT_SECRET = secrets.token_urlsafe(48)
_JWKS_CLIENTS: Dict[str, PyJWKClient] = {}


def sanitize_text(value: str, max_length: int = 300) -> str:
    cleaned = _CONTROL_CHARS_RE.sub("", value).strip()
    return cleaned[:max_length]


def normalize_email(email: str) -> str:
    cleaned = sanitize_text(email, 255).lower()
    if not _EMAIL_RE.match(cleaned):
        raise BusinessValidationError("Please provide a valid email address.", error_code="INVALID_EMAIL")
    return cleaned


def validate_password_strength(password: str) -> None:
    if len(password) < 8:
        raise BusinessValidationError(
            "Password must be at least 8 characters long.",
            error_code="WEAK_PASSWORD",
        )
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() or not ch.isalnum() for ch in password):
        raise BusinessValidationError(
            "Password must include letters and at least one number or special character.",
            error_code="WEAK_PASSWORD",
        )


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    n, r, p = 16384, 8, 1
    derived = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=64)
    return f"scrypt${n}${r}${p}${salt.hex()}${derived.hex()}"


def verify_password(password: str, encoded_hash: Optional[str]) -> bool:
    if not encoded_hash:
        return False
    parts = encoded_hash.split("$")
    if len(parts) != 6 or parts[0] != "scrypt":
        return False
    try:
        n, r, p = int(parts[1]), int(parts[2]), int(parts[3])
        salt = bytes.fromhex(parts[4])
        expected = bytes.fromhex(parts[5])
    except ValueError:
        return False
    candidate = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=len(expected))
    return hmac.compare_digest(candidate, expected)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def get_local_jwt_secret() -> str:
    configured = get_settings().AUTH_JWT_SECRET.strip()
    return configured if configured else _PROCESS_FALLBACK_JWT_SECRET


def issue_local_token(*, user_id: str, email: str, token_type: str, expires_delta: timedelta) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
        "type": token_type,
        "iss": "medrelay-local",
        "aud": "medrelay-api",
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
        "jti": secrets.token_hex(12),
    }
    return jwt.encode(payload, get_local_jwt_secret(), algorithm="HS256")


def decode_local_token(token: str, *, expected_type: str) -> Dict[str, Any]:
    try:
        claims = jwt.decode(
            token,
            get_local_jwt_secret(),
            algorithms=["HS256"],
            audience="medrelay-api",
            issuer="medrelay-local",
        )
    except jwt.PyJWTError as exc:
        raise AuthenticationError("Invalid or expired session token.", error_code="INVALID_TOKEN") from exc
    if claims.get("type") != expected_type or not claims.get("sub"):
        raise AuthenticationError("Invalid session token type.", error_code="INVALID_TOKEN")
    return claims


def _get_jwks_client(supabase_url: str) -> PyJWKClient:
    base = supabase_url.rstrip("/")
    jwks_url = f"{base}/auth/v1/.well-known/jwks.json"
    client = _JWKS_CLIENTS.get(jwks_url)
    if client is None:
        client = PyJWKClient(jwks_url, cache_keys=True, lifespan=300)
        _JWKS_CLIENTS[jwks_url] = client
    return client


def verify_supabase_jwt(token: str) -> Dict[str, Any]:
    settings = get_settings()
    supabase_url = settings.SUPABASE_URL.strip().rstrip("/")
    if not supabase_url:
        raise AuthenticationError("Supabase authentication is not configured.", error_code="INVALID_TOKEN")

    issuer = f"{supabase_url}/auth/v1"
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as exc:
        raise AuthenticationError("Malformed authentication token.", error_code="INVALID_TOKEN") from exc

    alg = str(header.get("alg", "")).upper()

    # 1. Symmetric HS256 verified with SUPABASE_JWT_SECRET when configured
    if alg == "HS256" and settings.SUPABASE_JWT_SECRET.strip():
        try:
            return jwt.decode(
                token,
                settings.SUPABASE_JWT_SECRET.strip(),
                algorithms=["HS256"],
                audience="authenticated",
                issuer=issuer,
            )
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Invalid or expired Supabase token.", error_code="INVALID_TOKEN") from exc

    # 2. Asymmetric ES256 / RS256 / EdDSA verified via Supabase JWKS endpoint
    if alg in {"ES256", "RS256", "PS256", "EDDSA"}:
        try:
            jwks_client = _get_jwks_client(supabase_url)
            signing_key = jwks_client.get_signing_key_from_jwt(token)
            return jwt.decode(
                token,
                signing_key.key,
                algorithms=[alg],
                audience="authenticated",
                issuer=issuer,
            )
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Invalid or expired Supabase token.", error_code="INVALID_TOKEN") from exc
        except Exception:
            # Fall through to direct Supabase Auth server verification if JWKS fetch is unreachable
            pass

    # 3. Direct verification against Supabase Auth /auth/v1/user (requires valid token & anon apikey)
    anon_key = settings.SUPABASE_ANON_KEY.strip()
    if not anon_key:
        raise AuthenticationError("Supabase verification keys are not configured.", error_code="INVALID_TOKEN")
    try:
        resp = httpx.get(
            f"{issuer}/user",
            headers={
                "Authorization": f"Bearer {token}",
                "apikey": anon_key,
            },
            timeout=5.0,
        )
    except httpx.HTTPError as exc:
        raise AuthenticationError("Unable to verify token with authentication service.", error_code="INVALID_TOKEN") from exc

    if resp.status_code != 200:
        raise AuthenticationError("Invalid or expired authentication token.", error_code="INVALID_TOKEN")

    user_data = resp.json()
    return {
        "sub": user_data.get("id"),
        "email": user_data.get("email"),
        "email_confirmed_at": user_data.get("email_confirmed_at") or user_data.get("confirmed_at"),
        "user_metadata": user_data.get("user_metadata") or {},
        "app_metadata": user_data.get("app_metadata") or {},
    }


def _resolve_repo() -> MedRelayRepository:
    from app.dependencies import get_repository

    return get_repository()


def _profile_to_actor(profile: Dict[str, Any]) -> AuthenticatedActor:
    if not profile.get("is_active", True):
        raise PermissionDeniedError(
            "Your account has been disabled by an administrator.",
            error_code="ACCOUNT_DISABLED",
        )
    role_lookup = {r.value: r for r in UserRole}
    resolved_role = role_lookup.get(profile["role"], UserRole.VIEWER)
    return AuthenticatedActor(
        id=str(profile["id"]),
        email=profile.get("email"),
        name=profile.get("full_name") or profile.get("email") or "MedRelay User",
        role=resolved_role,
        assigned_facility_id=profile.get("assigned_facility_id"),
        email_verified=bool(profile.get("email_verified", False)),
        auth_provider=profile.get("auth_provider") or "email",
        is_demo_auth=False,
    )


def get_current_actor(
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    x_demo_role: Optional[str] = Header(default=None, alias="X-Demo-Role"),
    x_demo_user: Optional[str] = Header(default=None, alias="X-Demo-User"),
) -> AuthenticatedActor:
    """
    Authoritative FastAPI authentication dependency.
    - When Authorization: Bearer <jwt> is present, verifies Supabase JWT (or local preview JWT
      when SUPABASE_URL is unconfigured) and resolves the authoritative DB profile & role.
    - Never falls back to X-Demo-Role when REQUIRE_AUTH=True or DEMO_AUTH_ENABLED=False.
    """
    settings = get_settings()

    if authorization is not None:
        scheme, _, raw_token = authorization.strip().partition(" ")
        if scheme.lower() != "bearer" or not raw_token.strip():
            raise AuthenticationError("Authorization header must use Bearer token format.", error_code="INVALID_TOKEN")
        token = raw_token.strip()
        repo = _resolve_repo()

        if settings.supabase_auth_configured:
            claims = verify_supabase_jwt(token)
            sub = str(claims.get("sub") or "").strip()
            email = str(claims.get("email") or "").strip().lower()
            if not sub or not email:
                raise AuthenticationError("Token is missing required user subject claims.", error_code="INVALID_TOKEN")

            user_meta = claims.get("user_metadata") or {}
            app_meta = claims.get("app_metadata") or {}
            full_name = sanitize_text(
                str(user_meta.get("full_name") or user_meta.get("name") or email.split("@")[0]),
                160,
            )
            provider = sanitize_text(str(app_meta.get("provider") or "email"), 40) or "email"
            email_verified = bool(claims.get("email_confirmed_at") or user_meta.get("email_verified"))

            profile = repo.upsert_supabase_profile(
                user_id=sub,
                email=email,
                full_name=full_name,
                auth_provider=provider,
                email_verified=email_verified,
            )
            return _profile_to_actor(profile)

        # Local preview JWT verification (when SUPABASE_URL is not configured yet)
        claims = decode_local_token(token, expected_type="access")
        profile = repo.get_profile_by_id(str(claims["sub"]))
        if not profile:
            raise AuthenticationError("Authenticated user profile no longer exists.", error_code="INVALID_TOKEN")
        if profile.get("auth_provider") == "email" and not profile.get("email_verified"):
            raise PermissionDeniedError(
                "Please verify your email address before accessing MedRelay AI.",
                error_code="EMAIL_NOT_VERIFIED",
            )
        return _profile_to_actor(profile)

    # Unauthenticated request without Bearer token
    if not settings.REQUIRE_AUTH and settings.DEMO_AUTH_ENABLED:
        raw_role = sanitize_text(x_demo_role, 40) if x_demo_role else settings.DEFAULT_DEMO_ROLE
        role_lookup = {r.value.lower(): r for r in UserRole}
        resolved_role = role_lookup.get(raw_role.lower())
        if resolved_role is None:
            raise PermissionDeniedError(
                f"Unsupported demo role '{raw_role}'. Allowed roles: Admin, Facility Manager, Viewer."
            )
        actor_name = sanitize_text(x_demo_user, 100) if x_demo_user else settings.DEFAULT_DEMO_ACTOR
        return AuthenticatedActor(
            name=actor_name,
            role=resolved_role,
            is_demo_auth=True,
        )

    raise AuthenticationError(
        "Authentication required. Sign in to obtain a valid access token.",
        error_code="AUTHENTICATION_REQUIRED",
    )


def require_roles(*allowed_roles: UserRole) -> Callable[[AuthenticatedActor], AuthenticatedActor]:
    def _checker(actor: AuthenticatedActor = Depends(get_current_actor)) -> AuthenticatedActor:
        if actor.role not in allowed_roles:
            allowed_str = ", ".join(r.value for r in allowed_roles)
            raise PermissionDeniedError(
                f"Role '{actor.role.value}' is not authorized for this operation. Required: {allowed_str}."
            )
        return actor

    return _checker


def assert_facility_scope(actor: AuthenticatedActor, *facility_ids: Optional[str]) -> None:
    """
    When an Admin restricts a Facility Manager to a specific facility (`assigned_facility_id`),
    mutations must involve that assigned facility. Admins and unassigned managers operate network-wide.
    """
    if actor.role != UserRole.FACILITY_MANAGER or not actor.assigned_facility_id:
        return
    clean_ids = {fid for fid in facility_ids if fid}
    if actor.assigned_facility_id not in clean_ids:
        raise PermissionDeniedError(
            f"Facility Manager is scoped to facility '{actor.assigned_facility_id}' and cannot mutate records for other facilities."
        )

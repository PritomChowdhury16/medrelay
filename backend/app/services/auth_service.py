from __future__ import annotations

from datetime import datetime, timedelta, timezone
import secrets
from typing import Any, Dict, List, Optional

from app.config import get_settings
from app.core.exceptions import (
    AuthenticationError,
    BusinessValidationError,
    ConflictStateError,
    PermissionDeniedError,
    ResourceNotFoundError,
)
from app.core.security import (
    AuthenticatedActor,
    UserRole,
    decode_local_token,
    hash_password,
    hash_token,
    issue_local_token,
    normalize_email,
    sanitize_text,
    validate_password_strength,
    verify_password,
)
from app.repositories.base import MedRelayRepository
from app.schemas.auth import (
    AdminRoleUpdateRequest,
    AuthConfigOut,
    LoginRequest,
    ProfileSelfUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
)
from app.services.audit_service import AuditService


class AuthService:
    def __init__(self, repo: MedRelayRepository, audit: AuditService) -> None:
        self._repo = repo
        self._audit = audit

    def get_public_config(self) -> AuthConfigOut:
        settings = get_settings()
        supabase_configured = settings.supabase_auth_configured
        return AuthConfigOut(
            auth_mode=settings.auth_mode,  # type: ignore[arg-type]
            supabase_url=settings.SUPABASE_URL.strip().rstrip("/") if supabase_configured else None,
            supabase_anon_key=settings.SUPABASE_ANON_KEY.strip() if supabase_configured else None,
            google_oauth_enabled=supabase_configured,
            email_verification_required=True,
            password_min_length=8,
        )

    def _to_public_user(self, profile: Dict[str, Any], fac_name_map: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        fac_code = profile.get("assigned_facility_id")
        fac_name: Optional[str] = None
        if fac_code:
            if fac_name_map is not None:
                fac_name = fac_name_map.get(fac_code)
            else:
                fac = self._repo.get_facility(fac_code)
                fac_name = fac["short_name"] if fac else fac_code

        return {
            "id": str(profile["id"]),
            "email": profile.get("email"),
            "full_name": profile.get("full_name") or "MedRelay User",
            "role": profile.get("role") or "Viewer",
            "assigned_facility_id": fac_code,
            "assigned_facility_name": fac_name,
            "auth_provider": profile.get("auth_provider") or "email",
            "email_verified": bool(profile.get("email_verified", False)),
            "is_active": bool(profile.get("is_active", True)),
            "created_at": profile.get("created_at"),
            "last_sign_in_at": profile.get("last_sign_in_at"),
        }

    def _ensure_local_mode(self) -> None:
        if get_settings().supabase_auth_configured:
            raise BusinessValidationError(
                "This workspace uses Supabase Auth directly for password and OAuth authentication.",
                error_code="USE_SUPABASE_CLIENT_AUTH",
            )

    def _should_expose_preview_token(self) -> bool:
        settings = get_settings()
        return (not settings.supabase_auth_configured) and settings.ENVIRONMENT.strip().lower() in {
            "demo",
            "test",
            "development",
        }

    def register_local(self, payload: RegisterRequest) -> Dict[str, Any]:
        self._ensure_local_mode()
        email = normalize_email(payload.email)
        full_name = sanitize_text(payload.full_name, 160)
        if len(full_name) < 2:
            raise BusinessValidationError("Full name must be at least 2 characters long.", error_code="INVALID_NAME")
        validate_password_strength(payload.password)

        existing = self._repo.get_profile_by_email(email)
        if existing:
            raise ConflictStateError("An account with this email already exists.", error_code="EMAIL_ALREADY_EXISTS")

        raw_token = secrets.token_urlsafe(32)
        expires_at = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat().replace("+00:00", "Z")
        pw_hash = hash_password(payload.password)

        created = self._repo.create_local_profile(
            email=email,
            full_name=full_name,
            password_hash=pw_hash,
            verification_token_hash=hash_token(raw_token),
            verification_expires_at=expires_at,
        )

        self._audit.record_event(
            action="User Registered (Viewer)",
            entity_type="Profile",
            entity_id=created["id"],
            user_role="Viewer",
            actor_name=full_name,
            affected_facility="Network",
            related_medicine="Access Control",
            previous_state="Unregistered",
            new_state=f"Viewer (pending email verification: {email})",
            decision_reason="New account created; lowest-privilege Viewer role assigned automatically.",
        )

        return {
            "user": self._to_public_user(created),
            "verification_required": True,
            "preview_verification_token": raw_token if self._should_expose_preview_token() else None,
        }

    def verify_local_email(self, raw_token: str) -> Dict[str, Any]:
        self._ensure_local_mode()
        profile = self._repo.get_profile_by_verification_token_hash(hash_token(raw_token.strip()))
        if not profile:
            raise BusinessValidationError(
                "Verification link is invalid or has already been used.",
                error_code="INVALID_VERIFICATION_TOKEN",
            )
        exp_iso = profile.get("verification_expires_at")
        if exp_iso:
            exp_dt = datetime.fromisoformat(exp_iso.replace("Z", "+00:00"))
            if exp_dt < datetime.now(timezone.utc):
                raise BusinessValidationError(
                    "Verification link has expired. Request a new verification link.",
                    error_code="VERIFICATION_TOKEN_EXPIRED",
                )

        updated = self._repo.update_profile_fields(
            profile["id"],
            {
                "email_verified": True,
                "verification_token_hash": None,
                "verification_expires_at": None,
            },
        )
        assert updated is not None
        self._audit.record_event(
            action="Email Verified",
            entity_type="Profile",
            entity_id=updated["id"],
            user_role=updated["role"],
            actor_name=updated["full_name"],
            affected_facility="Network",
            related_medicine="Access Control",
            previous_state="email_verified=False",
            new_state="email_verified=True",
            decision_reason="User confirmed email ownership via verification token.",
        )
        return self._to_public_user(updated)

    def resend_local_verification(self, email_raw: str) -> Optional[str]:
        self._ensure_local_mode()
        email = normalize_email(email_raw)
        profile = self._repo.get_profile_by_email(email)
        if not profile or not profile.get("password_hash") or profile.get("email_verified"):
            return None
        raw_token = secrets.token_urlsafe(32)
        expires_at = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat().replace("+00:00", "Z")
        self._repo.update_profile_fields(
            profile["id"],
            {
                "verification_token_hash": hash_token(raw_token),
                "verification_expires_at": expires_at,
            },
        )
        return raw_token if self._should_expose_preview_token() else None

    def login_local(self, payload: LoginRequest) -> Dict[str, Any]:
        self._ensure_local_mode()
        email = normalize_email(payload.email)
        profile = self._repo.get_profile_by_email(email)
        if not profile or not verify_password(payload.password, profile.get("password_hash")):
            raise AuthenticationError("Invalid email or password.", error_code="INVALID_CREDENTIALS")
        if not profile.get("is_active", True):
            raise PermissionDeniedError(
                "This account has been disabled by an administrator.",
                error_code="ACCOUNT_DISABLED",
            )
        if not profile.get("email_verified", False):
            raise PermissionDeniedError(
                "Email address not verified yet. Please confirm your email before signing in.",
                error_code="EMAIL_NOT_VERIFIED",
            )

        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        updated = self._repo.update_profile_fields(profile["id"], {"last_sign_in_at": now_iso})
        assert updated is not None

        settings = get_settings()
        access_token = issue_local_token(
            user_id=updated["id"],
            email=updated["email"],
            token_type="access",
            expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        )
        refresh_token = issue_local_token(
            user_id=updated["id"],
            email=updated["email"],
            token_type="refresh",
            expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )

        self._audit.record_event(
            action="User Signed In",
            entity_type="Profile",
            entity_id=updated["id"],
            user_role=updated["role"],
            actor_name=updated["full_name"],
            affected_facility=updated.get("assigned_facility_id") or "Network",
            related_medicine="Access Control",
            previous_state="Signed out",
            new_state=f"Authenticated ({updated['role']})",
            decision_reason="Email & password session established.",
        )

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "user": self._to_public_user(updated),
        }

    def refresh_local_session(self, refresh_cookie: Optional[str]) -> Dict[str, Any]:
        self._ensure_local_mode()
        if not refresh_cookie:
            raise AuthenticationError("No active refresh session.", error_code="NO_REFRESH_SESSION")
        claims = decode_local_token(refresh_cookie, expected_type="refresh")
        profile = self._repo.get_profile_by_id(str(claims["sub"]))
        if not profile or not profile.get("is_active", True) or not profile.get("email_verified", False):
            raise AuthenticationError("Session is no longer valid.", error_code="INVALID_TOKEN")

        settings = get_settings()
        access_token = issue_local_token(
            user_id=profile["id"],
            email=profile["email"] or "",
            token_type="access",
            expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        )
        new_refresh = issue_local_token(
            user_id=profile["id"],
            email=profile["email"] or "",
            token_type="refresh",
            expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
        return {
            "access_token": access_token,
            "refresh_token": new_refresh,
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "user": self._to_public_user(profile),
        }

    def forgot_local_password(self, email_raw: str) -> Optional[str]:
        self._ensure_local_mode()
        email = normalize_email(email_raw)
        profile = self._repo.get_profile_by_email(email)
        if not profile or not profile.get("password_hash") or not profile.get("is_active", True):
            return None

        raw_token = secrets.token_urlsafe(32)
        expires_at = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat().replace("+00:00", "Z")
        self._repo.update_profile_fields(
            profile["id"],
            {
                "reset_token_hash": hash_token(raw_token),
                "reset_expires_at": expires_at,
            },
        )
        return raw_token if self._should_expose_preview_token() else None

    def reset_local_password(self, payload: ResetPasswordRequest) -> Dict[str, Any]:
        self._ensure_local_mode()
        validate_password_strength(payload.new_password)
        profile = self._repo.get_profile_by_reset_token_hash(hash_token(payload.token.strip()))
        if not profile:
            raise BusinessValidationError(
                "Password reset link is invalid or has already been used.",
                error_code="INVALID_RESET_TOKEN",
            )
        exp_iso = profile.get("reset_expires_at")
        if exp_iso:
            exp_dt = datetime.fromisoformat(exp_iso.replace("Z", "+00:00"))
            if exp_dt < datetime.now(timezone.utc):
                raise BusinessValidationError(
                    "Password reset link has expired. Request a new password reset.",
                    error_code="RESET_TOKEN_EXPIRED",
                )

        new_hash = hash_password(payload.new_password)
        updated = self._repo.update_profile_fields(
            profile["id"],
            {
                "password_hash": new_hash,
                "email_verified": True,
                "reset_token_hash": None,
                "reset_expires_at": None,
            },
        )
        assert updated is not None

        self._audit.record_event(
            action="Password Reset Completed",
            entity_type="Profile",
            entity_id=updated["id"],
            user_role=updated["role"],
            actor_name=updated["full_name"],
            affected_facility=updated.get("assigned_facility_id") or "Network",
            related_medicine="Access Control",
            previous_state="Password reset pending",
            new_state="Password rotated",
            decision_reason="User completed password recovery with valid single-use reset token.",
        )
        return self._to_public_user(updated)

    def get_current_user_profile(self, actor: AuthenticatedActor) -> Dict[str, Any]:
        if actor.id:
            profile = self._repo.get_profile_by_id(actor.id)
            if profile:
                return self._to_public_user(profile)
        return {
            "id": actor.id or "demo-actor",
            "email": actor.email,
            "full_name": actor.name,
            "role": actor.role.value,
            "assigned_facility_id": actor.assigned_facility_id,
            "assigned_facility_name": None,
            "auth_provider": actor.auth_provider,
            "email_verified": actor.email_verified,
            "is_active": True,
            "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "last_sign_in_at": None,
        }

    def update_own_profile(self, actor: AuthenticatedActor, payload: ProfileSelfUpdateRequest) -> Dict[str, Any]:
        if not actor.id:
            raise BusinessValidationError("Profile editing requires an authenticated user account.")
        clean_name = sanitize_text(payload.full_name, 160)
        if len(clean_name) < 2:
            raise BusinessValidationError("Full name must be at least 2 characters long.", error_code="INVALID_NAME")
        updated = self._repo.update_profile_fields(actor.id, {"full_name": clean_name})
        if not updated:
            raise ResourceNotFoundError("Profile", actor.id)
        return self._to_public_user(updated)

    def list_all_users(self) -> List[Dict[str, Any]]:
        fac_name_map = {f["id"]: f["short_name"] for f in self._repo.list_facilities()}
        return [self._to_public_user(p, fac_name_map=fac_name_map) for p in self._repo.list_profiles()]

    def admin_update_user_role(
        self,
        *,
        target_user_id: str,
        payload: AdminRoleUpdateRequest,
        admin_actor: AuthenticatedActor,
    ) -> Dict[str, Any]:
        target = self._repo.get_profile_by_id(target_user_id)
        if not target:
            raise ResourceNotFoundError("Profile", target_user_id)

        if target.get("assigned_facility_id") is not None or payload.assigned_facility_id:
            if payload.assigned_facility_id and not self._repo.get_facility(payload.assigned_facility_id):
                raise ResourceNotFoundError("Facility", payload.assigned_facility_id)

        # Prevent removing the last active Admin so the platform never locks itself out
        active_admins = [
            p for p in self._repo.list_profiles() if p.get("role") == UserRole.ADMIN.value and p.get("is_active", True)
        ]
        target_is_currently_active_admin = target.get("role") == UserRole.ADMIN.value and target.get("is_active", True)
        will_no_longer_be_active_admin = payload.role != UserRole.ADMIN.value or payload.is_active is False
        if target_is_currently_active_admin and will_no_longer_be_active_admin and len(active_admins) <= 1:
            raise ConflictStateError(
                "Cannot remove Admin privileges from the only active Admin account.",
                error_code="LAST_ADMIN_PROTECTED",
            )

        prev_role = target["role"]
        prev_fac = target.get("assigned_facility_id")
        updates: Dict[str, Any] = {
            "role": payload.role,
            "assigned_facility_id": payload.assigned_facility_id if payload.role == UserRole.FACILITY_MANAGER.value else None,
        }
        if payload.is_active is not None:
            if admin_actor.id == target["id"] and payload.is_active is False:
                raise ConflictStateError("Admins cannot deactivate their own active account.")
            updates["is_active"] = payload.is_active

        updated = self._repo.update_profile_fields(target["id"], updates)
        assert updated is not None

        self._audit.record_event(
            action=f"Updated User Role ({updated.get('email') or updated['id']})",
            entity_type="Profile",
            entity_id=updated["id"],
            user_role=admin_actor.role.value,
            actor_name=admin_actor.name,
            affected_facility=updated.get("assigned_facility_id") or "Network",
            related_medicine="Access Control",
            previous_state=f"{prev_role}" + (f" ({prev_fac})" if prev_fac else ""),
            new_state=f"{updated['role']}" + (f" ({updated['assigned_facility_id']})" if updated.get("assigned_facility_id") else ""),
            decision_reason=sanitize_text(payload.reason or f"Role assigned to {updated['role']} by Admin.", 250),
        )
        return self._to_public_user(updated)

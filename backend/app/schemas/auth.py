from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


AllowedRoleLiteral = Literal["Admin", "Facility Manager", "Viewer"]


class AuthConfigOut(BaseModel):
    auth_mode: Literal["supabase", "local_preview"]
    supabase_url: Optional[str] = None
    supabase_anon_key: Optional[str] = None
    google_oauth_enabled: bool
    email_verification_required: bool = True
    password_min_length: int = 8


class UserProfileOut(BaseModel):
    id: str
    email: Optional[str] = None
    full_name: str
    role: AllowedRoleLiteral
    assigned_facility_id: Optional[str] = None
    assigned_facility_name: Optional[str] = None
    auth_provider: str
    email_verified: bool
    is_active: bool
    created_at: str
    last_sign_in_at: Optional[str] = None


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class VerifyEmailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=16, max_length=256)


class EmailOnlyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=5, max_length=255)


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)


class ProfileSelfUpdateRequest(BaseModel):
    """Self-service profile update strictly forbids role, active status, or facility reassignment."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=160)


class AdminRoleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: AllowedRoleLiteral
    assigned_facility_id: Optional[str] = Field(default=None, max_length=32)
    is_active: Optional[bool] = None
    reason: Optional[str] = Field(default=None, max_length=250)


class AuthSessionOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserProfileOut


class RegisterResponseOut(BaseModel):
    user: UserProfileOut
    verification_required: bool = True
    preview_verification_token: Optional[str] = None


class ActionNoticeOut(BaseModel):
    completed: bool = True
    preview_token: Optional[str] = None

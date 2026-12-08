from __future__ import annotations

from typing import List, Optional
from fastapi import APIRouter, Cookie, Depends, Request, Response

from app.config import get_settings
from app.core.security import AuthenticatedActor, UserRole, get_current_actor, require_roles
from app.dependencies import get_auth_service
from app.schemas.auth import (
    ActionNoticeOut,
    AdminRoleUpdateRequest,
    AuthConfigOut,
    AuthSessionOut,
    EmailOnlyRequest,
    LoginRequest,
    ProfileSelfUpdateRequest,
    RegisterRequest,
    RegisterResponseOut,
    ResetPasswordRequest,
    UserProfileOut,
    VerifyEmailRequest,
)
from app.schemas.common import ApiResponse
from app.services.auth_service import AuthService

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])
admin_router = APIRouter(prefix="/admin", tags=["Administration"])

REFRESH_COOKIE_NAME = "medrelay_refresh"


def _set_refresh_cookie(request: Request, response: Response, refresh_token: str) -> None:
    settings = get_settings()
    forwarded_proto = request.headers.get("x-forwarded-proto", "")
    is_https = request.url.scheme == "https" or "https" in forwarded_proto.lower()
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path="/api/v1/auth",
        httponly=True,
        secure=is_https,
        samesite="none" if is_https else "lax",
    )


def _clear_refresh_cookie(request: Request, response: Response) -> None:
    forwarded_proto = request.headers.get("x-forwarded-proto", "")
    is_https = request.url.scheme == "https" or "https" in forwarded_proto.lower()
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/api/v1/auth",
        httponly=True,
        secure=is_https,
        samesite="none" if is_https else "lax",
    )


@auth_router.get("/config", response_model=ApiResponse[AuthConfigOut])
def get_auth_config(service: AuthService = Depends(get_auth_service)) -> ApiResponse[AuthConfigOut]:
    return ApiResponse(data=service.get_public_config())


@auth_router.post("/register", response_model=ApiResponse[RegisterResponseOut], status_code=201)
def register_account(
    payload: RegisterRequest,
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[RegisterResponseOut]:
    result = service.register_local(payload)
    return ApiResponse(
        data=RegisterResponseOut(**result),
        message="Account created with Viewer role. Verify your email address to sign in.",
    )


@auth_router.post("/verify-email", response_model=ApiResponse[UserProfileOut])
def verify_email(
    payload: VerifyEmailRequest,
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[UserProfileOut]:
    user = service.verify_local_email(payload.token)
    return ApiResponse(data=UserProfileOut(**user), message="Email verified successfully. You may now sign in.")


@auth_router.post("/resend-verification", response_model=ApiResponse[ActionNoticeOut])
def resend_verification(
    payload: EmailOnlyRequest,
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[ActionNoticeOut]:
    preview = service.resend_local_verification(payload.email)
    return ApiResponse(
        data=ActionNoticeOut(completed=True, preview_token=preview),
        message="If an unverified account exists for that address, a new verification link has been prepared.",
    )


@auth_router.post("/login", response_model=ApiResponse[AuthSessionOut])
def login_with_password(
    payload: LoginRequest,
    request: Request,
    response: Response,
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[AuthSessionOut]:
    session = service.login_local(payload)
    _set_refresh_cookie(request, response, session["refresh_token"])
    return ApiResponse(
        data=AuthSessionOut(
            access_token=session["access_token"],
            expires_in=session["expires_in"],
            user=UserProfileOut(**session["user"]),
        ),
        message="Signed in successfully.",
    )


@auth_router.post("/refresh", response_model=ApiResponse[AuthSessionOut])
def refresh_session(
    request: Request,
    response: Response,
    refresh_cookie: Optional[str] = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[AuthSessionOut]:
    session = service.refresh_local_session(refresh_cookie)
    _set_refresh_cookie(request, response, session["refresh_token"])
    return ApiResponse(
        data=AuthSessionOut(
            access_token=session["access_token"],
            expires_in=session["expires_in"],
            user=UserProfileOut(**session["user"]),
        )
    )


@auth_router.post("/forgot-password", response_model=ApiResponse[ActionNoticeOut])
def forgot_password(
    payload: EmailOnlyRequest,
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[ActionNoticeOut]:
    preview = service.forgot_local_password(payload.email)
    return ApiResponse(
        data=ActionNoticeOut(completed=True, preview_token=preview),
        message="If an active account matches that email, password reset instructions have been prepared.",
    )


@auth_router.post("/reset-password", response_model=ApiResponse[UserProfileOut])
def reset_password(
    payload: ResetPasswordRequest,
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[UserProfileOut]:
    user = service.reset_local_password(payload)
    return ApiResponse(data=UserProfileOut(**user), message="Password updated. Sign in with your new password.")


@auth_router.post("/logout", response_model=ApiResponse[dict])
def logout(request: Request, response: Response) -> ApiResponse[dict]:
    _clear_refresh_cookie(request, response)
    return ApiResponse(data={"signed_out": True}, message="Signed out cleanly.")


@auth_router.get("/me", response_model=ApiResponse[UserProfileOut])
def get_me(
    actor: AuthenticatedActor = Depends(get_current_actor),
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[UserProfileOut]:
    return ApiResponse(data=UserProfileOut(**service.get_current_user_profile(actor)))


@auth_router.patch("/profile", response_model=ApiResponse[UserProfileOut])
def update_own_profile(
    payload: ProfileSelfUpdateRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[UserProfileOut]:
    updated = service.update_own_profile(actor, payload)
    return ApiResponse(data=UserProfileOut(**updated), message="Profile updated.")


@admin_router.get("/users", response_model=ApiResponse[List[UserProfileOut]])
def list_users_for_admin(
    _: AuthenticatedActor = Depends(require_roles(UserRole.ADMIN)),
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[List[UserProfileOut]]:
    users = service.list_all_users()
    return ApiResponse(data=[UserProfileOut(**u) for u in users])


@admin_router.patch("/users/{user_id}/role", response_model=ApiResponse[UserProfileOut])
def update_user_role_by_admin(
    user_id: str,
    payload: AdminRoleUpdateRequest,
    admin_actor: AuthenticatedActor = Depends(require_roles(UserRole.ADMIN)),
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[UserProfileOut]:
    updated = service.admin_update_user_role(
        target_user_id=user_id,
        payload=payload,
        admin_actor=admin_actor,
    )
    return ApiResponse(data=UserProfileOut(**updated), message=f"Updated user role to {updated['role']}.")

from typing import Any, Optional
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class MedRelayException(Exception):
    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        error_code: str = "MEDRELAY_ERROR",
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details


class ResourceNotFoundError(MedRelayException):
    def __init__(self, resource: str, resource_id: str) -> None:
        super().__init__(
            message=f"{resource} '{resource_id}' was not found in the demo repository.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="RESOURCE_NOT_FOUND",
            details={"resource": resource, "id": resource_id},
        )


class BusinessValidationError(MedRelayException):
    def __init__(self, message: str, error_code: str = "VALIDATION_ERROR", details: Optional[Any] = None) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code=error_code,
            details=details,
        )


class ConflictStateError(MedRelayException):
    def __init__(self, message: str, error_code: str = "STATE_CONFLICT", details: Optional[Any] = None) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_409_CONFLICT,
            error_code=error_code,
            details=details,
        )


class AuthenticationError(MedRelayException):
    def __init__(self, message: str = "Authentication required.", error_code: str = "AUTHENTICATION_REQUIRED") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code=error_code,
        )


class PermissionDeniedError(MedRelayException):
    def __init__(self, message: str, error_code: str = "INSUFFICIENT_ROLE_PERMISSIONS") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            error_code=error_code,
        )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(MedRelayException)
    async def medrelay_exception_handler(_: Request, exc: MedRelayException) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == status.HTTP_401_UNAUTHORIZED else None
        return JSONResponse(
            status_code=exc.status_code,
            headers=headers,
            content={
                "success": False,
                "error_code": exc.error_code,
                "message": exc.message,
                "details": exc.details,
                "demo_data_notice": "DEMO DATA ONLY — Synthetic simulation environment",
            },
        )

    @app.exception_handler(RequestValidationError)
    async def pydantic_validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "success": False,
                "error_code": "REQUEST_VALIDATION_ERROR",
                "message": "One or more request fields failed validation.",
                "details": exc.errors(),
                "demo_data_notice": "DEMO DATA ONLY — Synthetic simulation environment",
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        from app.core.logging import logger

        logger.exception("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected internal error occurred.",
                "details": None,
                "demo_data_notice": "DEMO DATA ONLY — Synthetic simulation environment",
            },
        )

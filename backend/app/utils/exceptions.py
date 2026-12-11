from fastapi import HTTPException, status
from fastapi.responses import JSONResponse


class AppError(HTTPException):
    def __init__(self, status_code: int, detail: str, code: str | None = None):
        super().__init__(status_code=status_code, detail=detail)
        self.code = code


def not_found(what: str = "Resource") -> AppError:
    return AppError(status.HTTP_404_NOT_FOUND, f"{what} not found", "not_found")


def bad_request(detail: str, code: str = "bad_request") -> AppError:
    return AppError(status.HTTP_400_BAD_REQUEST, detail, code)


def forbidden(detail: str = "Insufficient permissions") -> AppError:
    return AppError(status.HTTP_403_FORBIDDEN, detail, "forbidden")


def conflict(detail: str) -> AppError:
    return AppError(status.HTTP_409_CONFLICT, detail, "conflict")


def error_handler(request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "code": exc.code or "error"},
    )

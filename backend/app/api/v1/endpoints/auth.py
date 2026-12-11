import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.dependencies import CurrentUser
from app.core.permissions import PERMISSIONS
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    RefreshRequest,
    TokenResponse,
    UserOut,
)
from app.services import auth_service
from app.services.audit_service import log_audit

router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()

# Simple in-memory rate limiter for credential endpoints.
_attempts: dict[str, deque[float]] = defaultdict(deque)


def _rate_limit(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    window = _attempts[ip]
    while window and now - window[0] > 60:
        window.popleft()
    if len(window) >= settings.auth_rate_limit_per_minute:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts, try again later")
    window.append(now)


def _issue_tokens(db: Session, user: User) -> TokenResponse:
    access = create_access_token(user.id, user.token_version)
    refresh = auth_service.issue_refresh_token(db, user)
    return TokenResponse(access_token=access, refresh_token=refresh, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    _rate_limit(request)
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if user is None or not verify_password(payload.password, user.hashed_password):
        log_audit(db, "auth.login_failed", "user", details={"email": payload.email},
                  ip_address=request.client.host if request.client else None)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account is disabled")
    log_audit(db, "auth.login", "user", user.id, user,
              ip_address=request.client.host if request.client else None)
    return _issue_tokens(db, user)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)):
    user = auth_service.rotate_refresh_token(db, payload.refresh_token)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired refresh token")
    return _issue_tokens(db, user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: RefreshRequest, db: Session = Depends(get_db), user: CurrentUser = None):
    auth_service.rotate_refresh_token(db, payload.refresh_token)  # revokes if valid
    if user:
        user.token_version += 1  # invalidate outstanding access tokens
        db.commit()
        log_audit(db, "auth.logout", "user", user.id, user)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(payload: ChangePasswordRequest, db: Session = Depends(get_db), user: CurrentUser = None):
    if not verify_password(payload.current_password, user.hashed_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect")
    user.hashed_password = hash_password(payload.new_password)
    user.token_version += 1
    auth_service.revoke_all_user_tokens(db, user.id)
    db.commit()
    log_audit(db, "auth.change_password", "user", user.id, user)

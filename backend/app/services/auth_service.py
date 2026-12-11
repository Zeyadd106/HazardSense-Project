import hashlib
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.security import create_refresh_token
from app.models.user import RefreshToken, User
from app.utils.pagination import new_id


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_refresh_token(db: Session, user: User) -> str:
    token, expires = create_refresh_token(user.id)
    db.add(
        RefreshToken(
            id=new_id("RT"),
            user_id=user.id,
            token_hash=_hash(token),
            expires_at=expires,
            revoked=False,
            created_at=datetime.now(timezone.utc),
        )
    )
    db.commit()
    return token


def rotate_refresh_token(db: Session, refresh_token: str) -> User | None:
    """Validate and rotate a refresh token. Returns the user or None."""
    import jwt

    from app.core.security import decode_token

    try:
        payload = decode_token(refresh_token)
    except jwt.PyJWTError:
        return None
    if payload.get("type") != "refresh":
        return None

    record = (
        db.query(RefreshToken)
        .filter(RefreshToken.token_hash == _hash(refresh_token))
        .first()
    )
    now = datetime.now(timezone.utc)
    expires = record.expires_at if record else None
    if expires is not None and expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if (
        record is None
        or record.revoked
        or (expires is not None and expires < now)
    ):
        return None

    user = db.get(User, payload["sub"])
    if user is None or not user.is_active:
        return None

    record.revoked = True
    # opportunistic cleanup of expired tokens for this user
    db.query(RefreshToken).filter(
        RefreshToken.user_id == user.id,
        RefreshToken.expires_at < now - timedelta(days=1),
    ).delete(synchronize_session=False)
    db.commit()
    return user


def revoke_all_user_tokens(db: Session, user_id: str) -> None:
    db.query(RefreshToken).filter(RefreshToken.user_id == user_id).update(
        {"revoked": True}, synchronize_session=False
    )
    db.commit()

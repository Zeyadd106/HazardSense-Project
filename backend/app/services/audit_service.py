from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.incident import AuditLog
from app.models.user import User
from app.utils.pagination import new_id


def log_audit(
    db: Session,
    action: str,
    resource_type: str | None = None,
    resource_id: str | None = None,
    user: User | None = None,
    details: dict | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        id=new_id("AUD"),
        user_id=user.id if user else None,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
        ip_address=ip_address,
        created_at=datetime.now(timezone.utc),
    )
    db.add(entry)
    db.commit()
    return entry

from sqlalchemy.orm import Session

from app.models.incident import Notification
from app.models.user import User
from app.utils.pagination import new_id


def create_notification(
    db: Session,
    user: User,
    title: str,
    message: str | None = None,
    severity: str = "info",
    incident_id: str | None = None,
) -> Notification:
    prefs = user.notification_prefs or {}
    if prefs.get("in_app") is False:
        return None  # type: ignore[return-value]
    if prefs.get("critical_only") and severity not in ("critical", "high"):
        return None  # type: ignore[return-value]
    from datetime import datetime, timezone

    notif = Notification(
        id=new_id("NTF"),
        user_id=user.id,
        title=title,
        message=message,
        severity=severity,
        incident_id=incident_id,
        is_read=False,
        created_at=datetime.now(timezone.utc),
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)

    try:
        from app.websocket import events

        events.publish(
            events.NOTIFICATION_CREATED,
            {
                "notification": {
                    "id": notif.id,
                    "title": notif.title,
                    "severity": notif.severity,
                    "incident_id": notif.incident_id,
                    "is_read": notif.is_read,
                }
            },
            user_ids=[user.id],
        )
    except Exception:
        pass
    return notif


def notify_users(
    db: Session,
    users: list[User],
    title: str,
    message: str | None = None,
    severity: str = "info",
    incident_id: str | None = None,
) -> list[Notification]:
    return [
        n
        for n in (
            create_notification(db, u, title, message, severity, incident_id)
            for u in users
        )
        if n is not None
    ]

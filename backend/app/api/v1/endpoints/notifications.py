from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import CurrentUser
from app.models.incident import Notification
from app.models.user import User
from app.schemas import NotificationOut, NotificationPrefs
from app.utils.exceptions import not_found
from app.utils.pagination import Page, PageParams, paginate

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=Page[NotificationOut])
def list_notifications(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    unread_only: bool = False,
    page: int = 1,
    page_size: int = 50,
):
    params = PageParams(page, page_size)
    query = db.query(Notification).filter(Notification.user_id == user.id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    total = query.count()
    rows = (
        query.order_by(Notification.created_at.desc())
        .offset(params.offset)
        .limit(params.page_size)
        .all()
    )
    return paginate([NotificationOut.model_validate(n) for n in rows], total, params)


@router.patch("/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    notif = db.get(Notification, notification_id)
    if notif is None or notif.user_id != user.id:
        raise not_found("Notification")
    notif.is_read = True
    db.commit()
    return NotificationOut.model_validate(notif)


@router.patch("/read-all", response_model=dict)
def mark_all_read(db: Session = Depends(get_db), user: CurrentUser = None):
    count = (
        db.query(Notification)
        .filter(Notification.user_id == user.id, Notification.is_read.is_(False))
        .update({"is_read": True}, synchronize_session=False)
    )
    db.commit()
    return {"marked": count}


@router.get("/preferences", response_model=NotificationPrefs)
def get_prefs(user: CurrentUser):
    return NotificationPrefs(**(user.notification_prefs or {}))


@router.put("/preferences", response_model=NotificationPrefs)
def put_prefs(payload: NotificationPrefs, db: Session = Depends(get_db), user: CurrentUser = None):
    user.notification_prefs = payload.model_dump()
    db.commit()
    return payload

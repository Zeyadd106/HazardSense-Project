from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import CurrentUser, require_permission
from app.models.incident import Alert, Incident
from app.models.user import User
from pydantic import BaseModel, Field

from app.schemas import AlertOut
from app.services.audit_service import log_audit
from app.utils.exceptions import not_found
from app.utils.pagination import Page, PageParams, new_id, paginate

router = APIRouter(prefix="/alerts", tags=["alerts"])


class AlertCreate(BaseModel):
    title: str
    title_ar: str | None = None
    message: str | None = None
    category: str | None = None
    severity: str = "medium"
    confidence: float | None = None
    location: str | None = None
    location_ar: str | None = None
    incident_id: str | None = None
    snapshot_path: str | None = None


def _get_or_404(db: Session, alert_id: str) -> Alert:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise not_found("Alert")
    return alert


def _time_ago(dt: datetime | None) -> str:
    if dt is None:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    delta = datetime.now(timezone.utc) - dt
    secs = int(delta.total_seconds())
    if secs < 60:
        return "Just now"
    if secs < 3600:
        m = secs // 60
        return f"{m}m ago"
    if secs < 86400:
        h = secs // 3600
        return f"{h}h ago"
    d = secs // 86400
    return f"{d}d ago"


def _to_out(alert: Alert) -> AlertOut:
    out = AlertOut.model_validate(alert)
    out.time_ago = _time_ago(alert.created_at)
    return out


@router.get("", response_model=Page[AlertOut])
def list_alerts(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    status_filter: str | None = Query(default=None, alias="status"),
    severity: str | None = None,
    category: str | None = None,
    q: str | None = None,
    page: int = 1,
    page_size: int = 50,
):
    require_permission("alerts:read")(user)
    params = PageParams(page, page_size)
    query = db.query(Alert)
    if status_filter:
        query = query.filter(Alert.status == status_filter)
    if severity:
        query = query.filter(Alert.severity == severity.lower())
    if category:
        query = query.filter(Alert.category.ilike(f"%{category}%"))
    if q:
        like = f"%{q}%"
        query = query.filter(Alert.title.ilike(like) | (Alert.location.ilike(like)))
    total = query.count()
    rows = query.order_by(Alert.created_at.desc()).offset(params.offset).limit(params.page_size).all()
    return paginate([_to_out(a) for a in rows], total, params)


@router.post("", response_model=AlertOut, status_code=201)
def create_alert(payload: AlertCreate, request: Request, db: Session = Depends(get_db), user: CurrentUser = None):
    """Manually raise an alert (e.g. operator-reported violation)."""
    require_permission("alerts:write")(user)
    if payload.incident_id and db.get(Incident, payload.incident_id) is None:
        from app.utils.exceptions import bad_request

        raise bad_request("Unknown incident_id")
    alert = Alert(
        id=new_id("ALT"),
        incident_id=payload.incident_id,
        title=payload.title,
        title_ar=payload.title_ar,
        message=payload.message,
        category=payload.category,
        severity=payload.severity,
        confidence=payload.confidence,
        location=payload.location,
        location_ar=payload.location_ar,
        snapshot_path=payload.snapshot_path,
        status="active",
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    log_audit(db, "alerts.create", "alert", alert.id, user,
              details={"title": alert.title},
              ip_address=request.client.host if request.client else None)
    from app.websocket import events

    events.publish(events.ALERT_CREATED, {"alert": _to_out(alert).model_dump(mode="json")})
    return _to_out(alert)


@router.patch("/{alert_id}/acknowledge", response_model=AlertOut)
def acknowledge_alert(
    alert_id: str, request: Request, db: Session = Depends(get_db), user: CurrentUser = None
):
    require_permission("alerts:write")(user)
    alert = _get_or_404(db, alert_id)
    alert.status = "acknowledged"
    alert.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(alert)
    log_audit(db, "alerts.acknowledge", "alert", alert.id, user,
              ip_address=request.client.host if request.client else None)
    from app.websocket import events

    events.publish(events.ALERT_UPDATED, {"alert": _to_out(alert).model_dump(mode="json")})
    return _to_out(alert)


@router.patch("/{alert_id}/resolve", response_model=AlertOut)
def resolve_alert(
    alert_id: str, request: Request, db: Session = Depends(get_db), user: CurrentUser = None
):
    require_permission("alerts:write")(user)
    alert = _get_or_404(db, alert_id)
    alert.status = "resolved"
    alert.resolved_at = datetime.now(timezone.utc)
    if alert.acknowledged_at is None:
        alert.acknowledged_at = alert.resolved_at
    db.commit()
    db.refresh(alert)
    log_audit(db, "alerts.resolve", "alert", alert.id, user,
              ip_address=request.client.host if request.client else None)
    from app.websocket import events

    events.publish(events.ALERT_UPDATED, {"alert": _to_out(alert).model_dump(mode="json")})
    return _to_out(alert)


@router.post("/{alert_id}/escalate", response_model=dict, status_code=201)
def escalate_alert(
    alert_id: str, request: Request, db: Session = Depends(get_db), user: CurrentUser = None
):
    """Create a linked incident from an alert."""
    require_permission("alerts:write")(user)
    alert = _get_or_404(db, alert_id)
    if alert.incident_id:
        existing = db.get(Incident, alert.incident_id)
        return {"incident_id": existing.id if existing else alert.incident_id, "created": False}

    inc = Incident(
        id=new_id("INC"),
        incident_type=alert.category or alert.title,
        severity=alert.severity,
        status="new",
        description=f"Escalated from alert {alert.id}: {alert.title}",
        confidence_score=(alert.confidence / 100) if alert.confidence else None,
        snapshot_path=alert.snapshot_path,
        detected_at=alert.created_at,
        source="manual",
    )
    db.add(inc)
    db.flush()
    alert.incident_id = inc.id
    inc.alert_id = alert.id
    alert.status = "acknowledged"
    alert.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    log_audit(db, "alerts.escalate", "alert", alert.id, user,
              details={"incident_id": inc.id},
              ip_address=request.client.host if request.client else None)
    from app.websocket import events

    events.publish(events.INCIDENT_CREATED, {"incident_id": inc.id})
    events.publish(events.ALERT_UPDATED, {"alert_id": alert.id, "incident_id": inc.id})
    return {"incident_id": inc.id, "created": True}

import csv
import io
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import CurrentUser, require_permission
from app.models.camera import Camera
from app.models.incident import Alert, AuditLog, Comment, Incident
from app.models.site import Site
from app.models.user import User
from app.schemas import (
    CommentCreate,
    CommentOut,
    HistoryEntry,
    IncidentAssign,
    IncidentCreate,
    IncidentOut,
    IncidentStatusUpdate,
    IncidentUpdate,
)
from app.services.audit_service import log_audit
from app.utils.exceptions import bad_request, conflict, not_found
from app.utils.pagination import Page, PageParams, new_id, paginate

router = APIRouter(prefix="/incidents", tags=["incidents"])

VALID_STATUSES = {"new", "acknowledged", "under_review", "resolved", "false_positive"}
VALID_SEVERITIES = {"low", "medium", "high", "critical"}

# Allowed status transitions.
TRANSITIONS = {
    "new": {"acknowledged", "under_review", "resolved", "false_positive"},
    "acknowledged": {"under_review", "resolved", "false_positive", "new"},
    "under_review": {"resolved", "false_positive", "acknowledged"},
    "resolved": {"new"},  # reopen
    "false_positive": {"new"},
}


def _get_or_404(db: Session, incident_id: str) -> Incident:
    inc = db.get(Incident, incident_id)
    if inc is None:
        raise not_found("Incident")
    return inc


def _to_out(db: Session, inc: Incident) -> IncidentOut:
    out = IncidentOut.model_validate(inc)
    if inc.camera:
        out.camera_name = inc.camera.name
    if inc.site:
        out.site_name = inc.site.name
    if inc.assignee:
        out.assignee_name = inc.assignee.full_name
    return out


@router.get("", response_model=Page[IncidentOut])
def list_incidents(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    q: str | None = None,
    severity: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    camera_id: str | None = None,
    site_id: str | None = None,
    area: str | None = None,
    incident_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    sort: str = Query(default="-created_at"),
    page: int = 1,
    page_size: int = 25,
):
    require_permission("incidents:read")(user)
    params = PageParams(page, page_size)
    query = db.query(Incident)

    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                Incident.id.ilike(like),
                Incident.description.ilike(like),
                Incident.incident_type.ilike(like),
            )
        )
    if severity:
        query = query.filter(Incident.severity == severity.lower())
    if status_filter:
        # map frontend-style statuses onto stored ones
        sf = status_filter.lower()
        mapping = {"open": "new", "investigating": "under_review", "resolved": "resolved"}
        query = query.filter(Incident.status == mapping.get(sf, sf))
    if camera_id:
        query = query.filter(Incident.camera_id == camera_id)
    if site_id:
        query = query.filter(Incident.site_id == site_id)
    if incident_type:
        query = query.filter(Incident.incident_type.ilike(f"%{incident_type}%"))
    if area:
        query = query.join(Camera, Incident.camera_id == Camera.id).filter(
            Camera.area.ilike(f"%{area}%")
        )
    if date_from:
        query = query.filter(Incident.created_at >= date_from)
    if date_to:
        query = query.filter(Incident.created_at <= date_to)

    total = query.count()

    sort_map = {
        "created_at": Incident.created_at,
        "-created_at": Incident.created_at.desc(),
        "severity": Incident.severity,
        "-severity": Incident.severity.desc(),
        "detected_at": Incident.detected_at,
        "-detected_at": Incident.detected_at.desc(),
    }
    order = sort_map.get(sort, Incident.created_at.desc())
    rows = (
        query.order_by(order.nullslast())
        .offset(params.offset)
        .limit(params.page_size)
        .all()
    )
    return paginate([_to_out(db, i) for i in rows], total, params)


@router.post("", response_model=IncidentOut, status_code=status.HTTP_201_CREATED)
def create_incident(payload: IncidentCreate, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("incidents:write")(user)
    if payload.camera_id and db.get(Camera, payload.camera_id) is None:
        raise bad_request("Unknown camera_id")
    if payload.site_id and db.get(Site, payload.site_id) is None:
        raise bad_request("Unknown site_id")
    if payload.assigned_to and db.get(User, payload.assigned_to) is None:
        raise bad_request("Unknown assignee")

    inc = Incident(
        id=new_id("INC"),
        incident_type=payload.incident_type,
        severity=payload.severity,
        status="new",
        camera_id=payload.camera_id,
        site_id=payload.site_id,
        description=payload.description,
        location=payload.location,
        location_ar=payload.location_ar,
        confidence_score=payload.confidence_score,
        assigned_to=payload.assigned_to,
        snapshot_path=payload.snapshot_path,
        video_clip_path=payload.video_clip_path,
        detected_at=payload.detected_at or datetime.now(timezone.utc),
        source="manual",
    )
    db.add(inc)
    db.commit()
    db.refresh(inc)
    log_audit(db, "incidents.create", "incident", inc.id, user,
              details={"type": inc.incident_type, "severity": inc.severity})
    from app.websocket import events

    events.publish(events.INCIDENT_CREATED, {"incident_id": inc.id})
    return _to_out(db, inc)


@router.get("/export")
def export_incidents(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    severity: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    date_from: datetime | None = None,
    date_to: datetime | None = None,
):
    require_permission("incidents:export")(user)
    query = db.query(Incident)
    if severity:
        query = query.filter(Incident.severity == severity.lower())
    if status_filter:
        sf = status_filter.lower()
        mapping = {"open": "new", "investigating": "under_review"}
        query = query.filter(Incident.status == mapping.get(sf, sf))
    if date_from:
        query = query.filter(Incident.created_at >= date_from)
    if date_to:
        query = query.filter(Incident.created_at <= date_to)
    rows = query.order_by(Incident.created_at.desc()).limit(10000).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "id", "type", "severity", "status", "camera_id", "site_id",
        "description", "confidence", "assignee", "detected_at", "resolved_at", "source",
    ])
    for inc in rows:
        writer.writerow([
            inc.id, inc.incident_type, inc.severity, inc.status,
            inc.camera_id, inc.site_id, inc.description, inc.confidence_score,
            inc.assigned_to, inc.detected_at, inc.resolved_at, inc.source,
        ])
    log_audit(db, "incidents.export", "incident", details={"count": len(rows)}, user=user)
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=incidents.csv"},
    )


@router.get("/{incident_id}", response_model=IncidentOut)
def get_incident(incident_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("incidents:read")(user)
    return _to_out(db, _get_or_404(db, incident_id))


@router.patch("/{incident_id}", response_model=IncidentOut)
def update_incident(
    incident_id: str, payload: IncidentUpdate, db: Session = Depends(get_db), user: CurrentUser = None
):
    require_permission("incidents:write")(user)
    inc = _get_or_404(db, incident_id)
    changes = payload.model_dump(exclude_unset=True)
    if "severity" in changes and changes["severity"] not in VALID_SEVERITIES:
        raise bad_request("Invalid severity")
    for key, value in changes.items():
        setattr(inc, key, value)
    db.commit()
    db.refresh(inc)
    log_audit(db, "incidents.update", "incident", inc.id, user, details=changes)
    return _to_out(db, inc)


@router.patch("/{incident_id}/status", response_model=IncidentOut)
def update_status(
    incident_id: str,
    payload: IncidentStatusUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: CurrentUser = None,
):
    require_permission("incidents:write")(user)
    inc = _get_or_404(db, incident_id)
    new_status = payload.status
    if new_status not in VALID_STATUSES:
        raise bad_request("Invalid status")
    if new_status != inc.status and new_status not in TRANSITIONS.get(inc.status, set()):
        raise conflict(f"Cannot transition from '{inc.status}' to '{new_status}'")

    now = datetime.now(timezone.utc)
    old_status = inc.status
    inc.status = new_status
    if new_status == "acknowledged" and inc.acknowledged_at is None:
        inc.acknowledged_at = now
    if new_status == "resolved" and inc.resolved_at is None:
        inc.resolved_at = now
    if new_status == "false_positive":
        inc.resolved_at = inc.resolved_at or now

    db.commit()
    db.refresh(inc)
    log_audit(
        db, "incidents.status_change", "incident", inc.id, user,
        details={"from": old_status, "to": new_status},
        ip_address=request.client.host if request.client else None,
    )
    # Notify assignee of status change.
    if inc.assigned_to:
        from app.services.notification_service import create_notification

        assignee = db.get(User, inc.assigned_to)
        if assignee:
            create_notification(
                db, assignee,
                title=f"Incident {inc.id} → {new_status}",
                message=inc.description,
                severity=inc.severity,
                incident_id=inc.id,
            )
    from app.websocket import events

    events.publish(events.INCIDENT_UPDATED, {"incident_id": inc.id, "status": inc.status})
    return _to_out(db, inc)


@router.patch("/{incident_id}/assign", response_model=IncidentOut)
def assign_incident(
    incident_id: str, payload: IncidentAssign, db: Session = Depends(get_db), user: CurrentUser = None
):
    require_permission("incidents:write")(user)
    inc = _get_or_404(db, incident_id)
    if payload.user_id:
        assignee = db.get(User, payload.user_id)
        if assignee is None:
            raise bad_request("Unknown user")
        inc.assigned_to = assignee.id
    else:
        inc.assigned_to = None
    db.commit()
    db.refresh(inc)
    log_audit(db, "incidents.assign", "incident", inc.id, user,
              details={"assigned_to": inc.assigned_to})
    if inc.assigned_to:
        from app.services.notification_service import create_notification

        assignee = db.get(User, inc.assigned_to)
        if assignee:
            create_notification(
                db, assignee,
                title=f"Incident {inc.id} assigned to you",
                message=inc.description,
                severity=inc.severity,
                incident_id=inc.id,
            )
    from app.websocket import events

    events.publish(events.INCIDENT_UPDATED, {"incident_id": inc.id, "assigned_to": inc.assigned_to})
    return _to_out(db, inc)


@router.post("/{incident_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
def add_comment(
    incident_id: str, payload: CommentCreate, db: Session = Depends(get_db), user: CurrentUser = None
):
    require_permission("incidents:write")(user)
    inc = _get_or_404(db, incident_id)
    comment = Comment(
        id=new_id("CMT"),
        incident_id=inc.id,
        user_id=user.id,
        comment=payload.comment,
        created_at=datetime.now(timezone.utc),
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    out = CommentOut.model_validate(comment)
    out.author_name = user.full_name
    log_audit(db, "incidents.comment", "incident", inc.id, user)
    return out


@router.get("/{incident_id}/comments", response_model=list[CommentOut])
def list_comments(incident_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("incidents:read")(user)
    _get_or_404(db, incident_id)
    rows = (
        db.query(Comment)
        .filter(Comment.incident_id == incident_id)
        .order_by(Comment.created_at)
        .all()
    )
    result = []
    for c in rows:
        out = CommentOut.model_validate(c)
        if c.user:
            out.author_name = c.user.full_name
        result.append(out)
    return result


@router.get("/{incident_id}/history", response_model=list[HistoryEntry])
def incident_history(incident_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("incidents:read")(user)
    inc = _get_or_404(db, incident_id)
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.resource_type == "incident", AuditLog.resource_id == inc.id)
        .order_by(AuditLog.created_at)
        .all()
    )
    entries = []
    for log in logs:
        entries.append(
            HistoryEntry(
                timestamp=log.created_at,
                action=log.action,
                user_id=log.user_id,
                user_name=log.user.full_name if log.user else None,
                details=log.details,
            )
        )
    # Always include creation event even if audit was bypassed.
    if not any(e.action == "incidents.create" for e in entries):
        entries.insert(
            0,
            HistoryEntry(
                timestamp=inc.created_at,
                action="incidents.create",
                details={"type": inc.incident_type, "severity": inc.severity},
            ),
        )
    return entries


@router.get("/{incident_id}/evidence")
def incident_evidence(incident_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("incidents:evidence")(user)
    inc = _get_or_404(db, incident_id)
    log_audit(db, "incidents.evidence_access", "incident", inc.id, user)
    return {
        "incident_id": inc.id,
        "snapshot_url": f"/api/v1/files/{inc.snapshot_path}" if inc.snapshot_path else None,
        "video_clip_url": f"/api/v1/files/{inc.video_clip_path}" if inc.video_clip_path else None,
        "detections": [
            {
                "id": d.id,
                "detection_type": d.detection_type,
                "confidence": d.confidence,
                "timestamp": d.timestamp,
                "frame_url": f"/api/v1/files/{d.frame_path}" if d.frame_path else None,
            }
            for d in inc.detections
        ],
    }


@router.get("/{incident_id}/alerts")
def incident_alerts(incident_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("incidents:read")(user)
    _get_or_404(db, incident_id)
    rows = db.query(Alert).filter(Alert.incident_id == incident_id).all()
    return [
        {
            "id": a.id,
            "title": a.title,
            "severity": a.severity,
            "status": a.status,
            "created_at": a.created_at,
        }
        for a in rows
    ]

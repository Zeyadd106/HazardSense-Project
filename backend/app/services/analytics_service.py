"""Analytics — all figures computed from real database records."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.camera import Camera
from app.models.incident import Alert, Detection, Incident


def _since(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


def overview(db: Session, days: int = 30) -> dict:
    since = _since(days)
    base = db.query(Incident).filter(Incident.created_at >= since)
    total = base.count()
    open_q = base.filter(Incident.status.in_(["new", "acknowledged", "under_review"]))
    open_count = open_q.count()
    resolved = base.filter(Incident.status == "resolved").count()
    critical = base.filter(Incident.severity == "critical").count()
    false_positives = base.filter(Incident.status == "false_positive").count()

    active_alerts = (
        db.query(Alert).filter(Alert.status == "active").count()
    )
    cameras_total = db.query(Camera).filter(Camera.is_active.is_(True)).count()
    cameras_online = db.query(Camera).filter(Camera.status == "online").count()

    # Response-time metrics (acknowledge / resolve) in hours.
    ack_times = [
        (i.acknowledged_at - i.detected_at).total_seconds() / 3600
        for i in base.filter(Incident.acknowledged_at.isnot(None), Incident.detected_at.isnot(None)).all()
        if i.acknowledged_at and i.detected_at
    ]
    res_times = [
        (i.resolved_at - i.detected_at).total_seconds() / 3600
        for i in base.filter(Incident.resolved_at.isnot(None), Incident.detected_at.isnot(None)).all()
        if i.resolved_at and i.detected_at
    ]

    return {
        "period_days": days,
        "total_incidents": total,
        "open_incidents": open_count,
        "resolved_incidents": resolved,
        "critical_incidents": critical,
        "false_positive_incidents": false_positives,
        "active_alerts": active_alerts,
        "cameras_total": cameras_total,
        "cameras_online": cameras_online,
        "avg_acknowledge_hours": round(sum(ack_times) / len(ack_times), 2) if ack_times else None,
        "avg_resolution_hours": round(sum(res_times) / len(res_times), 2) if res_times else None,
    }


def incidents_breakdown(db: Session, days: int = 30) -> dict:
    since = _since(days)
    rows = (
        db.query(Incident.severity, func.count(Incident.id))
        .filter(Incident.created_at >= since)
        .group_by(Incident.severity)
        .all()
    )
    by_severity = {sev: cnt for sev, cnt in rows}
    type_rows = (
        db.query(Incident.incident_type, func.count(Incident.id))
        .filter(Incident.created_at >= since)
        .group_by(Incident.incident_type)
        .order_by(func.count(Incident.id).desc())
        .limit(20)
        .all()
    )
    status_rows = (
        db.query(Incident.status, func.count(Incident.id))
        .filter(Incident.created_at >= since)
        .group_by(Incident.status)
        .all()
    )
    camera_rows = (
        db.query(Camera.name, func.count(Incident.id))
        .join(Incident, Incident.camera_id == Camera.id, isouter=True)
        .filter(Incident.created_at >= since)
        .group_by(Camera.name)
        .all()
    )
    return {
        "by_severity": by_severity,
        "by_type": {t: c for t, c in type_rows},
        "by_status": {s: c for s, c in status_rows},
        "by_camera": {c: n for c, n in camera_rows if c},
    }


_TYPE_BUCKETS = {
    "helmet": ("helmet",),
    "vest": ("vest",),
    "zone": ("zone", "intrusion"),
    "fall": ("fall",),
    "fire": ("fire", "smoke", "flame"),
}


def _bucket(incident_type: str | None) -> str:
    t = (incident_type or "").lower()
    for bucket, needles in _TYPE_BUCKETS.items():
        if any(n in t for n in needles):
            return bucket
    return "other"


def trends(db: Session, days: int = 7) -> list[dict]:
    """Per-day incident/detection buckets for the last N days.

    compliance_pct is None when there is insufficient detection data —
    the API never invents a PPE compliance figure.
    """
    since = _since(days)
    today = datetime.now(timezone.utc).date()
    dates = [(today - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)]

    inc_rows = (
        db.query(Incident.incident_type, Incident.created_at)
        .filter(Incident.created_at >= since)
        .all()
    )
    det_rows = (
        db.query(Detection.detection_type, Detection.class_name, Detection.timestamp)
        .filter(Detection.timestamp >= since)
        .all()
    )

    buckets = {
        d: {"incidents": 0, "helmet": 0, "vest": 0, "zone": 0, "fall": 0, "fire": 0, "other": 0,
            "persons": 0, "violations": 0}
        for d in dates
    }
    for itype, created in inc_rows:
        key = created.date().isoformat() if created else None
        if key in buckets:
            buckets[key]["incidents"] += 1
            buckets[key][_bucket(itype)] += 1

    for dtype, cname, ts in det_rows:
        key = ts.date().isoformat() if ts else None
        if key not in buckets:
            continue
        label = f"{dtype or ''} {cname or ''}".lower()
        if "person" in label or "worker" in label:
            buckets[key]["persons"] += 1
        if any(n in label for needles in _TYPE_BUCKETS.values() for n in needles):
            buckets[key]["violations"] += 1

    out = []
    for d in dates:
        b = buckets[d]
        compliance = (
            round(max(0.0, 100.0 * (1 - b["violations"] / b["persons"])), 1)
            if b["persons"] > 0
            else None
        )
        out.append({
            "date": d,
            "incidents": b["incidents"],
            "by_type": {k: b[k] for k in ("helmet", "vest", "zone", "fall", "fire", "other")},
            "ppe_compliance_pct": compliance,
        })
    return out


def severity_distribution(db: Session, days: int = 30) -> list[dict]:
    since = _since(days)
    rows = (
        db.query(Incident.severity, func.count(Incident.id))
        .filter(Incident.created_at >= since)
        .group_by(Incident.severity)
        .all()
    )
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    return sorted(
        ({"severity": s, "count": c} for s, c in rows),
        key=lambda x: order.get(x["severity"], 9),
    )


def detection_types(db: Session, days: int = 30) -> list[dict]:
    since = _since(days)
    rows = (
        db.query(Detection.detection_type, func.count(Detection.id), func.avg(Detection.confidence))
        .filter(Detection.timestamp >= since)
        .group_by(Detection.detection_type)
        .order_by(func.count(Detection.id).desc())
        .all()
    )
    return [
        {"type": t, "count": c, "avg_confidence": round(float(avg or 0), 3)}
        for t, c, avg in rows
    ]


def response_times(db: Session, days: int = 30) -> dict:
    since = _since(days)
    incidents = (
        db.query(Incident)
        .filter(Incident.created_at >= since)
        .all()
    )
    ack = [
        (i.acknowledged_at - i.detected_at).total_seconds() / 3600
        for i in incidents
        if i.acknowledged_at and i.detected_at and i.acknowledged_at >= i.detected_at
    ]
    res = [
        (i.resolved_at - i.detected_at).total_seconds() / 3600
        for i in incidents
        if i.resolved_at and i.detected_at and i.resolved_at >= i.detected_at
    ]

    def stats(vals):
        if not vals:
            return {"count": 0, "avg_hours": None, "min_hours": None, "max_hours": None}
        return {
            "count": len(vals),
            "avg_hours": round(sum(vals) / len(vals), 2),
            "min_hours": round(min(vals), 2),
            "max_hours": round(max(vals), 2),
        }

    return {"acknowledgement": stats(ack), "resolution": stats(res)}


def camera_stats(db: Session) -> list[dict]:
    cameras = db.query(Camera).filter(Camera.is_active.is_(True)).all()
    out = []
    for cam in cameras:
        inc_count = db.query(Incident).filter(Incident.camera_id == cam.id).count()
        det_count = db.query(Detection).filter(Detection.camera_id == cam.id).count()
        out.append(
            {
                "camera_id": cam.id,
                "name": cam.name,
                "location": cam.location,
                "area": cam.area,
                "status": cam.status,
                "last_seen": cam.last_seen,
                "incident_count": inc_count,
                "detection_count": det_count,
            }
        )
    return out

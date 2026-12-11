"""Configurable safety rule engine.

Maps raw detections to safety rules and raises alerts/incidents when a rule's
conditions are met. Includes:
  - confidence threshold filtering
  - temporal confirmation over consecutive frames (per camera+type counters)
  - cooldown-based deduplication so the same violation doesn't spam alerts
  - optional safety-zone scoping (zone intrusion rules)
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from app.models.incident import Alert, Incident, SafetyRule
from app.utils.pagination import new_id

if TYPE_CHECKING:
    from app.models.incident import Detection, UploadedVideo

logger = logging.getLogger(__name__)

# In-memory temporal state. For multi-worker deployments this should move to
# Redis/shared state; it is sufficient for the single-process deployment.
_frame_streaks: dict[tuple[str, str], tuple[str, int, datetime]] = {}
_last_alert_at: dict[tuple[str, str], datetime] = {}


def _rule_key(rule: SafetyRule) -> tuple[str, str]:
    return (rule.camera_id or "*", rule.detection_type)


def _streak_key(camera_id: str | None, detection_type: str) -> tuple[str, str]:
    return (camera_id or "*", detection_type)


def evaluate_detection(
    db: Session,
    detection: "Detection",
    upload: "UploadedVideo | None" = None,
) -> Alert | None:
    """Evaluate a persisted detection against active rules. Returns an Alert if raised."""
    camera_id = detection.camera_id
    rules = (
        db.query(SafetyRule)
        .filter(SafetyRule.is_active.is_(True))
        .filter(
            (SafetyRule.camera_id == camera_id) | (SafetyRule.camera_id.is_(None))
        )
        .all()
    )

    for rule in rules:
        if not _matches(rule, detection):
            continue
        if detection.confidence * 100 < rule.confidence_threshold * 100:
            continue

        # Temporal confirmation: require N consecutive matching detections.
        skey = _streak_key(camera_id, rule.detection_type)
        streak_id = detection.class_name or detection.detection_type
        prev = _frame_streaks.get(skey)
        if prev and prev[0] == streak_id:
            streak = prev[1] + 1
        else:
            streak = 1
        _frame_streaks[skey] = (streak_id, streak, detection.timestamp)
        if streak < rule.confirmation_frames:
            continue

        # Cooldown deduplication.
        rkey = _rule_key(rule)
        last = _last_alert_at.get(rkey)
        if last and detection.timestamp - last < timedelta(seconds=rule.cooldown_seconds):
            continue
        _last_alert_at[rkey] = detection.timestamp

        return _raise_alert(db, rule, detection, upload)

    return None


def _matches(rule: SafetyRule, detection: "Detection") -> bool:
    """Match a detection to a rule by detection_type/class heuristics."""
    dtype = (detection.detection_type or "").lower()
    cname = (detection.class_name or "").lower()
    rtype = (rule.detection_type or "").lower()

    aliases = {
        "helmet": ["no_helmet", "nohelmet", "without_helmet", "helmet"],
        "vest": ["no_vest", "novest", "without_vest", "vest"],
        "zone": ["zone_intrusion", "intrusion", "restricted_zone", "zone"],
        "fall": ["fall", "fallen", "lying"],
        "fire": ["fire", "flame", "smoke", "fire_smoke"],
        "person": ["person", "worker", "people"],
    }
    haystack = f"{dtype} {cname}"
    candidates = aliases.get(rtype, [rtype])
    return any(c in haystack for c in candidates)


def _raise_alert(
    db: Session,
    rule: SafetyRule,
    detection: "Detection",
    upload: "UploadedVideo | None",
) -> Alert:
    from app.models.camera import Camera
    from app.models.user import User
    from app.services.notification_service import notify_users

    camera = db.get(Camera, detection.camera_id) if detection.camera_id else None
    location = camera.location if camera else (upload.original_filename if upload else None)

    incident = Incident(
        id=new_id("INC"),
        incident_type=rule.detection_type,
        severity=rule.severity,
        status="new",
        camera_id=detection.camera_id,
        site_id=rule.site_id or (camera.site_id if camera else None),
        detection_id=detection.id,
        description=(
            f"Automated detection '{detection.detection_type}' "
            f"(confidence {detection.confidence:.0%}) matched rule '{rule.name}'."
        ),
        confidence_score=detection.confidence,
        snapshot_path=detection.frame_path,
        detected_at=detection.timestamp,
        model_version=detection.model_version,
        source="ai",
    )
    db.add(incident)
    db.flush()
    detection.incident_id = incident.id

    alert = Alert(
        id=new_id("ALT"),
        incident_id=incident.id,
        detection_id=detection.id,
        title=f"{rule.name} violation",
        category=rule.detection_type,
        severity=rule.severity,
        confidence=round(detection.confidence * 100, 1),
        location=location,
        snapshot_path=detection.frame_path,
        status="active",
    )
    db.add(alert)
    db.flush()
    incident.alert_id = alert.id

    # Notify safety personnel.
    from app.core.permissions import ROLE_SAFETY_MANAGER, ROLE_SUPERVISOR

    targets = (
        db.query(User)
        .join(User.role)
        .filter(User.is_active.is_(True))
        .filter(User.role.has(name__in=[ROLE_SAFETY_MANAGER, ROLE_SUPERVISOR]))
        .all()
    )
    notify_users(
        db,
        targets,
        title=alert.title,
        message=alert.description if hasattr(alert, "description") else incident.description,
        severity=rule.severity,
        incident_id=incident.id,
    )
    db.commit()

    from app.websocket import events

    events.publish(
        events.ALERT_CREATED,
        {
            "alert": {
                "id": alert.id,
                "title": alert.title,
                "severity": alert.severity,
                "category": alert.category,
                "location": alert.location,
                "status": alert.status,
            },
            "incident_id": incident.id,
        },
    )
    events.publish(events.INCIDENT_CREATED, {"incident_id": incident.id})
    return alert


def reset_engine_state() -> None:
    _frame_streaks.clear()
    _last_alert_at.clear()

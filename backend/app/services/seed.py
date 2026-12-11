"""Idempotent development seed: roles, users, site, cameras, rules, zones.

Safe to run repeatedly — every insert checks for existing records first.
All accounts use the documented development password unless overridden.
"""

import logging

from sqlalchemy.orm import Session

from app.core.permissions import (
    ROLE_ADMIN,
    ROLE_AI_ENGINEER,
    ROLE_AUDITOR,
    ROLE_EXECUTIVE,
    ROLE_SAFETY_MANAGER,
    ROLE_SUPERVISOR,
)
from app.core.security import hash_password
from app.models.camera import Camera
from app.models.incident import SafetyRule, SafetyZone
from app.models.site import Site
from app.models.user import Role, User
from app.utils.pagination import new_id

logger = logging.getLogger(__name__)

DEV_PASSWORD = "HazardSense2026!"

ROLE_DEFS = [
    (ROLE_ADMIN, "Full system administration, user management, configuration."),
    (ROLE_SAFETY_MANAGER, "Manages incidents, rules, zones and safety operations."),
    (ROLE_SUPERVISOR, "Front-line supervisor: acknowledges and resolves alerts/incidents."),
    (ROLE_EXECUTIVE, "Read-only executive dashboards and reporting."),
    (ROLE_AUDITOR, "Read-only audit and compliance access."),
    (ROLE_AI_ENGINEER, "Manages cameras, models and detection configuration."),
]

USER_DEFS = [
    ("Nadia Al-Harbi", "admin@hazardsense.io", ROLE_ADMIN, "IT"),
    ("Tariq Al-Mansoor", "manager@hazardsense.io", ROLE_SAFETY_MANAGER, "Safety"),
    ("Omar Al-Zahrani", "supervisor@hazardsense.io", ROLE_SUPERVISOR, "Operations"),
    ("Lina Al-Qahtani", "executive@hazardsense.io", ROLE_EXECUTIVE, "Management"),
    ("Khalid Al-Dosari", "auditor@hazardsense.io", ROLE_AUDITOR, "Compliance"),
    ("Sara Al-Naimi", "ai@hazardsense.io", ROLE_AI_ENGINEER, "AI/ML"),
]

RULE_DEFS = [
    ("Safety Helmet", "خوذة السلامة", "helmet", "critical", 0.75),
    ("Safety Vest", "سترة السلامة", "vest", "high", 0.75),
    ("Restricted Zone Intrusion", "اختراق منطقة محظورة", "zone", "critical", 0.80),
    ("Fall Detection", "كشف السقوط", "fall", "critical", 0.82),
    ("Fire & Smoke", "الحريق والدخان", "fire", "critical", 0.85),
]


def _role_id(db: Session, name: str) -> str:
    role = db.query(Role).filter(Role.name == name).first()
    if role is None:
        role = Role(id=new_id("ROLE"), name=name)
        db.add(role)
        db.flush()
    return role.id


def seed_database(db: Session) -> None:
    role_ids = {name: _role_id(db, name) for name, _ in ROLE_DEFS}

    site = db.query(Site).first()
    if site is None:
        site = Site(
            id=new_id("SITE"),
            name="Main Industrial Facility",
            location="Riyadh Industrial City",
            description="Primary HazardSense monitored site",
        )
        db.add(site)
        db.flush()

    # Users (idempotent by email)
    for full_name, email, role_name, dept in USER_DEFS:
        if db.query(User).filter(User.email == email).first() is None:
            db.add(
                User(
                    id=new_id("USR"),
                    full_name=full_name,
                    email=email,
                    hashed_password=hash_password(DEV_PASSWORD),
                    role_id=role_ids[role_name],
                    site_id=site.id,
                    department=dept,
                    is_active=True,
                )
            )

    # Cameras
    if db.query(Camera).count() == 0:
        for name, area, loc in [
            ("CAM-01 Main Warehouse Bay", "Main Warehouse Bay", "Warehouse"),
            ("CAM-02 Loading Dock", "Loading Dock", "Dock"),
            ("CAM-03 Restricted Zone A", "Restricted Zone A", "Zone A"),
        ]:
            db.add(
                Camera(
                    id=new_id("CAM"),
                    name=name,
                    area=area,
                    location=loc,
                    site_id=site.id,
                    camera_type="rtsp",
                    status="unknown",
                )
            )

    # Safety rules
    if db.query(SafetyRule).count() == 0:
        for name, name_ar, dtype, severity, thresh in RULE_DEFS:
            db.add(
                SafetyRule(
                    id=new_id("RULE"),
                    name=name,
                    name_ar=name_ar,
                    detection_type=dtype,
                    severity=severity,
                    confidence_threshold=thresh,
                    confirmation_frames=3,
                    cooldown_seconds=300,
                    is_active=True,
                    site_id=site.id,
                )
            )

    # Safety zones
    if db.query(SafetyZone).count() == 0:
        db.add(
            SafetyZone(
                id=new_id("ZONE"),
                name="Restricted Zone A",
                name_ar="المنطقة المحظورة أ",
                polygon_coordinates=[
                    {"x": 472, "y": 386},
                    {"x": 728, "y": 290},
                    {"x": 924, "y": 320},
                    {"x": 754, "y": 486},
                ],
                zone_type="restricted",
                color="#DC2626",
                is_active=True,
                site_id=site.id,
            )
        )

    db.commit()
    logger.info("Seed complete")

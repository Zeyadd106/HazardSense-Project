from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Detection(Base, TimestampMixin):
    __tablename__ = "detections"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    camera_id: Mapped[str | None] = mapped_column(ForeignKey("cameras.id"), index=True)
    incident_id: Mapped[str | None] = mapped_column(ForeignKey("incidents.id"), index=True)
    upload_id: Mapped[str | None] = mapped_column(ForeignKey("uploaded_videos.id"), index=True)
    detection_type: Mapped[str] = mapped_column(String(60), nullable=False)
    class_name: Mapped[str | None] = mapped_column(String(80))
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    bounding_box: Mapped[dict | None] = mapped_column(JSON)
    frame_path: Mapped[str | None] = mapped_column(String(512))
    model_version: Mapped[str | None] = mapped_column(String(80))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    camera: Mapped["Camera | None"] = relationship(back_populates="detections")
    incident: Mapped["Incident | None"] = relationship(
        back_populates="detections", foreign_keys=[incident_id]
    )


class Incident(Base, TimestampMixin):
    __tablename__ = "incidents"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    incident_type: Mapped[str] = mapped_column(String(80), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)  # low|medium|high|critical
    status: Mapped[str] = mapped_column(String(30), default="new", nullable=False, index=True)
    camera_id: Mapped[str | None] = mapped_column(ForeignKey("cameras.id"))
    site_id: Mapped[str | None] = mapped_column(ForeignKey("sites.id"))
    alert_id: Mapped[str | None] = mapped_column(ForeignKey("alerts.id"))
    detection_id: Mapped[str | None] = mapped_column(ForeignKey("detections.id"))
    description: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(160))
    location_ar: Mapped[str | None] = mapped_column(String(160))
    confidence_score: Mapped[float | None] = mapped_column(Float)
    assigned_to: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    snapshot_path: Mapped[str | None] = mapped_column(String(512))
    video_clip_path: Mapped[str | None] = mapped_column(String(512))
    detected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    model_version: Mapped[str | None] = mapped_column(String(80))
    source: Mapped[str] = mapped_column(String(20), default="ai")  # ai | manual | system

    camera: Mapped["Camera | None"] = relationship()
    site: Mapped["Site | None"] = relationship(back_populates="incidents")
    assignee: Mapped["User | None"] = relationship(foreign_keys=[assigned_to])
    detections: Mapped[list[Detection]] = relationship(
        back_populates="incident", foreign_keys="Detection.incident_id"
    )
    comments: Mapped[list["Comment"]] = relationship(
        back_populates="incident", cascade="all, delete-orphan"
    )
    alerts: Mapped[list["Alert"]] = relationship(
        back_populates="incident", foreign_keys="Alert.incident_id"
    )


class Alert(Base, TimestampMixin):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    incident_id: Mapped[str | None] = mapped_column(ForeignKey("incidents.id"), index=True)
    detection_id: Mapped[str | None] = mapped_column(ForeignKey("detections.id"))
    recipient_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))  # null = broadcast
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    title_ar: Mapped[str | None] = mapped_column(String(200))
    message: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(String(60))
    severity: Mapped[str] = mapped_column(String(20), default="medium")
    confidence: Mapped[float | None] = mapped_column(Float)
    location: Mapped[str | None] = mapped_column(String(160))
    location_ar: Mapped[str | None] = mapped_column(String(160))
    snapshot_path: Mapped[str | None] = mapped_column(String(512))
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    incident: Mapped["Incident | None"] = relationship(
        back_populates="alerts", foreign_keys=[incident_id]
    )


class Comment(Base):
    __tablename__ = "comments"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    incident_id: Mapped[str] = mapped_column(ForeignKey("incidents.id"), index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    incident: Mapped[Incident] = relationship(back_populates="comments")
    user: Mapped["User"] = relationship()


class SafetyRule(Base, TimestampMixin):
    __tablename__ = "safety_rules"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text)
    detection_type: Mapped[str] = mapped_column(String(60), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="medium")
    confidence_threshold: Mapped[float] = mapped_column(Float, default=0.75)
    confirmation_frames: Mapped[int] = mapped_column(default=3)
    cooldown_seconds: Mapped[int] = mapped_column(default=300)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    site_id: Mapped[str | None] = mapped_column(ForeignKey("sites.id"))
    camera_id: Mapped[str | None] = mapped_column(ForeignKey("cameras.id"))

    site: Mapped["Site | None"] = relationship(back_populates="safety_rules")


class SafetyZone(Base, TimestampMixin):
    __tablename__ = "safety_zones"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(160))
    camera_id: Mapped[str | None] = mapped_column(ForeignKey("cameras.id"))
    site_id: Mapped[str | None] = mapped_column(ForeignKey("sites.id"))
    polygon_coordinates: Mapped[list | None] = mapped_column(JSON)
    zone_type: Mapped[str] = mapped_column(String(40), default="restricted")
    color: Mapped[str | None] = mapped_column(String(20))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    site: Mapped["Site | None"] = relationship(back_populates="safety_zones")
    camera: Mapped["Camera | None"] = relationship()


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    resource_type: Mapped[str | None] = mapped_column(String(60))
    resource_id: Mapped[str | None] = mapped_column(String(40), index=True)
    details: Mapped[dict | None] = mapped_column(JSON)
    ip_address: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    user: Mapped["User | None"] = relationship()


class Conference(Base, TimestampMixin):
    __tablename__ = "conferences"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    incident_id: Mapped[str | None] = mapped_column(ForeignKey("incidents.id"))
    host_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active|ended
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    conference_provider: Mapped[str] = mapped_column(String(40), default="builtin")
    external_room_id: Mapped[str | None] = mapped_column(String(120))

    host: Mapped["User"] = relationship(foreign_keys=[host_id])
    participants: Mapped[list["ConferenceParticipant"]] = relationship(
        back_populates="conference", cascade="all, delete-orphan"
    )
    messages: Mapped[list["ConferenceMessage"]] = relationship(
        back_populates="conference", cascade="all, delete-orphan"
    )


class ConferenceParticipant(Base):
    __tablename__ = "conference_participants"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    conference_id: Mapped[str] = mapped_column(ForeignKey("conferences.id"), index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    conference: Mapped[Conference] = relationship(back_populates="participants")
    user: Mapped["User"] = relationship()


class ConferenceMessage(Base):
    __tablename__ = "conference_messages"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    conference_id: Mapped[str] = mapped_column(ForeignKey("conferences.id"), index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    conference: Mapped[Conference] = relationship(back_populates="messages")
    user: Mapped["User"] = relationship()


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str | None] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(20), default="info")
    incident_id: Mapped[str | None] = mapped_column(ForeignKey("incidents.id"))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    user: Mapped["User"] = relationship()


class UploadedVideo(Base, TimestampMixin):
    __tablename__ = "uploaded_videos"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(default=0)
    duration_sec: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(30), default="uploaded")  # uploaded|processing|completed|failed|model_not_configured
    error: Mapped[str | None] = mapped_column(Text)
    uploaded_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    camera_id: Mapped[str | None] = mapped_column(ForeignKey("cameras.id"))
    site_id: Mapped[str | None] = mapped_column(ForeignKey("sites.id"))
    detections_count: Mapped[int] = mapped_column(default=0)

    uploader: Mapped["User | None"] = relationship()

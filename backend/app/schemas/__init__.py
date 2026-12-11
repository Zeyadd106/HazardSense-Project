from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- Auth ----------
class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: "UserOut"


class RefreshRequest(BaseModel):
    refresh_token: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8)


# ---------- Users / Roles ----------
class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    description: str | None = None


class UserBase(BaseModel):
    full_name: str = Field(min_length=1, max_length=160)
    name_ar: str | None = None
    email: EmailStr
    role_id: str
    site_id: str | None = None
    department: str | None = None
    is_active: bool = True


class UserCreate(UserBase):
    password: str = Field(min_length=8)


class UserUpdate(BaseModel):
    full_name: str | None = None
    name_ar: str | None = None
    email: EmailStr | None = None
    role_id: str | None = None
    site_id: str | None = None
    department: str | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    full_name: str
    name_ar: str | None = None
    email: str
    role: RoleOut | None = None
    site_id: str | None = None
    department: str | None = None
    is_active: bool
    created_at: datetime

    # Convenience fields matching the frontend UserProfile shape.
    @property
    def name(self) -> str:  # noqa: D401
        return self.full_name


# ---------- Sites ----------
class SiteBase(BaseModel):
    name: str
    location: str | None = None
    description: str | None = None


class SiteCreate(SiteBase):
    pass


class SiteOut(SiteBase):
    model_config = ConfigDict(from_attributes=True)
    id: str
    created_at: datetime


# ---------- Cameras ----------
class CameraBase(BaseModel):
    name: str
    location: str | None = None
    area: str | None = None
    site_id: str | None = None
    camera_type: Literal["rtsp", "video_file", "webcam"] = "rtsp"
    assigned_zone: str | None = None


class CameraCreate(CameraBase):
    stream_url: str | None = None
    is_active: bool = True


class CameraUpdate(BaseModel):
    name: str | None = None
    location: str | None = None
    area: str | None = None
    site_id: str | None = None
    camera_type: Literal["rtsp", "video_file", "webcam"] | None = None
    stream_url: str | None = None
    assigned_zone: str | None = None
    is_active: bool | None = None


class CameraStatusOut(BaseModel):
    camera_id: str
    status: str
    last_seen: datetime | None = None
    checked_at: datetime
    detail: str | None = None


class CameraOut(CameraBase):
    model_config = ConfigDict(from_attributes=True)
    id: str
    status: str
    last_seen: datetime | None = None
    is_active: bool
    created_at: datetime
    # stream_url intentionally omitted — credentials must not leak.


class CameraAdminOut(CameraOut):
    stream_url: str | None = None
    health_info: dict | None = None


# ---------- Detections ----------
class DetectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    camera_id: str | None = None
    incident_id: str | None = None
    upload_id: str | None = None
    detection_type: str
    class_name: str | None = None
    confidence: float
    bounding_box: dict | None = None
    frame_path: str | None = None
    model_version: str | None = None
    timestamp: datetime


# ---------- Incidents ----------
Severity = Literal["low", "medium", "high", "critical"]
IncidentStatus = Literal["new", "acknowledged", "under_review", "resolved", "false_positive"]


class IncidentCreate(BaseModel):
    incident_type: str
    severity: Severity = "medium"
    camera_id: str | None = None
    site_id: str | None = None
    description: str | None = None
    location: str | None = None
    location_ar: str | None = None
    confidence_score: float | None = None
    assigned_to: str | None = None
    snapshot_path: str | None = None
    video_clip_path: str | None = None
    detected_at: datetime | None = None


class IncidentStatusUpdate(BaseModel):
    status: IncidentStatus


class IncidentAssign(BaseModel):
    user_id: str | None = None


class IncidentUpdate(BaseModel):
    description: str | None = None
    severity: Severity | None = None
    incident_type: str | None = None


class CommentCreate(BaseModel):
    comment: str = Field(min_length=1, max_length=4000)


class CommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    incident_id: str
    user_id: str
    comment: str
    created_at: datetime
    author_name: str | None = None


class IncidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    incident_type: str
    severity: str
    status: str
    camera_id: str | None = None
    site_id: str | None = None
    alert_id: str | None = None
    description: str | None = None
    location: str | None = None
    location_ar: str | None = None
    confidence_score: float | None = None
    assigned_to: str | None = None
    assignee_name: str | None = None
    snapshot_path: str | None = None
    video_clip_path: str | None = None
    detected_at: datetime | None = None
    acknowledged_at: datetime | None = None
    resolved_at: datetime | None = None
    model_version: str | None = None
    source: str
    created_at: datetime
    updated_at: datetime
    camera_name: str | None = None
    site_name: str | None = None


class HistoryEntry(BaseModel):
    timestamp: datetime
    action: str
    user_id: str | None = None
    user_name: str | None = None
    details: dict | None = None


# ---------- Alerts ----------
class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    incident_id: str | None = None
    title: str
    title_ar: str | None = None
    message: str | None = None
    category: str | None = None
    severity: str
    confidence: float | None = None
    location: str | None = None
    location_ar: str | None = None
    snapshot_path: str | None = None
    status: str
    created_at: datetime
    time_ago: str = ""


# ---------- Rules ----------
class RuleBase(BaseModel):
    name: str
    name_ar: str | None = None
    description: str | None = None
    detection_type: str
    severity: Severity = "medium"
    confidence_threshold: float = Field(default=0.75, ge=0.0, le=1.0)
    confirmation_frames: int = Field(default=3, ge=1, le=60)
    cooldown_seconds: int = Field(default=300, ge=0)
    is_active: bool = True
    site_id: str | None = None
    camera_id: str | None = None


class RuleCreate(RuleBase):
    pass


class RuleUpdate(BaseModel):
    name: str | None = None
    name_ar: str | None = None
    description: str | None = None
    detection_type: str | None = None
    severity: Severity | None = None
    confidence_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    confirmation_frames: int | None = Field(default=None, ge=1, le=60)
    cooldown_seconds: int | None = Field(default=None, ge=0)
    is_active: bool | None = None
    site_id: str | None = None
    camera_id: str | None = None


class RuleOut(RuleBase):
    model_config = ConfigDict(from_attributes=True)
    id: str
    created_at: datetime


# ---------- Zones ----------
class ZoneBase(BaseModel):
    name: str
    name_ar: str | None = None
    camera_id: str | None = None
    site_id: str | None = None
    polygon_coordinates: list[dict] | None = None
    zone_type: str = "restricted"
    color: str | None = None
    description: str | None = None
    is_active: bool = True


class ZoneCreate(ZoneBase):
    pass


class ZoneUpdate(BaseModel):
    name: str | None = None
    name_ar: str | None = None
    camera_id: str | None = None
    site_id: str | None = None
    polygon_coordinates: list[dict] | None = None
    zone_type: str | None = None
    color: str | None = None
    description: str | None = None
    is_active: bool | None = None


class ZoneOut(ZoneBase):
    model_config = ConfigDict(from_attributes=True)
    id: str
    created_at: datetime


# ---------- Notifications ----------
class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: str
    title: str
    message: str | None = None
    severity: str
    incident_id: str | None = None
    is_read: bool
    created_at: datetime


class NotificationPrefs(BaseModel):
    email: bool = True
    in_app: bool = True
    critical_only: bool = False


# ---------- Conferences ----------
class ConferenceCreate(BaseModel):
    incident_id: str | None = None
    participant_ids: list[str] = []
    provider: str = "builtin"


class ConferenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    incident_id: str | None = None
    host_id: str
    status: str
    started_at: datetime | None = None
    ended_at: datetime | None = None
    conference_provider: str
    external_room_id: str | None = None
    created_at: datetime
    participants: list["ConferenceParticipantOut"] = []


class ConferenceParticipantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: str
    joined_at: datetime | None = None
    left_at: datetime | None = None
    user_name: str | None = None


class ConferenceMessageCreate(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class ConferenceMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    conference_id: str
    user_id: str
    text: str
    created_at: datetime
    author_name: str | None = None


# ---------- Uploads ----------
class UploadedVideoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    original_filename: str
    mime_type: str | None = None
    size_bytes: int
    duration_sec: float | None = None
    status: str
    error: str | None = None
    uploaded_by: str | None = None
    camera_id: str | None = None
    site_id: str | None = None
    detections_count: int
    created_at: datetime


# ---------- Audit ----------
class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: str | None = None
    action: str
    resource_type: str | None = None
    resource_id: str | None = None
    details: dict | None = None
    ip_address: str | None = None
    created_at: datetime
    user_name: str | None = None

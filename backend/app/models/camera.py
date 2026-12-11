from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Camera(Base, TimestampMixin):
    __tablename__ = "cameras"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    location: Mapped[str | None] = mapped_column(String(255))
    area: Mapped[str | None] = mapped_column(String(160))
    site_id: Mapped[str | None] = mapped_column(ForeignKey("sites.id"))
    # stream_url may embed credentials — never returned to clients directly.
    stream_url: Mapped[str | None] = mapped_column(String(1024))
    camera_type: Mapped[str] = mapped_column(String(40), default="rtsp")  # rtsp | video_file | webcam
    status: Mapped[str] = mapped_column(String(20), default="unknown")  # online | offline | unknown
    assigned_zone: Mapped[str | None] = mapped_column(String(120))
    last_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    health_info: Mapped[dict | None] = mapped_column(JSON)

    site: Mapped["Site | None"] = relationship(back_populates="cameras")
    detections: Mapped[list["Detection"]] = relationship(back_populates="camera")

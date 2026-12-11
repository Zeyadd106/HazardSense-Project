from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Site(Base, TimestampMixin):
    __tablename__ = "sites"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    location: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)

    users: Mapped[list["User"]] = relationship(back_populates="site")
    cameras: Mapped[list["Camera"]] = relationship(back_populates="site")
    incidents: Mapped[list["Incident"]] = relationship(back_populates="site")
    safety_rules: Mapped[list["SafetyRule"]] = relationship(back_populates="site")
    safety_zones: Mapped[list["SafetyZone"]] = relationship(back_populates="site")

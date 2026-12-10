"""Maruti FabriScan - Optical Calibration Configuration Model.
Maintains versioned pixels_per_mm calibration records with supervisor audit trails.
"""

import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, Numeric, DateTime, Text, CheckConstraint, ForeignKey, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.utils.timestamps import now_utc


class CalibrationConfig(Base):
    __tablename__ = "calibration_configs"

    calibration_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )
    camera_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    station_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    pixels_per_mm: Mapped[float] = mapped_column(Numeric(8, 4), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE", nullable=False)
    created_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.user_id"),
        nullable=True
    )
    change_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)

    __table_args__ = (
        CheckConstraint("pixels_per_mm > 0.0", name="ck_calibration_pixels_per_mm_positive"),
        CheckConstraint("version >= 1", name="ck_calibration_version_positive"),
    )

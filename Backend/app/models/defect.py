"""Maruti FabriScan - Inspection Defect Detail Model.
Normalizes individual defects identified during a single optical inspection pass.
"""

import uuid
from datetime import datetime
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Numeric, DateTime, CheckConstraint, Index, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.utils.timestamps import now_utc

if TYPE_CHECKING:
    from app.models.inspection import InspectionLog


class InspectionDefect(Base):
    __tablename__ = "inspection_defects"

    defect_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )
    inspection_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    inspection_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    defect_class: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    confidence: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    surface_area_mm2: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)

    # Normalized bounding box [x, y, w, h] in [0.0, 1.0]
    bbox_x: Mapped[Optional[float]] = mapped_column(Numeric(6, 4), nullable=True)
    bbox_y: Mapped[Optional[float]] = mapped_column(Numeric(6, 4), nullable=True)
    bbox_w: Mapped[Optional[float]] = mapped_column(Numeric(6, 4), nullable=True)
    bbox_h: Mapped[Optional[float]] = mapped_column(Numeric(6, 4), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)

    __table_args__ = (
        CheckConstraint(
            "defect_class IN ('crazing', 'inclusion', 'patches', 'pitted_surface', 'rolled_in_scale', 'scratches')",
            name="ck_defect_valid_class"
        ),
        CheckConstraint("confidence >= 0.0 AND confidence <= 1.0", name="ck_defect_confidence_range"),
        CheckConstraint("surface_area_mm2 >= 0.0", name="ck_defect_surface_area_non_negative"),
        CheckConstraint("severity IN ('MINOR', 'MAJOR', 'CRITICAL')", name="ck_defect_valid_severity"),
        Index("ix_inspection_defects_class_severity", "defect_class", "severity"),
    )

    # Relationship back to inspection
    inspection: Mapped["InspectionLog"] = relationship(
        "InspectionLog",
        back_populates="defects",
        primaryjoin="foreign(InspectionDefect.inspection_id) == InspectionLog.inspection_id"
    )
